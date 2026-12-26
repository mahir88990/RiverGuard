"""Fetch real Sentinel-2 L2A observations with traceable, calibrated composites."""
import hashlib
import json
import math
import os
import xml.etree.ElementTree as ET
from collections import defaultdict
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit
import numpy as np
import rasterio
from rasterio.transform import from_origin
from rasterio.warp import transform_bounds, reproject, Resampling
from rasterio.windows import from_bounds
from . import config
from .network import session, RangeReader

CATALOG = 'https://planetarycomputer.microsoft.com/api/stac/v1'
SIGN = 'https://planetarycomputer.microsoft.com/api/sas/v1/sign'


def parse_calibration(xml_text):
    root = ET.fromstring(xml_text)
    quant = root.find('.//{*}BOA_QUANTIFICATION_VALUE')
    if quant is None: raise ValueError('Product metadata has no BOA quantification value')
    scale = float(quant.text)
    if not np.isfinite(scale) or scale <= 0: raise ValueError('Invalid reflectance scale')
    offsets = {int(e.attrib['band_id']): float(e.text) for e in root.findall('.//{*}BOA_ADD_OFFSET')}
    if offsets and not {2,7}.issubset(offsets): raise ValueError('Incomplete BOA offsets')
    baseline = root.find('.//{*}PROCESSING_BASELINE')
    if not offsets and baseline is not None and float(baseline.text) >= 4:
        raise ValueError('Modern processing baseline without BOA offsets; refusing uncalibrated comparison')
    return scale, offsets.get(2,0.0), offsets.get(7,0.0)


def target_grid(bbox):
    if len(bbox) != 4 or not (89 <= bbox[0] < bbox[2] <= 91 and 23 <= bbox[1] < bbox[3] <= 26):
        raise ValueError('This release supports the configured Jamuna region only')
    left,bottom,right,top = transform_bounds('EPSG:4326',config.CRS,*bbox)
    resolution = config.RES_M
    left = math.floor(left/resolution)*resolution
    top = math.ceil(top/resolution)*resolution
    width = math.ceil((right-left)/resolution)
    height = math.ceil((top-bottom)/resolution)
    if width*height > int(os.environ.get('RG_MAX_PIXELS','2500000')):
        raise ValueError('Requested area is too large for this server; choose the quick-test reach')
    return from_origin(left,top,resolution,resolution),height,width


def select_items(items, date_limit, recent=False):
    """Keep distinct dates, retaining overlapping tiles on each selected date."""
    groups = defaultdict(list)
    for item in items:
        stamp = item['properties']['datetime'][:10]
        groups[stamp].append(item)
    if len(groups) < 2:
        raise ValueError('At least two clear acquisition dates are needed for a composite')
    if recent:
        dates = sorted(groups,reverse=True)[:date_limit]
    else:
        dates = sorted(groups,key=lambda day:(np.mean([i['properties'].get('eo:cloud_cover',100) for i in groups[day]]),day))[:date_limit]
    return [item for day in sorted(dates) for item in sorted(groups[day],key=lambda i:i['id'])]


def search_items(client,bbox,window):
    params = {'collections':'sentinel-2-l2a','bbox':','.join(map(str,bbox)),
              'datetime':f'{window[0]}T00:00:00Z/{window[1]}T23:59:59Z','limit':100,
              'query':json.dumps({'eo:cloud_cover':{'lt':config.MAX_CLOUD}})}
    url = CATALOG+'/search'; items=[]
    while url:
        response = client.get(url,params=params,timeout=(10,40)); response.raise_for_status()
        body = response.json(); items.extend(body.get('features',[]))
        if len(items) > 1000: raise ValueError('Too many scenes; shorten the requested period')
        links=[link for link in body.get('links',[]) if link.get('rel')=='next']
        url=links[0]['href'] if links else None; params=None
        if url and not url.startswith(CATALOG+'/'):
            raise ValueError('Unexpected catalogue pagination host')
    return items


def signed_url(client,href):
    host=urlsplit(href).hostname or ''
    if not host.endswith('.blob.core.windows.net'):
        raise ValueError('Unexpected satellite asset host')
    response=client.get(SIGN,params={'href':href},timeout=(10,40));response.raise_for_status()
    signed=response.json()['href']
    if urlsplit(signed).hostname != host or urlsplit(signed).scheme!='https':
        raise ValueError('Unexpected signed satellite URL')
    return signed


def read_band(client,href,bbox,transform,height,width,classification=False):
    """Read just the requested window, then align it to one fixed metric grid."""
    url=signed_url(client,href)
    name='asset.tif'
    def opener(path,mode='rb'):
        if path != name or 'w' in mode: raise FileNotFoundError(path)
        return RangeReader(url,client)
    with rasterio.open(name,opener=opener) as src:
        bounds=transform_bounds('EPSG:4326',src.crs,*bbox,densify_pts=21)
        window=from_bounds(*bounds,src.transform)
        # Include a small resampling margin and clip at the scene boundary.
        from rasterio.windows import Window
        x0=max(0,math.floor(window.col_off)-2);y0=max(0,math.floor(window.row_off)-2)
        x1=min(src.width,math.ceil(window.col_off+window.width)+2)
        y1=min(src.height,math.ceil(window.row_off+window.height)+2)
        if x1<=x0 or y1<=y0: return np.full((height,width),np.nan,dtype='float32')
        window=Window(x0,y0,x1-x0,y1-y0)
        data=src.read(1,window=window,masked=True).astype('float32').filled(np.nan)
        destination=np.full((height,width),np.nan,dtype='float32')
        reproject(data,destination,src_transform=src.window_transform(window),src_crs=src.crs,
                  dst_transform=transform,dst_crs=config.CRS,src_nodata=np.nan,dst_nodata=np.nan,
                  resampling=Resampling.nearest if classification else Resampling.bilinear)
    return destination


