# RiverGuard — Jamuna River Change Explorer

A four-module Software Engineering prototype, not an operational erosion warning system.
Start with the synthetic demo. Real-data acquisition is experimental.

## Run in VS Code — easiest route

1. Extract this ZIP fully. Do not run files from inside the ZIP preview.
2. Install Python 3.11 or 3.12 if needed, then open VS Code.
3. In VS Code choose **File → Open Folder** and select `riverguard_jamuna`.
   You should see `run.py`, `app.py`, `requirements.txt`, and `riverguard` in the Explorer.
4. Open Extensions and install **Python**, published by Microsoft.
5. Choose **Terminal → New Terminal**. Type the appropriate command and press Enter:

   **Mac / Linux**
   ```sh
   python3 run.py
   ```
   **Windows**
   ```powershell
   py run.py
   ```
   If Windows does not recognise `py`, try `python run.py`.

6. The launcher creates `.venv`, installs dependencies there, and starts Streamlit.
   First setup needs internet and may take several minutes. Do not close the terminal.
7. Open the Local URL printed in the terminal, usually http://localhost:8501.
8. In the sidebar choose **Synthetic demo**, then click **Run analysis**.
9. Show the two water masks, results table, chart, and CSV download. The interactive map is optional.
10. Stop the server by clicking inside the terminal and pressing **Ctrl+C** (also on Mac).
    Next time use the same launcher command.

No activation command, administrator access or DeepSeek API key is needed.
The launcher is project code: it installs the listed packages inside `.venv` only.
Do not click the ordinary Run Python File button on `app.py`; Streamlit starts it differently.

### Set the VS Code interpreter after first launch

Press Cmd+Shift+P on Mac, or Ctrl+Shift+P on Windows. Choose **Python: Select Interpreter**.
Select `.venv/bin/python` on Mac/Linux or `.venv\Scripts\python.exe` on Windows.
This helps VS Code recognise imports; the launcher already uses this environment explicitly.

### Common problems

- **No such file run.py:** open the inner folder that actually contains `run.py`.
- **Python not found:** install Python, then restart VS Code so the terminal sees it.
- **Package download failure:** check the actual pip error and internet access; rerun the launcher.
  Avoid changing your system Python or using sudo pip. Python 3.11/3.12 offers a practical wheel target.
- **Port 8501 in use:** stop the previous server with Ctrl+C, or use the other URL Streamlit prints.
- **Map blank without internet:** use the water-mask comparison and table; Folium's web libraries and
  base tiles require external access. The analysis itself does not need them in synthetic mode.
- **Moving the folder to another computer:** delete only `.venv` and run the launcher again.
  Virtual environments are not portable.
- **Real download fails:** return to Synthetic demo for the presentation; do not claim simulated results are real.

## Optional manual commands (after launcher setup)

Mac/Linux:
```sh
.venv/bin/python -m pytest -q
.venv/bin/python -m riverguard.pipeline --synthetic
.venv/bin/python -m riverguard.pipeline --real
```
Windows PowerShell:
```powershell
.venv\Scripts\python.exe -m pytest -q
.venv\Scripts\python.exe -m riverguard.pipeline --synthetic
.venv\Scripts\python.exe -m riverguard.pipeline --real
```

## Real satellite mode

Choose **Real satellite data → Run analysis**. This needs internet access to Microsoft Planetary
Computer and its imagery storage. It may take substantial time and memory over the full study reach.
Coverage is not guaranteed for every requested year. Missing years cause a visible error; there is
no silent replacement with synthetic data. Start with 2–3 available years in `riverguard/config.py`
and a smaller BBOX if your computer struggles. At least two years are required.

The downloader reads each product's BOA reflectance scale and offsets from its metadata, masks
unusable SCL classes, combines overlapping products by acquisition day, and builds seasonal medians
with at least two valid observations per pixel. Nodata stays separate from land. Cached products have
configuration/calibration fingerprints. Annual grids must match exactly before analysis.

Calibration metadata, cloud screening, and a common season do NOT by themselves establish accurate
bank positions. Seasonal median images can smooth short events and do not represent one exact date.
Bilinear resampling and pixel size also introduce boundary uncertainty. Review image masks manually.

## What the model actually measures

- Land at one date becoming water at the next is a **land-to-water transition**.
- For each north–south strip, transition area / actual strip length gives **equivalent width**.
- This is not a river-bank transect measurement. It includes channel switching, sandbar turnover,
  flooding and classification error. Gross cumulative transitions can count a pixel more than once.
- The next-year scenario continues the historical mean annual equivalent-width change.
  There is no trained AI/ML model, physical river-flow model, or calibrated probability forecast.
- Rolling-origin backtest MAE checks the historical-mean rate baseline against subsequent intervals.
  It is not an independent validation of the water masks or of erosion accuracy.
- Thresholds 10 and 30 m/year are illustrative review classes, not official hazard thresholds.
- All-year common valid coverage is conservative; strips below 80% coverage receive no rate/class.
  Unmasked missing areas can still bias gross transition estimates. Coverage is displayed.
- Strips span the full image width and assume a roughly north–south reach. They are not river-centreline segments.

## Files and modules

| File | Responsibility |
|---|---|
| `run.py` | Beginner setup and dashboard launcher |
| `app.py` | Streamlit interface |
| `riverguard/acquire.py` | Satellite search, metadata calibration, compositing |
| `riverguard/ndwi.py` | NDWI and water mask |
| `riverguard/erosion.py` | Transition measurements and historical baseline |
| `riverguard/alerts.py` | Deterministic summary, review classes and optional map |
| `riverguard/synthetic.py` | Known simulated scene for demonstration and tests |
| `riverguard/pipeline.py` | Connect modules and write a complete run |

Results are separated into `outputs/synthetic` and `outputs/real`. Outputs include GeoTIFF masks
(0 land, 1 water, 255 nodata), GeoJSON, CSV, map HTML, summary, and a run manifest.
The ZIP includes generated synthetic results only, so you can inspect the interface immediately.

## Before using this for real decisions

Validate water masks with independently labelled images; compare bank positions with field or
expert reference data; control water-level differences; establish pixel/geolocation uncertainty;
compare forecast methods on held-out years; calibrate thresholds with qualified local experts.
A government-ready system would also need access control, audits, reliable hosting, accessibility,
community communication, maintenance funding and procedures for human review of alerts.

## References

- https://code.visualstudio.com/docs/python/python-tutorial
- https://odc-stac.readthedocs.io/en/latest/_api/odc.stac.load.html
- https://github.com/microsoft/PlanetaryComputer/issues/134
- https://planetarycomputer.microsoft.com/dataset/sentinel-2-l2a

See `REVIEW_AND_TESTS.md` for review findings and exactly what was tested.
