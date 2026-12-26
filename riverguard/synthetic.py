"""Synthetic river scenes with a KNOWN erosion rate. Used for tests and offline demos only."""
import numpy as np
from rasterio.transform import from_origin

H, W, PX = 300, 200, 30.0           # 9 km x 6 km at 30 m


def make_scene(year, start_year=2017, rate_px_per_yr=1, eroding_rows=(100, 200)):
    """Right bank moves east by rate_px_per_yr pixels per year inside eroding_rows."""
    x = np.arange(W)[None, :].repeat(H, 0)
    right = np.full(H, 140)
    r0, r1 = eroding_rows
    right[r0:r1] += (year - start_year) * rate_px_per_yr
    water = (x > 60) & (x < right[:, None])
    green = np.where(water, 0.08, 0.10).astype("float32")
    nir = np.where(water, 0.02, 0.30).astype("float32")
    rng = np.random.default_rng(year)
    green += rng.normal(0, 0.003, green.shape).astype("float32")
    nir += rng.normal(0, 0.003, nir.shape).astype("float32")
    return green, nir, from_origin(480000, 2720000, PX, PX), "EPSG:32645"
