# Public web deployment

The package is prepared for a Python/container host; it has not been deployed to a
public URL. Do not use GitHub Pages: it serves static files and cannot execute the
Streamlit/Python processing server.

## Container

From the repository root, with Docker installed:

```bash
docker build -t riverguard .
docker run --rm -p 8501:8501 -v riverguard-data:/data riverguard
```

Open http://localhost:8501 for a local container check. For a public deployment,
connect your personal repository to a host that builds Dockerfiles and routes
HTTPS traffic to the app's PORT. The entry point listens on 0.0.0.0 and honours
PORT (default 8501). The health endpoint is `/_stcore/health`.

The Docker image uses a non-root account. Mount a writable persistent disk at
`/data`, or set RG_STORAGE_DIR to the host's writable persistent mount. On a host
without persistence, a restart removes cached data and saved runs.

Alternatively install `requirements.lock.txt` using Python 3.12 and start:

```bash
python serve.py
```

## Runtime settings

| Variable | Default | Purpose |
|---|---|---|
| PORT | 8501 | Hosting port |
| RG_STORAGE_DIR | Project directory, /data in Docker | Cache and results root |
| RG_MAX_YEARS | 4 | Maximum real years per run |
| RG_MAX_PIXELS | 2500000 | Maximum pixels in a real target grid |
| RG_CA_BUNDLE | Unset | Optional trusted CA bundle for an institution/proxy |

Start with the quick-test reach and two dates on a single application instance.
Measure RAM, latency and storage use on your selected host before enabling larger
requests. The default full nine-year historical comparison exceeds the four-year
public limit; an operator can increase RG_MAX_YEARS after capacity testing.

One in-process semaphore protects browser-triggered jobs. It does not coordinate
multiple containers or command-line processes. Use one worker/replica for this
release. A larger service needs a shared queue, rate limits and shared storage.

Completed runs and request-specific input caches are retained, not automatically
pruned. Monitor disk space and apply a retention policy when no analysis is active.
Do not delete a run while a browser session may still be reading it.

External network access is required for Planetary Computer, its signing service
and Azure image storage. Map libraries/tiles also use external services. Satellite
data is fetched on a button click; there is no scheduled background monitoring.

## Before sharing the URL

1. Run `python -m pytest -q` in the deployed environment.
2. Confirm the health endpoint and browser work over HTTPS.
3. Fetch a new real quick-test analysis; inspect acquisition dates, coverage,
   scene records, the CSV and ZIP download.
4. Restart the service and check persistence.
5. Confirm no .env, credentials, private reports or signed URLs are in the repo.
6. Record the actual public-host test separately from the local/Linux integration.

A Docker build and public-host acceptance test were not executed in the supplied
workspace. Provider limits, account configuration and hosting costs must be checked
with your selected hosting service before deployment.
