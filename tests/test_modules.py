import numpy as np
import pytest
from rasterio.transform import from_origin
from riverguard import alerts, erosion, ndwi, synthetic
from riverguard.acquire import parse_calibration

def test_ndwi_known_pixels():
    g=np.array([[.1,.1,0,np.nan]]);n=np.array([[.02,.4,0,.1]])
    v=ndwi.compute_ndwi(g,n)
    assert v[0,0]>0>v[0,1]
    assert np.isnan(v[0,2:]).all()

def test_mask_does_not_fill_missing_pixels():
    g=np.full((10,10),.08);n=np.full((10,10),.02)
    g[5,5]=np.nan
    m,v,_=ndwi.compute_water_mask(g,n,threshold=0,min_area_px=30)
    assert not m[5,5] and not v[5,5]

def test_empty_and_constant_auto_threshold():
    with pytest.raises(ValueError,match='No valid'): ndwi.compute_water_mask(np.zeros((2,2)),np.zeros((2,2)))
    with pytest.raises(ValueError,match='Constant'): ndwi.compute_water_mask(np.ones((2,2)),np.ones((2,2)))

def test_known_synthetic_30m_per_year():
    masks={}
    for year in range(2017,2022):
        g,n,tr,crs=synthetic.make_scene(year)
        masks[year],valid,_=ndwi.compute_water_mask(g,n,threshold=0)
    segs,polys,years=erosion.estimate_shift(masks,valid,tr,crs)
    assert np.allclose(segs[segs.segment.isin([4,5])].mean_rate_m_yr,30)
    assert segs.iloc[0].mean_rate_m_yr==0
    assert len(polys)>0 and segs.iloc[-1].strip_length_m==90

def test_rectangular_pixels_partial_strip_irregular_years():
    a=np.zeros((5,4),bool);b=a.copy();b[:,0]=True
    segs,_,_=erosion.estimate_shift({2017:a,2019:b},np.ones_like(a),from_origin(0,100,10,20),'EPSG:32645',60)
    assert len(segs)==2
    assert np.allclose(segs.mean_rate_m_yr,5)
    assert segs.iloc[-1].strip_length_m==40

def test_low_coverage_no_false_low_class():
    a=np.zeros((5,4),bool);v=a.copy();v[:,0]=True
    segs,_,_=erosion.estimate_shift({2017:a,2018:a},v,from_origin(0,100,10,20),'EPSG:32645',60)
    assert segs.trend_next_m.isna().all()
    assert alerts.classify_risk(np.nan)=='INSUFFICIENT DATA'

def test_reject_single_year_and_geographic_crs():
    a=np.zeros((2,2),bool);tr=from_origin(0,20,10,10)
    with pytest.raises(ValueError):erosion.estimate_shift({2020:a},~a,tr,'EPSG:32645')
    with pytest.raises(ValueError):erosion.estimate_shift({2020:a,2021:a},~a,tr,'EPSG:4326')

def test_baseline_calibration_metadata():
    xml='<root><BOA_QUANTIFICATION_VALUE>10000</BOA_QUANTIFICATION_VALUE><BOA_ADD_OFFSET band_id="2">-1000</BOA_ADD_OFFSET><BOA_ADD_OFFSET band_id="7">-1000</BOA_ADD_OFFSET></root>'
    assert parse_calibration(xml)==(10000,-1000,-1000)
    assert parse_calibration('<root><BOA_QUANTIFICATION_VALUE>10000</BOA_QUANTIFICATION_VALUE></root>')==(10000,0,0)
    with pytest.raises(ValueError):parse_calibration('<root/>')

def test_classes_and_no_false_bank_prediction():
    assert [alerts.classify_risk(x) for x in [0,10,30]]==['LOW','MODERATE','HIGH']

def test_pipeline_outputs_and_dashboard_data(tmp_path,monkeypatch):
    import json
    import rasterio
    from riverguard import config,pipeline
    monkeypatch.setattr(config,'OUT_DIR',tmp_path/'outputs')
    monkeypatch.setattr(config,'YEARS',[2017,2018,2019])
    folder=pipeline.run(True)
    manifest=json.loads((folder/'manifest.json').read_text())
    assert manifest['mode']=='synthetic'
    assert manifest['common_valid_pct']==100
    with rasterio.open(folder/'water_2017.tif') as src:assert src.nodata==255
    assert json.loads((folder/'risk_segments.geojson').read_text())['features']
    assert 'not measured bank retreat' in (folder/'alert.txt').read_text()

def test_grid_mismatch_rejected_and_previous_run_preserved(tmp_path,monkeypatch):
    from riverguard import config,pipeline,acquire
    monkeypatch.setattr(config,'OUT_DIR',tmp_path/'outputs')
    monkeypatch.setattr(config,'YEARS',[2017,2018])
    target=config.OUT_DIR/'real';target.mkdir(parents=True)
    (target/'marker').write_text('old complete run')
    def fake_fetch(year, **kwargs):
        import rasterio
        path=tmp_path/f'{year}.tif'
        with rasterio.open(path,'w',driver='GTiff',height=4,width=4,count=2,dtype='float32',
                           crs='EPSG:32645',transform=from_origin(year,100,10,10)) as dst:
            dst.write(np.ones((2,4,4),dtype='float32'))
            dst.update_tags(request='{}',sources='[]',selected_dates='2',candidate_scenes='2')
        return path
    monkeypatch.setattr(acquire,'fetch_year',fake_fetch)
    with pytest.raises(ValueError,match='grids differ'):pipeline.run(False)
    assert (target/'marker').read_text()=='old complete run'
    assert not list(config.OUT_DIR.glob('run-*'))

def test_empty_change_polygons_and_zero_backtest_error():
    a=np.zeros((4,4),bool)
    segs,polys,_=erosion.estimate_shift({2017:a,2018:a,2019:a},~a,from_origin(0,100,10,20),'EPSG:32645')
    assert polys.empty
    assert segs.backtest_mae_m_yr.iloc[0]==0
