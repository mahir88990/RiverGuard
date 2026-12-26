"""Module 3: land-to-water change proxy, NOT measured bank-line retreat.
Gross transition area / north-south strip length is an equivalent width.
It includes sandbar turnover and inundation, and can count re-wetting repeatedly.
"""
import geopandas as gpd
import numpy as np
from rasterio import features
from rasterio.crs import CRS
from shapely.geometry import box, shape
from . import config

def eroded_pixels(water_t1, water_t2, valid):
    return (~np.asarray(water_t1, bool)) & np.asarray(water_t2, bool) & valid

def estimate_shift(masks, valid, transform, crs, band_len_m=config.BAND_LEN_M):
    years = sorted(masks)
    if len(years) < 2:
        raise ValueError("At least two different years are required")
    if band_len_m <= 0 or transform.a <= 0 or transform.e >= 0 or transform.b or transform.d:
        raise ValueError("Use a north-up raster with positive band length")
    source_crs = CRS.from_user_input(crs)
    if not source_crs.is_projected or source_crs.linear_units != 'metre':
        raise ValueError("A projected CRS in metres is required")
    shape0 = masks[years[0]].shape
    if any(m.shape != shape0 for m in masks.values()) or valid.shape != shape0:
        raise ValueError("All masks and validity arrays must have the same shape")
    h, w = shape0
    dx, dy = abs(transform.a), abs(transform.e)
    rows = max(1, round(band_len_m / dy))
    transitions = [eroded_pixels(masks[a], masks[z], valid) for a,z in zip(years[:-1], years[1:])]
    records = []
    dt = np.diff(years)
    for b, start in enumerate(range(0, h, rows)):
        end = min(h, start + rows)
        coverage = float(valid[start:end].mean())
        length = (end-start)*dy
        widths = np.array([change[start:end].sum()*dx*dy/length for change in transitions])
        rates = widths / dt
        annual_mean = float(widths.sum()/(years[-1]-years[0])) if coverage >= config.MIN_COVERAGE else np.nan
        # Rolling-origin holdout: predict each later interval using earlier intervals only.
        errors = [abs(float(widths[:k].sum()/dt[:k].sum())-rates[k]) for k in range(1,len(rates))]
        x0,y0=transform @ (0,start); x1,y1=transform @ (w,end)
        records.append(dict(segment=b, coverage_pct=round(coverage*100,1),
            strip_length_m=length, gross_change_equiv_m=round(float(widths.sum()),2),
            mean_rate_m_yr=annual_mean,
            last_interval_rate_m_yr=float(rates[-1]) if np.isfinite(annual_mean) else np.nan,
            trend_next_m=annual_mean,
            backtest_mae_m_yr=float(np.mean(errors)) if errors and np.isfinite(annual_mean) else np.nan,
            geometry=box(x0,y1,x1,y0)))
    segs=gpd.GeoDataFrame(records,crs=crs).to_crs(4326)
    last=eroded_pixels(masks[years[-2]],masks[years[-1]],valid).astype('uint8')
    polygons=[shape(g) for g,v in features.shapes(last,mask=last.astype(bool),transform=transform) if v==1]
    return segs,gpd.GeoDataFrame(geometry=polygons,crs=crs).to_crs(4326),years
