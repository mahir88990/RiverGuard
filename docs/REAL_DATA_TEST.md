# Real satellite integration evidence

Test date: **26 December 2026**. Environment: Linux, Python 3.12, dependencies in
`requirements.lock.txt`. The source master was the supplied `RG master file.zip`,
containing `riverguard_prototype.zip`. The original code was retained separately.
Tests below apply to the upgraded version, not the original prototype.

## Checks completed

- Original prototype suite: 12 passed before changes.
- Upgraded offline suite: 20 passed, including dashboard interaction, source/date
  validation, scene grouping, TLS range-reader behaviour, tied/zero summaries,
  separate run IDs and failed-pointer preservation.
- Automatic historical real-data search, download, calibration, masks and outputs.
- Automatic recent-observation search, download, calibration, masks and outputs.
- Independent saved-output verification using NumPy NDWI, SciPy connected-component
  cleaning and separate strip-area arithmetic: all three real runs passed.
- Streamlit AppTest loaded actual real outputs without exceptions.
- `serve.py` HTTP health endpoint returned 200 with body `ok`.

The original GDAL remote reader failed TLS verification in this environment. The
upgrade uses Requests-based range reads through Rasterio's opener, with certificate
verification enabled. No verification bypass was used.

## Real-data runs

| Run | Area / years | Common valid coverage | Acquisition + analysis time |
|---|---|---:|---:|
| Initial acquisition check | 89.68–89.72 E, 24.40–24.44 N; 2023/2024 January–March | 99.8723% | 148.03 s |
| Recent observations | Same initial area; matching 60-day windows ending 26 December 2025/2026 | 99.6783% | 150.48 s |
| River-channel sample | 89.73–89.79 E, 24.40–24.44 N; 2023/2024 January–March | 99.4096% | 174.52 s |

Times are single integration measurements in this environment, not a performance
benchmark or the original three-run synthetic acceptance test. Each comparison
sampled two distinct dates per year, keeping overlapping tiles for those dates.

The recent run used scenes from 18/19 December 2025 and 16/19 December 2026. The
latest observed date in that tested sample was 19 December 2026, not the test date.
It used the initial small area; the river-channel sample used the widened quick-test
area now offered by the app. These are different test requests, with different
fingerprints and outputs.

## River-channel sample results

Five strips were exported. Both classified masks were 153 × 207 pixels, on an
aligned 30 m EPSG:32645 grid. Independent verification checked 63,342 mask pixels.
It found 2,810 land-to-water pixel transitions, equivalent to 2,529,000 m² of gross
transition area. The final strip was 630 m long and was retained in the export.

| Strip | Common coverage (%) | Strip length (m) | Equivalent width rate (m/year) |
|---:|---:|---:|---:|
| 0 | 99.6 | 990 | 80.00 |
| 1 | 99.5 | 990 | 162.73 |
| 2 | 99.3 | 990 | 1189.09 |
| 3 | 99.5 | 990 | 851.82 |
| 4 | 98.9 | 630 | 425.71 |

The large rate in strip 2 is a proxy: gross changed area divided by strip length.
**It is not evidence that a bank retreated 1,189 m.** The area includes a braided
channel and potentially changing inundation/sandbars. The labels are illustrative.
Two years provide one interval; the backtest-error column correctly remains blank.
The initial and recent small-area samples had no detected land-to-water transitions.
They were retained as genuine zero-change outputs, not replaced with artificial data.

## What is not established

- No independent field/bank survey or labelled-water accuracy assessment.
- No validated forecast, hazard class, public warning or nationwide coverage.
- No nine-year real-data run, full-reach validation or synthetic timing acceptance.
- No five-user usability trial or clean Windows/macOS installation test.
- No Docker build or public-host deployment/acceptance test in this workspace.
- No successful personal GitHub upload or remote Actions run yet.

The separate evidence ZIP contains clipped calibrated bands, masks, GeoJSON, CSV,
unsigned source manifests, run records, independent checks and logs. These are real
satellite-derived inputs and results, not a requirement for manual uploads: the app
itself can fetch new data. For code review, see `tests/test_live_features.py`.

To repeat the independent checks after extracting the separate evidence ZIP:

```powershell
.\.venv\Scripts\python.exe tools\verify_real_outputs.py PATH_TO_EXTRACTED_EVIDENCE
```

The verifier independently recomputes classifications and strip rates from the
saved reflectance bands. It cannot measure water-classification accuracy against
the ground because no ground-reference labels are included.
