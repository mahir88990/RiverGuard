"""RiverGuard dashboard: automatic real satellite acquisition and analysis."""
import io
import json
import threading
import zipfile
from datetime import datetime, timezone
from pathlib import Path
import numpy as np
import pandas as pd
import rasterio
import streamlit as st
import streamlit.components.v1 as components
from riverguard import config, pipeline

st.set_page_config(page_title='RiverGuard',page_icon='🌊',layout='wide')
st.title('RiverGuard')
st.caption('River change explorer for Bangladesh — Jamuna pilot')
st.write('Fetch satellite observations, compare water extent and export locations for further investigation.')

@st.cache_resource
def analysis_slot():
    # One worker process is supported; prevent overlapping expensive downloads.
    return threading.BoundedSemaphore(1)

source=st.sidebar.radio('Data source',['Real satellite data','Synthetic demo'])
is_demo=source=='Synthetic demo'
period=st.sidebar.selectbox('Comparison',['Historical seasons','Latest available observations']) if not is_demo else 'Historical seasons'
latest=period=='Latest available observations'
current_year=datetime.now(timezone.utc).year
if latest:
    st.sidebar.caption('Compares the most recent 60-day window with the same calendar window a year earlier. Only available, cloud-filtered observations are used.')
    first,last=current_year-1,current_year
else:
    first=int(st.sidebar.number_input('First year',min_value=2017,max_value=current_year,value=2017 if is_demo else 2023))
    last=int(st.sidebar.number_input('Last year',min_value=2017,max_value=current_year,value=2025 if is_demo else 2024))
region=st.sidebar.selectbox('Study area',['Jamuna quick-test reach','Jamuna full study reach']) if not is_demo else 'Jamuna quick-test reach'
bbox=(89.73,24.40,89.79,24.44) if region=='Jamuna quick-test reach' else config.BBOX
limit=st.sidebar.select_slider('Acquisition dates per year',options=[2,4,6,8],value=2) if not is_demo else 2
refresh=st.sidebar.checkbox('Download fresh images (ignore cache)',value=latest) if not is_demo else False
st.sidebar.caption('Real mode downloads imagery automatically. The quick-test reach keeps server processing manageable. A sampled composite is not a full-season survey.')

if st.sidebar.button('Fetch data and run analysis' if not is_demo else 'Run synthetic demo',type='primary'):
    if first>=last:
        st.error('The last year must be later than the first year.')
    else:
        lock=analysis_slot()
        if not lock.acquire(blocking=False):
            st.warning('This server is already processing an analysis. Please try again after it finishes.')
        else:
            try:
                with st.status('Running analysis',expanded=True) as status:
                    message=st.empty()
                    def progress(text): message.write(text)
                    folder=pipeline.run(is_demo,years=list(range(first,last+1)),bbox=bbox,
                        scene_limit=limit,refresh=refresh,latest=latest,progress=progress)
                    st.session_state['result_'+('synthetic' if is_demo else 'real')]=str(folder)
                    status.update(label='Analysis complete',state='complete',expanded=False)
                st.success('New results are ready. Check the source and observation dates below.')
            except Exception as exc:
                st.error(str(exc))
                st.info('No new result was published. Any result below belongs to its original dates. Try a wider date sample or check service access.')
            finally: lock.release()

mode='synthetic' if is_demo else 'real'
saved=st.session_state.get('result_'+mode)
folder=Path(saved) if saved else pipeline.current_result(mode)
if folder is None or not (folder/'manifest.json').exists():
    st.info('Select the source and period, then start an analysis. Real satellite images are fetched by the app; no manual upload is required.')
    st.stop()
manifest=json.loads((folder/'manifest.json').read_text())
if is_demo: st.warning('SIMULATED DATA — fictional river; not observations of the Jamuna.')
else: st.warning('REAL SATELLITE OBSERVATIONS — experimental water-change analysis, not a validated erosion forecast or emergency warning.')
st.caption(f"Showing completed run: {manifest.get('run_id','legacy demo')} · generated {manifest['created_utc']}")
if manifest['years'] != list(range(first,last+1)) or (not is_demo and manifest.get('bbox')!=list(bbox)) or (not is_demo and manifest.get('acquisition_mode','').startswith('Recent')!=latest):
    st.warning('These saved results differ from the current controls. Run an analysis to produce results for the new selection.')
