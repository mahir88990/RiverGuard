# RiverGuard

A Streamlit web application that fetches real Sentinel-2 satellite observations,
classifies water and compares land-to-water change. The current supported site is
a Jamuna pilot in Bangladesh; nationwide coverage remains future work.

## What changed

- Automatic real satellite search, image-window download and product calibration.
- Historical-year controls and a recent-observations comparison mode.
- Acquisition progress, acquisition dates and scene-level source records.
- Cache reuse or forced refresh, with request-specific cache fingerprints.
- Separate completed run IDs and atomic publication; older results stay available.
- Correct summaries for tied leaders, zero change and insufficient coverage.
- Downloadable CSV, GeoTIFFs, source manifest and complete analysis ZIP.
- Docker deployment entry point, health check and GitHub Actions tests.

This is **on-demand satellite analysis**, not continuous real-time monitoring.
Satellite observations have acquisition and publication delays and can be cloudy.
The output is a water-change proxy, not measured bank retreat, a trained prediction
model, an evacuation warning or a validated government decision system.

## Run on Windows

Install Python **3.12**, extract the project and open its folder in VS Code.
In Terminal > New Terminal:

```powershell
py -3.12 run.py
```

The launcher creates `.venv` and installs the tested dependencies. Open the Local
URL printed in the terminal, normally `http://localhost:8501`. Keep that terminal
open. To stop the app, press Ctrl+C. Do not distribute `.venv` between computers.

For macOS/Linux with Python 3.12:

```bash
python3.12 run.py
```

## Run a real satellite analysis

1. Select **Real satellite data**.
2. For the documented integration example, choose **Historical seasons**, 2023 to
   2024, **Jamuna quick-test reach**, and **2 acquisition dates per year**.
3. Click **Fetch data and run analysis**. The app contacts Microsoft Planetary
   Computer and downloads the needed parts of actual image bands automatically.
4. Follow progress. Inspect masks, common coverage, table and **Satellite sources**.
5. Download the CSV or analysis ZIP. The manifest records every selected scene and
   the requested date windows. A failed request never becomes a completed run.

To fetch recent observations, choose **Latest available observations**. The app
compares the last 60 days with the matching calendar window one year earlier.
Within each window it selects the newest cloud-filtered dates. If fewer than two
usable dates exist or no common pixels survive, it reports failure instead of
substituting simulated data. The exact acquisition times appear under Satellite
sources; they may precede today's date.

Historical mode selects the clearest distinct dates within January–March, retaining
all matching overlapping tiles on those dates. The 2/4/6/8-date setting is a sample,
not a complete seasonal census. Different samples may give different measurements.
A successful run does not establish erosion accuracy.

### Command-line integration run

After setup, from the project folder on Windows:

```powershell
.\.venv\Scripts\python.exe -m riverguard.pipeline --real --quick --first 2023 --last 2024 --dates 2
.\.venv\Scripts\python.exe -m riverguard.pipeline --real --quick --latest --dates 2 --refresh
.\.venv\Scripts\python.exe -m pytest -q
```

On macOS/Linux replace `.\.venv\Scripts\python.exe` with `.venv/bin/python`.
Network integration tests are explicit commands; the automated test suite does not
download satellite data on every CI run.

## Architecture

Browser → Streamlit dashboard → pipeline → image acquisition → NDWI classification
→ strip comparison → summary/map → isolated result files. The numerical modules
remain Python functions; the original proposed class refactoring was not required
for these changes. There is no separate database server.

`riverguard/network.py` performs TLS-verified HTTP byte-range reads, avoiding full
tile downloads and inconsistent certificate handling between HTTP and GDAL.
`acquire.py` calibrates B03/B08 with product XML, screens SCL classes 4/5/6/7,
merges tiles by date, and requires at least two valid dates per pixel.
`pipeline.py` uses one aligned 30 m EPSG:32645 grid for all real years. Completed
runs live in `outputs/<mode>/runs/<id>`; `current.json` is replaced atomically.

## Hosting and GitHub

GitHub stores source code. **GitHub Pages cannot run this Python application.**
Use a Python/container web host. See [deployment instructions](docs/DEPLOYMENT.md)
and [personal GitHub upload instructions](docs/GITHUB_UPLOAD.md).

A public deployment is not created by running this ZIP. The operator must select
and configure a hosting service. This release supports one application process
with one concurrent analysis slot. Multi-worker deployments need an external job
queue/lock. Persistent disk is recommended; ephemeral hosts lose caches on restart.

## Evidence and limitations

See [test evidence](docs/REAL_DATA_TEST.md) for the actual integration runs recorded
for this release, and `REVIEW_AND_TESTS.md` for the original prototype's historical
log. Do not attribute old test timings or results to the upgraded code.

Illustrative LOW/MODERATE/HIGH labels use the prototype thresholds. Water level,
flooding, sandbar movement, wet sand and classification error can all affect them.
Real erosion validation needs independent bank/water outlines and field evidence.
With only two years there is no rolling backtest; its error column is blank.

## Report a bug

Once uploaded to your personal repository, open that repository's **Issues** tab
and use the Bug report template. Include OS, Python version, source mode, requested
years/window, area, date sample, exact steps, expected/actual behaviour, and the
manifest/run ID or a screenshot. Remove credentials and signed download URLs.
If Issues is unavailable, use [the bug report form](docs/BUG_REPORT.md) and provide
it with the project submission. No online tracker URL has been invented here.

## Data source

Copernicus Sentinel-2 L2A, accessed through Microsoft Planetary Computer:
https://planetarycomputer.microsoft.com/dataset/sentinel-2-l2a

Downloaded imagery is separate from this code repository. Manifests keep unsigned
source links and scene IDs. No provider token or certificate file is distributed.
Original source files are retained; historical documentation is in `docs`.
