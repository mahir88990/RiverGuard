"""Offline regression checks for real-data controls and safe publication."""
import io
import json
from datetime import date
import numpy as np
import pandas as pd
import pytest
from riverguard import acquire,alerts,config,pipeline
from riverguard.network import RangeReader


def test_all_positive_ties_and_no_zero_leader():
    table=pd.DataFrame({'segment':[3,4,5],'mean_rate_m_yr':[29,30,30],
                        'trend_next_m':[29,30,30],'risk':['MODERATE','HIGH','HIGH']})
    assert 'Segment(s) 4, 5:' in alerts.build_alert(table,[2023,2024])
    table[['mean_rate_m_yr','trend_next_m']]=0
    assert alerts.build_alert(table,[2023,2024]).startswith('No land-to-water change')
    table['trend_next_m']=np.nan
    assert alerts.build_alert(table,[2023,2024]).startswith('Insufficient')


def test_recent_window_leap_year():
    windows=pipeline.recent_windows(date(2024,2,29),60)
    assert windows[2024]==('2024-01-01','2024-02-29')
    assert windows[2023]==('2023-01-01','2023-02-28')


def test_scene_selection_retains_overlapping_tiles_and_distinct_dates():
    def item(day,cloud,name):
        return {'id':name,'properties':{'datetime':day+'T00:00:00Z','eo:cloud_cover':cloud}}
    items=[item('2024-01-01',1,'a'),item('2024-01-01',2,'b'),
           item('2024-01-11',3,'c'),item('2024-01-21',15,'d')]
    assert [i['id'] for i in acquire.select_items(items,2)]==['a','b','c']
    assert [i['id'] for i in acquire.select_items(items,2,True)]==['c','d']
    with pytest.raises(ValueError,match='two clear'):acquire.select_items(items[:2],2)


def test_input_validation_before_network(tmp_path,monkeypatch):
    monkeypatch.setattr(config,'OUT_DIR',tmp_path)
    for years in ([2024],[2024,2023],[2023,2023],[2016,2017]):
        with pytest.raises(ValueError):pipeline.run(False,years=years)
    monkeypatch.setenv('RG_MAX_YEARS','2')
    with pytest.raises(ValueError,match='at most'):pipeline.run(False,years=[2022,2023,2024])
    with pytest.raises(ValueError,match='region'):acquire.target_grid((0,0,1,1))
    monkeypatch.setenv('RG_MAX_PIXELS','1')
    with pytest.raises(ValueError,match='too large'):acquire.target_grid(config.BBOX)


def test_atomic_publication_preserves_previous_run(tmp_path,monkeypatch):
    monkeypatch.setattr(config,'OUT_DIR',tmp_path/'outputs')
    first=pipeline.run(True,years=[2017,2018]);before=(first/'segments.csv').read_bytes()
    replace=pipeline.os.replace
    def failed_pointer(source,destination):
        if str(destination).endswith('current.json'):raise OSError('simulated interrupted publication')
        return replace(source,destination)
    monkeypatch.setattr(pipeline.os,'replace',failed_pointer)
    with pytest.raises(OSError,match='interrupted'):pipeline.run(True,years=[2017,2018,2019])
    assert pipeline.current_result('synthetic')==first
    assert (first/'segments.csv').read_bytes()==before
    assert not list((tmp_path/'outputs').glob('run-*'))


def test_completed_runs_have_separate_ids(tmp_path,monkeypatch):
    monkeypatch.setattr(config,'OUT_DIR',tmp_path)
    first=pipeline.run(True,years=[2017,2018]);second=pipeline.run(True,years=[2017,2018])
    assert first!=second and first.is_dir() and second.is_dir()
    assert pipeline.current_result('synthetic')==second
    pd.testing.assert_frame_equal(pd.read_csv(first/'segments.csv'),pd.read_csv(second/'segments.csv'))


class Response:
    status_code=206
    def __init__(self,content,begin,end):
        self.headers={'Content-Range':f'bytes {begin}-{end}/{len(content)}'}
        self.raw=io.BytesIO(content[begin:end+1])
    def raise_for_status(self):pass
    def __enter__(self):return self
    def __exit__(self,*args):pass


class Client:
    def __init__(self,payload):self.payload=payload
    def get(self,url,headers,**kwargs):
        begin,end=map(int,headers['Range'][6:].split('-'))
        return Response(self.payload,begin,end)


def test_range_reader_random_access_and_end_of_file():
    payload=bytes(range(256))*1200
    with RangeReader('https://example.test/image.tif',Client(payload)) as stream:
        assert stream.read(19)==payload[:19]
        stream.seek(131000);assert stream.read(2000)==payload[131000:133000]
        stream.seek(-100,2);assert stream.read()==payload[-100:]
        assert stream.read(10)==b''
        with pytest.raises(ValueError):stream.seek(-1)


def test_dashboard_demo(tmp_path,monkeypatch):
    from streamlit.testing.v1 import AppTest
    from pathlib import Path
    monkeypatch.setattr(config,'OUT_DIR',tmp_path/'outputs')
    app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/'app.py')).run(timeout=20)
    assert not app.exception
    assert app.radio[0].value=='Real satellite data'
    app.radio[0].set_value('Synthetic demo').run()
    app.button[0].click().run(timeout=30)
    assert not app.exception
    assert any('New results are ready' in message.value for message in app.success)
    assert len(app.dataframe)==1
    assert json.loads((pipeline.current_result('synthetic')/'manifest.json').read_text())['mode']=='synthetic'
