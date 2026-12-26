"""All tunable settings in one place. Edit this file to change the reach, years or risk levels."""
from pathlib import Path
import os

# Study reach on the Jamuna (Brahmaputra) near Sirajganj / Bangabandhu Bridge.
# (lon_min, lat_min, lon_max, lat_max). ASSUMPTION: adjust to your actual reach.
BBOX = (89.55, 24.25, 89.85, 24.60)
CRS = "EPSG:32645"          # UTM zone 45N, metric CRS covering ~89.7E
YEARS = list(range(2017, 2026))
# Same seasonal window reduces seasonal differences, but does NOT ensure equal water levels.
SEASON = ("01-01", "03-31")
RES_M = 30                  # pixel size in metres (use 10 for full Sentinel-2 detail; slower)
MAX_CLOUD = 20              # max scene cloud cover (%)
BAND_LEN_M = 1000           # river is cut into 1 km segments along its (roughly north-south) flow
# Illustrative review classes on equivalent land-to-water width per year; not hazard probabilities.
# ASSUMPTION: placeholder thresholds; calibrate against official erosion records.
RISK_THRESHOLDS = {"MODERATE": 10.0, "HIGH": 30.0}

DATA_DIR = Path(os.environ.get("RG_STORAGE_DIR", str(Path(__file__).resolve().parents[1]))) / "data"
OUT_DIR = Path(os.environ.get("RG_STORAGE_DIR", str(Path(__file__).resolve().parents[1]))) / "outputs"

MIN_COVERAGE = 0.8
NDWI_THRESHOLD = 0.0  # fixed across years; calibrate against manually labelled water
