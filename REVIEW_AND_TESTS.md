# Review and test report — 29 October 2026

## Assessment

The original is a useful four-module classroom prototype. It is not a validated prediction model.
Its basic NDWI/change-detection idea is reasonable for exploring river change, but the original
alert language overstated what the measurement could establish. No model was trained on measured
Jamuna erosion and no real-world accuracy percentage was provided or established.

## Changes made

- Replaced claims of predicted bank retreat with gross land-to-water equivalent-width metrics
  and an explicitly experimental historical-mean scenario.
- Kept the four processing modules and added clear synthetic/real separation and run metadata.
- Added water-mask comparison, table, chart, CSV download, method explanation and in-app execution.
- Added a virtual-environment launcher so users need one command rather than manual activation.
- Fixed invalid/zero-denominator NDWI, all-invalid/constant automatic-threshold cases, and morphology
  accidentally filling nodata pixels. The pipeline now uses a consistent fixed NDWI threshold.
- Corrected rectangular pixel area, actual strip length, omitted final partial strips, irregular
  year intervals, and insufficient coverage handling. Rates are not labelled low when unavailable.
- Added yearly grid checks, metric-CRS checks, nodata GeoTIFF encoding, safe empty GeoJSON handling,
  conservative common-valid coverage, staged outputs, and paths independent of launch directory.
- Replaced unverified AI rewritten alerts with deterministic text. No paid external AI is required.
- Removed the suggestion that Otsu fixes radiometric offsets. Real acquisition now reads each
  product's scale/offset metadata and calibrates before compositing, masks SCL, merges same-day
  tile overlaps, requires two valid observations and fingerprints cache configuration.
- Added rolling-origin rate backtest MAE. This is a baseline diagnostic, not an erosion accuracy claim.
- Made map internet requirements explicit; local water masks and tables work offline after setup.
- Added bounded dependencies, tests and beginner Mac/Windows instructions.

## Verification performed

- Python 3.12, Linux: 12 automated tests covering numerical examples, nodata, degenerate inputs,
  known 30 m/year synthetic movement, rectangular pixels, partial strips, missing coverage,
  invalid CRS/years, metadata parsing, empty changes, pipeline outputs and grid-failure preservation.
- Full nine-year synthetic pipeline executed and generated output files successfully.
- Streamlit AppTest: initial screen, sidebar demo execution and switching to real-mode empty state
  ran without application exceptions. This is programmatic UI testing, not a visual browser audit.
- Live Planetary Computer catalogue search returned HTTP 200 and a metadata asset. The small-area
  acquisition reached product metadata calibration, but raster downloads failed because this
  environment's TLS certificate chain was not trusted by rasterio/GDAL. TLS verification was not
  disabled. Full live-data acquisition and the full Jamuna analysis are therefore NOT verified.
- Mac/Windows launch commands and the fresh-environment launcher have not been executed on those OSes.
  Bounded requirements are not a fully pinned reproducibility lock; future compatible releases can vary.

## Scientific limitations still requiring external work

NDWI masks need independent labels. Water-level differences, clouds, shadows, wet sand, vegetation,
resampling and geolocation can cause false change. All-year masking can exclude substantial areas.
Full-width north-south strips are not bank-line transects. Gross transitions can double-count
re-wetting. There are no exposure maps, settlement-distance calculations, uncertainty intervals,
validated warning thresholds or hydraulic drivers. Historical means can fail after sudden channel shifts.

## Technical, economic and social implications

Technical: suitable for demonstrating modular design and testing with a known synthetic river.
A real forecasting system needs independent data, uncertainty analysis and stronger held-out evaluation.
Economic: the demo needs no AI subscription, but internet bandwidth, computing, expert validation,
hosting and maintenance create costs for real deployment; no cost savings have been measured.
Social: use this to support expert review. Incorrect warnings can cause fear or reduce trust, and
missed changes can harm communities. Local-language access, human review, feedback and accountable
communication need design before public warnings.