a,b,c=st.columns(3)
a.metric('Years compared',len(manifest['years']))
b.metric('Common usable pixels',f"{manifest['common_valid_pct']:.1f}%")
c.metric('Method','Land-to-water change')
st.info((folder/'alert.txt').read_text(encoding='utf-8'))

water,results,evidence,limits=st.tabs(['Water masks','Results & map','Satellite sources','Method & limits'])
with water:
    left,right=st.columns(2)
    for column,year in [(left,manifest['years'][0]),(right,manifest['years'][-1])]:
        with rasterio.open(folder/f'water_{year}.tif') as src: arr=src.read(1)
        rgb=np.full((*arr.shape,3),[215,203,174],dtype=np.uint8)
        rgb[arr==1]=[36,119,183];rgb[arr==255]=[120,120,120]
        column.image(rgb,caption=f'{year}: blue water, tan land, grey missing',width='stretch')
    st.caption('Classified water masks, not satellite photographs. Missing pixels are excluded from measurements.')
with results:
    table=pd.read_csv(folder/'segments.csv')
    st.dataframe(table,width='stretch',hide_index=True)
    st.download_button('Download results CSV',(folder/'segments.csv').read_bytes(),'riverguard_segments.csv','text/csv')
    st.bar_chart(table.set_index('segment')[['mean_rate_m_yr','last_interval_rate_m_yr']])
    st.caption('Equivalent-width metres/year; not bank-line displacement. Blank rates mean insufficient common coverage.')
    buffer=io.BytesIO()
    with zipfile.ZipFile(buffer,'w',zipfile.ZIP_DEFLATED) as bundle:
        for path in sorted(folder.iterdir()):
            if path.is_file(): bundle.write(path,path.name)
    st.download_button('Download this analysis ZIP',buffer.getvalue(),'riverguard_'+manifest.get('run_id','demo')+'.zip','application/zip')
    if st.checkbox('Load interactive map'):
        components.html((folder/'risk_map.html').read_text(),height=600)
    st.caption('Map libraries and basemap tiles require internet. Masks, table and exports do not.')
with evidence:
    if is_demo: st.write('No satellite scenes were used in this simulation.')
    else:
        rows=[]
        for scene in manifest['scenes']:
            for item in scene.get('sources',[]):
                rows.append({'comparison_year':scene['year'],'acquired_UTC':item['acquired'],
                    'scene_cloud_pct':item.get('cloud_pct'),'scene_id':item['id'],'source':item['item_url']})
        st.dataframe(pd.DataFrame(rows),hide_index=True,width='stretch')
        st.write('Only the selected acquisition dates contribute to each composite. The full scene list, calibration and request settings are in the manifest.')
        for year in (manifest['years'][0],manifest['years'][-1]):
            path=folder/f'reflectance_{year}.tif'
            if path.exists():
                with rasterio.open(path) as src: band=src.read(1,masked=True).filled(np.nan)
                valid=np.isfinite(band)
                if valid.any():
                    lo,hi=np.nanpercentile(band,[2,98]);view=np.zeros_like(band)
                    if hi>lo: view=np.clip((band-lo)/(hi-lo),0,1)
                    st.image(np.nan_to_num(view).astype('float32'),caption=f'{year}: calibrated green-band composite (greyscale)',width='stretch')
        st.download_button('Download source manifest',(folder/'manifest.json').read_bytes(),'manifest.json','application/json')
with limits:
    st.markdown('**Acquire:** fetch real Sentinel-2 L2A green, near-infrared and scene-classification data; apply product calibration; merge overlapping tiles by date; require two valid dates per pixel.\n\n'
        '**Detect:** NDWI = (Green − NIR)/(Green + NIR), with a fixed zero threshold.\n\n'
        '**Compare:** count land-to-water transitions on pixels valid throughout the comparison; divide changed area by actual strip length.\n\n'
        '**Interpret:** review tied leading strips, coverage and the historical-mean scenario. No trained prediction model is included.')
    st.write('The app fetches observations on demand. Satellite revisits, clouds and processing delays prevent a continuous real-time feed. Recent mode compares two 60-day windows; it does not validate a trend or forecast.')
    st.write('Flooding, water level, wet sand and channel movement can change a water mask. Illustrative review classes are not hazard probabilities. Independent reference outlines and field checks are required before operational decisions.')
    st.json(manifest)
