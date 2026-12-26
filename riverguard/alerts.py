"""Module 4: deterministic review summary; no external AI or API key needed."""
import numpy as np
import folium
from . import config

def classify_risk(rate_m_yr):
    if not np.isfinite(rate_m_yr): return "INSUFFICIENT DATA"
    if rate_m_yr >= config.RISK_THRESHOLDS['HIGH']: return "HIGH"
    if rate_m_yr >= config.RISK_THRESHOLDS['MODERATE']: return "MODERATE"
    return "LOW"

def build_alert(segs,years):
    usable=segs.dropna(subset=['trend_next_m'])
    if usable.empty: return "Insufficient common valid coverage. No trend or review class is available."
    maximum=float(usable.trend_next_m.max())
    if maximum <= 0:
        return "No land-to-water change detected in the adequately covered segments. This is not a safety assessment."
    leaders=usable[np.isclose(usable.trend_next_m,maximum,rtol=1e-9,atol=1e-9)]
    ids=', '.join(str(int(value)) for value in leaders.segment)
    return (f"Segment(s) {ids}: {classify_risk(maximum)} review priority under illustrative thresholds. "
            f"The {years[0]}–{years[-1]} mean gross land-to-water change is equivalent to "
            f"{maximum:.1f} m/year of strip width. Continuing that mean gives an experimental "
            f"{maximum:.1f} m equivalent-width scenario for {years[-1]+1}. "
            "This is not measured bank retreat, a validated forecast, or an evacuation warning.")

def build_map(segs,eroded,path):
    bounds=segs.total_bounds
    m=folium.Map([(bounds[1]+bounds[3])/2,(bounds[0]+bounds[2])/2],zoom_start=11,tiles='OpenStreetMap')
    colours={'HIGH':'red','MODERATE':'orange','LOW':'green','INSUFFICIENT DATA':'gray'}
    folium.GeoJson(segs.to_json(),name='Illustrative review strips',
        style_function=lambda f:dict(color=colours[f['properties']['risk']],weight=1,fillOpacity=.3),
        tooltip=folium.GeoJsonTooltip(['segment','risk','coverage_pct','mean_rate_m_yr','trend_next_m'])).add_to(m)
    if len(eroded):
        folium.GeoJson(eroded.to_json(),name='Land to water, last interval',
            style_function=lambda f:dict(color='purple',weight=0,fillOpacity=.7)).add_to(m)
    m.fit_bounds([[bounds[1],bounds[0]],[bounds[3],bounds[2]]])
    folium.LayerControl().add_to(m)
    m.save(str(path))
