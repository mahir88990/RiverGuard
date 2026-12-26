"""Independent checks from saved calibrated bands and water masks."""
import json,math
from pathlib import Path
import numpy as np
import pandas as pd
import rasterio
from scipy import ndimage
import argparse
parser=argparse.ArgumentParser(description='Verify real result masks and strip rates from an evidence directory')
parser.add_argument('directory',nargs='?',default='.')
base=Path(parser.parse_args().directory)
if not (base/'outputs/real/runs').is_dir():
    raise SystemExit('No outputs/real/runs folder found in the evidence directory')
checks=[]
for folder in sorted((base/'outputs/real/runs').iterdir()):
    manifest=json.loads((folder/'manifest.json').read_text())
    arrays={};transforms=[];crs=[]
    for year in manifest['years']:
        with rasterio.open(folder/f'reflectance_{year}.tif') as src:
            g,n=src.read();tr=src.transform;projection=src.crs
        v=np.isfinite(g)&np.isfinite(n)&(g>=0)&(n>=0)&((g+n)>1e-9)
        index=np.full(g.shape,np.nan);np.divide(g-n,g+n,out=index,where=v)
        water=(index>0)&v
        labels,count=ndimage.label(water)
        sizes=np.bincount(labels.ravel());keep=sizes>=30;keep[0]=False
        water=keep[labels]
        labels,count=ndimage.label(~water)
        sizes=np.bincount(labels.ravel());fill=sizes<30;fill[0]=False
        water=(water|fill[labels])&v
        with rasterio.open(folder/f'water_{year}.tif') as src:mask=src.read(1)
        expected=np.where(v,water.astype('uint8'),255).astype('uint8')
        assert np.array_equal(mask,expected),(folder,year,'classification mismatch')
        arrays[year]=mask;transforms.append(tr);crs.append(str(projection))
    assert len(set(transforms))==1 and len(set(crs))==1
    years=manifest['years'];common=np.logical_and.reduce([arrays[y]!=255 for y in years])
    assert math.isclose(common.mean()*100,manifest['common_valid_pct'],abs_tol=1e-10)
    gain=sum(((arrays[a]==0)&(arrays[b]==1)&common).astype('int64') for a,b in zip(years[:-1],years[1:]))
    table=pd.read_csv(folder/'segments.csv');rows=round(1000/abs(tr.e));area=abs(tr.a*tr.e)
    assert len(table)==math.ceil(common.shape[0]/rows)
    for _,record in table.iterrows():
        start=int(record.segment)*rows;end=min(start+rows,common.shape[0]);length=(end-start)*abs(tr.e)
        expected=gain[start:end].sum()*area/length/(years[-1]-years[0])
        if common[start:end].mean()>=.8:
            assert math.isclose(record.mean_rate_m_yr,expected,abs_tol=1e-8)
        else: assert np.isnan(record.mean_rate_m_yr)
        assert record.strip_length_m==length
    geodata=json.loads((folder/'risk_segments.geojson').read_text())
    assert len(geodata['features'])==len(table)
    for feature,(_,row) in zip(geodata['features'],table.iterrows()):
        assert feature['properties']['segment']==row.segment
        assert feature['properties']['risk']==row.risk
    checks.append({'run_id':manifest['run_id'],'years':years,'bbox':manifest['bbox'],
        'status':'PASS','mask_pixels_compared':sum(a.size for a in arrays.values()),
        'common_valid_pct':manifest['common_valid_pct'],'segments_checked':len(table),
        'land_to_water_pixel_events':int(gain.sum()),'gross_land_to_water_area_m2':int(gain.sum()*area),
        'geometry_grid_verified':True,'classification_reference':'Independent NumPy NDWI and SciPy connected-component cleaning',
        'bank_erosion_accuracy_validated':False})
(base/'independent_checks.json').write_text(json.dumps(checks,indent=2))
print(json.dumps(checks,indent=2))
