"""Run isolated comparisons and atomically publish a pointer to completed results."""
import argparse
import json
import os
import shutil
import tempfile
import uuid
from calendar import monthrange
from datetime import date, datetime, timezone, timedelta
from pathlib import Path
import numpy as np
import rasterio
from . import acquire, alerts, config, erosion, ndwi, synthetic


def recent_windows(today=None,days=60):
    """Recent window versus the same calendar window one year earlier."""
    today=today or datetime.now(timezone.utc).date()
    start=today-timedelta(days=days-1)
    def previous(value):
        return value.replace(year=value.year-1,day=min(value.day,monthrange(value.year-1,value.month)[1]))
    return {today.year-1:(previous(start).isoformat(),previous(today).isoformat()),
            today.year:(start.isoformat(),today.isoformat())}


def current_result(mode):
    folder=config.OUT_DIR/mode
    pointer=folder/'current.json'
    if pointer.exists():
        run_id=json.loads(pointer.read_text())['run_id']
        if Path(run_id).name!=run_id: raise ValueError('Invalid saved run ID')
        return folder/'runs'/run_id
    return folder if (folder/'manifest.json').exists() else None


def run(use_synthetic=True,*,years=None,bbox=None,scene_limit=4,refresh=False,latest=False,progress=None):
    mode='synthetic' if use_synthetic else 'real'
    notify=progress or (lambda message: print(message,flush=True))
    windows=recent_windows() if latest and not use_synthetic else {}
    selected=list(windows) if windows else list(config.YEARS if years is None else years)
    if len(selected)<2 or selected!=sorted(set(selected)):
        raise ValueError('Choose at least two distinct years in ascending order')
    maximum=10 if use_synthetic else int(os.environ.get('RG_MAX_YEARS','4'))
    if len(selected)>maximum: raise ValueError(f'This server allows at most {maximum} years per run')
    now=datetime.now(timezone.utc)
    if any(y<2017 or y>now.year for y in selected): raise ValueError('Years must be between 2017 and the current year')
    bbox=tuple(bbox or config.BBOX)
    root=config.OUT_DIR;root.mkdir(parents=True,exist_ok=True)
    run_id=now.strftime('%Y%m%dT%H%M%S')+'-'+uuid.uuid4().hex[:12]
    stage=Path(tempfile.mkdtemp(prefix='run-',dir=root))
    masks,valids,metadata={},[],[];reference=None
    try:
        for year in selected:
            if use_synthetic:
                g,n,tr,crs=synthetic.make_scene(year,start_year=selected[0]);provenance={}
            else:
                try:
                    path=acquire.fetch_year(year,force=refresh,bbox=bbox,date_window=windows.get(year),
                        scene_limit=scene_limit,recent=latest,progress=notify)
                    g,n,tr,crs=acquire.read_scene(path)
                    with rasterio.open(path) as src:
                        tags=src.tags()
                    provenance={'request':json.loads(tags['request']),
                        'sources':json.loads(tags['sources']),
                        'selected_dates':int(tags['selected_dates']),
                        'candidate_scenes':int(tags['candidate_scenes'])}
                except Exception as exc:
                    # Do not expose signed URLs or infrastructure details in public errors.
                    raise RuntimeError(f'{year}: real-image acquisition failed ({type(exc).__name__}). '
                        'Check network access, certificate trust, service availability and the date window.') from exc
            grid=(g.shape,tr,str(crs))
            if reference is not None and grid!=reference:
                raise ValueError(f'{year}: yearly raster grids differ; no comparison was published')
            reference=grid;notify(f'{year}: calculating NDWI and writing the water mask')
            m,v,threshold=ndwi.compute_water_mask(g,n,threshold=config.NDWI_THRESHOLD)
            masks[year]=m;valids.append(v)
            encoded=np.where(v,m.astype('uint8'),255).astype('uint8')
            with rasterio.open(stage/f'water_{year}.tif','w',driver='GTiff',height=m.shape[0],width=m.shape[1],
                    count=1,dtype='uint8',crs=crs,transform=tr,nodata=255,compress='deflate') as dst:
                dst.write(encoded,1)
            # Save clipped calibrated bands alongside results for independent review.
            if not use_synthetic:
                shutil.copy2(path,stage/f'reflectance_{year}.tif')
            metadata.append(dict(year=year,ndwi_threshold=threshold,valid_pct=float(v.mean()*100),**provenance))
        valid=np.logical_and.reduce(valids)
        if not valid.any(): raise ValueError('No common valid pixels across all years')
        notify('Comparing valid pixels, creating segments and preparing the CSV')
        segs,eroded,ordered=erosion.estimate_shift(masks,valid,tr,crs)
        segs['risk']=segs.mean_rate_m_yr.map(alerts.classify_risk)
        (stage/'risk_segments.geojson').write_text(segs.to_json(),encoding='utf-8')
        (stage/'eroded_last_year.geojson').write_text(eroded.to_json(),encoding='utf-8')
        segs.drop(columns='geometry').to_csv(stage/'segments.csv',index=False)
        (stage/'alert.txt').write_text(alerts.build_alert(segs,ordered),encoding='utf-8')
        alerts.build_map(segs,eroded,stage/'risk_map.html')
        manifest=dict(run_id=run_id,mode=mode,years=ordered,created_utc=now.isoformat(),
            finished_utc=datetime.now(timezone.utc).isoformat(),bbox=list(bbox),crs=str(crs),
            resolution_m=config.RES_M,common_valid_pct=float(valid.mean()*100),scenes=metadata,
            source='Generated simulation' if use_synthetic else 'Copernicus Sentinel-2 L2A via Microsoft Planetary Computer',
            acquisition_mode='Recent matching windows' if latest and not use_synthetic else 'January–March seasonal comparison',
            selected_date_limit=None if use_synthetic else scene_limit,
            method='Gross land-to-water equivalent width; historical-mean baseline; unvalidated')
        (stage/'manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
        parent=root/mode;target=parent/'runs'/run_id
        target.parent.mkdir(parents=True,exist_ok=True)
        stage.rename(target)
        # A failed pointer update leaves the previous completed run available.
        pointer=parent/f'.current-{uuid.uuid4().hex}.tmp'
        try:
            pointer.write_text(json.dumps({'run_id':run_id}),encoding='utf-8')
            os.replace(pointer,parent/'current.json')
        finally: pointer.unlink(missing_ok=True)
        notify('Analysis complete; results and source details are ready')
        return target
    except Exception:
        shutil.rmtree(stage,ignore_errors=True)
        raise


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    modes=ap.add_mutually_exclusive_group()
    modes.add_argument('--synthetic',action='store_true');modes.add_argument('--real',action='store_true')
    ap.add_argument('--first',type=int,default=2023);ap.add_argument('--last',type=int,default=2024)
    ap.add_argument('--latest',action='store_true');ap.add_argument('--refresh',action='store_true')
    ap.add_argument('--quick',action='store_true');ap.add_argument('--dates',type=int,default=2)
    args=ap.parse_args()
    area=(89.73,24.40,89.79,24.44) if args.quick else config.BBOX
    run(not args.real,years=list(range(args.first,args.last+1)),bbox=area,
        latest=args.latest,refresh=args.refresh,scene_limit=args.dates)
