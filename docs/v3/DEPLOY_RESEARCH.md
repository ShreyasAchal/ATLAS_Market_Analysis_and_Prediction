# Read-only research deployment

Use the pushed `v3-development` branch of the existing ATLAS GitHub repository. Do not merge into main merely to deploy this preview.

- Python 3.12.
- Build: `pip install -r requirements.txt`
- Start: `sh scripts/start_research.sh`
- Health endpoint: `/_stcore/health`.
- Free web-service plan only; no paid worker, database or disk is requested.
- No API keys or database URLs are required for this read-only snapshot.
- Keep automatic deployments off until the preview has been reviewed.

The snapshot explicitly shows historical EIA data and model evaluation, not live forecasts. Monthly/annual context retains its existing review labels. Weekly news is unavailable until fresh collection. No paid FinzData bars or model pickle are included in public deployment files.

Render account reauthentication is required before creating and verifying a hosted service. A local test passing is not a cloud deployment.
