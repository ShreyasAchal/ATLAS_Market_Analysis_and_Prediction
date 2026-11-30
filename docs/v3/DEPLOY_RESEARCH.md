# Run, merge and deploy the V3 research dashboard

## Local review (Windows / VS Code)

Update the existing working folder from the latest `v3-development` branch. If using Download ZIP, merge the extracted contents into the working folder and replace matching source files; retain `.venv`, `.env`, private `data` and `artifacts` folders. A ZIP is not a Git checkout, which explains the local Streamlit Deploy button's missing-remote error. Deployment through Community Cloud can select the repository directly.

From the directory containing `app.py`:

```powershell
.\.venv\Scripts\python.exe -m pip install -e .
$env:ATLAS_RESEARCH_SNAPSHOT = "1"
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Open http://localhost:8501. Stop an existing server with Ctrl+C before restarting; use Ctrl+F5 in the browser. Review both appearance modes, quote popover, forecast popup, indicator table, monthly watchlist, annual context and market chart layout.

## Merge after review

1. Open the repository on GitHub.
2. Select Pull requests, then New pull request.
3. Set **base: main** and **compare: v3-development**.
4. Review Files changed and checks; create the pull request.
5. If checks pass and no conflicts remain, choose Merge pull request, then Confirm merge. Preserve the V3 branch for now.

The existing main release is preserved in Git history. Do not resolve conflicts by replacing unrelated changes. These instructions do not themselves merge or deploy anything.

## Streamlit Community Cloud

Use https://share.streamlit.io rather than the local Deploy button.

1. Sign in with the GitHub account that can access this repository; select its workspace.
2. Choose Create app and the option for an existing app.
3. Enter:
   - Repository: `ShreyasAchal/ATLAS_Market_Analysis_and_Prediction`
   - Branch: `main` **after merging**; use `v3-development` for a preview before merging.
   - Main file path: `app.py`
4. Under Advanced settings, choose **Python 3.12**.
5. In Secrets, enter this top-level TOML value:

```toml
ATLAS_RESEARCH_SNAPSHOT = "1"
```

6. Save and deploy. Dependencies are declared in `requirements.txt`; no custom start command is required on Community Cloud.

Official instructions: https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy . Community Cloud updates an app when the deployed branch changes. Keeping experiments on a development branch while hosting main prevents unfinished changes from immediately appearing on the main site.

## What this deployment includes

The repository contains a read-only saved research snapshot, the website, EIA history, curated context and historical evaluation. It does **not** include the private FinzData chart cache, the trained private model artifact or a current forecast. The website reports missing information rather than inventing a current outlook. Developer access remains unavailable unless a private password hash is configured.

Your local `data/v3/display` folder is not transferred by GitHub or a Cloud deployment. Reproducing those detailed private charts online requires a separate private storage/load integration and checking the provider's display permissions. Adding an API key alone does not run the display refresh. Do not upload keys or the paid dataset to the public repository to work around this.

No API keys or database credentials are needed for the saved public snapshot. Live refreshes, forecast generation and persistent private storage are separate deployment tasks.

## Render alternative

- Runtime: Python 3.12.
- Build command: `pip install -r requirements.txt`.
- Start command: `sh scripts/start_research.sh`.
- Health check: `/_stcore/health`.
- Use the free web-service option if available; no paid resources are required for the preview.

The startup script binds to `0.0.0.0` and uses the host's `PORT`. This is locally smoke-tested; it is not evidence of a successful hosted deployment. Render is not necessary if Community Cloud meets the preview requirements.