def fetch_year(year,force=False,*,bbox=None,date_window=None,scene_limit=4,recent=False,progress=None,cache_dir=None):
    bbox=tuple(bbox or config.BBOX)
    window=tuple(date_window or (f'{year}-{config.SEASON[0]}',f'{year}-{config.SEASON[1]}'))
    start,end=map(date.fromisoformat,window)
    if start>end: raise ValueError(f'{year}: start date must precede end date')
    if not 2<=int(scene_limit)<=8: raise ValueError('Choose between two and eight acquisition dates')
    transform,height,width=target_grid(bbox)
    spec=dict(bbox=bbox,crs=config.CRS,resolution=config.RES_M,window=window,
              cloud=config.MAX_CLOUD,date_limit=scene_limit,recent=recent,
              method='metadata-calibrated-v3-distinct-dates-verified-range')
    fingerprint=hashlib.sha256(json.dumps(spec,sort_keys=True).encode()).hexdigest()
    directory=Path(cache_dir or config.DATA_DIR);directory.mkdir(parents=True,exist_ok=True)
    out=directory/f'jamuna_{year}_{fingerprint[:16]}.tif'
    notify=progress or (lambda message: None)
    if out.exists() and not force:
        with rasterio.open(out) as src:
            if src.tags().get('fingerprint')==fingerprint:
                notify(f'{year}: using a matching real-image cache');return out
    notify(f'{year}: searching Sentinel-2 scenes for {start} to {end}')
    with session() as client:
        items=search_items(client,bbox,window)
        if not items: raise RuntimeError(f'{year}: no suitable satellite scenes in this date window')
        selected=select_items(items,int(scene_limit),recent)
        by_day=defaultdict(list);sources=[]
        for number,item in enumerate(selected,1):
            notify(f'{year}: downloading scene {number}/{len(selected)} ({item["properties"]["datetime"][:10]})')
            assets=item['assets']
            if not {'B03','B08','SCL','product-metadata'}.issubset(assets):
                raise ValueError(f'{year}: {item["id"]} lacks required bands or calibration metadata')
            response=client.get(signed_url(client,assets['product-metadata']['href']),timeout=(10,40))
            response.raise_for_status()
            scale,go,no=parse_calibration(response.text)
            green=read_band(client,assets['B03']['href'],bbox,transform,height,width)
            nir=read_band(client,assets['B08']['href'],bbox,transform,height,width)
            scl=read_band(client,assets['SCL']['href'],bbox,transform,height,width,True)
            good=np.isin(scl,[4,5,6,7]) & (green>0) & (nir>0)
            green=np.where(good,(green+go)/scale,np.nan).astype('float32')
            nir=np.where(good,(nir+no)/scale,np.nan).astype('float32')
            day=item['properties']['datetime'][:10]
            by_day[day].append(np.stack([green,nir]))
            sources.append(dict(id=item['id'],acquired=item['properties']['datetime'],
                cloud_pct=item['properties'].get('eo:cloud_cover'),scale=scale,
                green_offset=go,nir_offset=no,
                item_url=CATALOG+'/collections/sentinel-2-l2a/items/'+item['id'],
                assets={band:assets[band]['href'].split('?')[0] for band in ['B03','B08','SCL','product-metadata']}))
    notify(f'{year}: combining {len(by_day)} acquisition dates and checking coverage')
    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter('ignore',RuntimeWarning)
        daily=np.stack([np.nanmedian(np.stack(by_day[day]),axis=0) for day in sorted(by_day)])
        counts=np.isfinite(daily).all(axis=1).sum(axis=0)
        composite=np.nanmedian(daily,axis=0).astype('float32')
    composite[:,counts<2]=np.nan
    if not np.isfinite(composite).all(axis=0).any():
        raise ValueError(f'{year}: no pixels have two valid observation dates; widen the date window or scene sample')
    import uuid
    temp=out.with_name(out.stem+'-'+uuid.uuid4().hex+'.tmp.tif')
    try:
        with rasterio.open(temp,'w',driver='GTiff',height=height,width=width,count=2,
                dtype='float32',crs=config.CRS,transform=transform,nodata=np.nan,compress='deflate') as dst:
            dst.write(composite)
            dst.update_tags(fingerprint=fingerprint,year=year,sources=json.dumps(sources),
                request=json.dumps(spec),candidate_scenes=len(items),selected_dates=len(by_day),
                bands='Green B03, NIR B08',calibration='BOA reflectance from product XML')
        temp.replace(out)
    finally: temp.unlink(missing_ok=True)
    notify(f'{year}: calibrated real-image composite saved')
    return out


def read_scene(path):
    with rasterio.open(path) as src:
        if src.count<2: raise ValueError('Expected Green and NIR bands')
        g=src.read(1,masked=True).astype('float32').filled(np.nan)
        n=src.read(2,masked=True).astype('float32').filled(np.nan)
        return g,n,src.transform,src.crs
