"""Module 2: Green/NIR water detection; invalid pixels remain invalid."""
import numpy as np
from skimage import filters, morphology

def compute_ndwi(green, nir):
    g, n = np.asarray(green, dtype=float), np.asarray(nir, dtype=float)
    if g.shape != n.shape or g.ndim != 2:
        raise ValueError("Green and NIR must be matching 2D arrays")
    valid = np.isfinite(g) & np.isfinite(n) & (g >= 0) & (n >= 0) & ((g+n) > 1e-9)
    out = np.full(g.shape, np.nan)
    np.divide(g-n, g+n, out=out, where=valid)
    return out

def compute_water_mask(green, nir, threshold=None, min_area_px=30):
    index = compute_ndwi(green, nir)
    valid = np.isfinite(index)
    if not valid.any():
        raise ValueError("No valid Green/NIR pixels; check cloud cover and nodata")
    if threshold is None:
        values = index[valid]
        if np.ptp(values) < 1e-9:
            raise ValueError("Constant image: automatic water threshold is undefined; set a fixed threshold")
        threshold = float(filters.threshold_otsu(values))
    if not np.isfinite(threshold) or not -1 <= threshold <= 1:
        raise ValueError("NDWI threshold must be between -1 and 1")
    water = (index > threshold) & valid
    if min_area_px > 1:
        water = morphology.remove_small_objects(water, min_size=min_area_px)
        water = morphology.remove_small_holes(water, area_threshold=min_area_px)
    return water & valid, valid, float(threshold)
