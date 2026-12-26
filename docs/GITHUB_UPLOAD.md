# Upload through your personal GitHub account

No upload has been made through the unrelated connected account. Use your own
account for the following steps. Never paste your password or access token into chat.

## Browser method

1. Sign into your personal GitHub account.
2. Create an empty repository named `RiverGuard`. Choose its visibility yourself.
   Do not initialise it with another README if using the Git method below.
3. Upload the contents of this project folder, keeping the folder structure.
4. Include `.github/workflows/tests.yml` and `.github/ISSUE_TEMPLATE/bug_report.md`.
   A Git upload is more reliable for hidden folders than drag-and-drop.
5. Exclude `.venv`, `data`, `outputs`, credentials and ZIP archives; `.gitignore`
   already lists them. Downloaded test results are delivered separately.
6. After upload, inspect the Actions tab for actual test results. Local passing
   tests do not prove that a GitHub Actions run has passed.

## Git method

In VS Code, open the project folder. In its terminal:

```bash
git init
git add .
git commit -m "Upgrade RiverGuard with automatic real satellite analysis"
git branch -M main
```

Copy the HTTPS repository URL from YOUR new repository, then run these commands
with your own URL replacing OWNER/RiverGuard:

```bash
git remote add origin https://github.com/OWNER/RiverGuard.git
git push -u origin main
```

Use the browser authentication prompt for your personal account if requested.
No repository URL or licence has been selected for you. After creating the repo,
use its actual Issues URL in the final report. Choose any public code licence
only after all project contributors agree.
