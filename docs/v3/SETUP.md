# ATLAS V3 development setup

This branch is a development checkpoint, not a deployable final V3 release. V2.2 is preserved in `archive/v2.2-before-v3`. Do not merge until the remaining gates in STATUS.md pass.

## Windows / VS Code

Open a terminal in the repository root. Use Python 3.11–3.13.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe scripts\setup_v3.py
.\.venv\Scripts\python.exe -m atlas.cli setup
.\.venv\Scripts\python.exe -m atlas.v3.cli doctor
.\.venv\Scripts\python.exe -m atlas.v3.cli import-context
.\.venv\Scripts\python.exe -m atlas.v3.cli fundamentals
.\.venv\Scripts\python.exe -m atlas.v3.cli news
.\.venv\Scripts\python.exe -m streamlit run app.py
```

The first command needs an installed Python 3.12. If `py -3.12` is unavailable, use a working supported Python executable. Setup inputs are hidden. The existing `atlas.cli setup` configures the developer password; V3 setup configures the additional connections. Neither means a live provider test has passed. Add `--ai` to fundamentals/news to request Groq explanations, bounded by the existing daily budget. No paid fallback is used.

Use the new `atlas.v3.cli` for V3 operations. Existing `atlas.cli update/run/train` still run legacy V2.2 logic and must not be used as V3 commands. `ATLAS_LEGACY_V22=1` displays the preserved legacy interface for regression review only.

## Cloud persistence

The isolated `atlas_v3.records` table is append-only and stores typed observations, sources, baselines, context, forecasts, outcomes, configuration and model metadata. Private large-object bucket: `atlas-v3-private`. Local SQLite is a cache/outbox. The existing V2 tables/files are unchanged.

The database schema is installed through recorded Supabase migrations; `schema.sql` records the reviewed SQL. Do not rerun it against the already-initialised project.

Create dedicated database LOGIN users in the Supabase SQL editor and grant each only the corresponding NOLOGIN group: `atlas_v3_reader`, `atlas_v3_worker`, or `atlas_v3_curator`. Use separate strong passwords and store the connection URIs privately through `scripts/setup_v3.py`. Do not give the worker membership in curator, postgres or a bypass-RLS role. Use the project's supported direct/pooler connection settings and SSL. Never paste credentials into GitHub or chat.

Run the weekly collector in a process with only its own database connection and Groq key. Run imports and fundamentals in a separate curator process. The weekly application must not inherit the curator connection from a common environment file on deployment. Public dashboard processes should have read-only access. Developer password controls are for local research; public administration needs proper deployment authentication before release.

```powershell
.\.venv\Scripts\python.exe -m atlas.v3.cli sync --role curator
.\.venv\Scripts\python.exe -m atlas.v3.cli sync --role worker
.\.venv\Scripts\python.exe -m atlas.v3.cli restore --role reader
```

A successful connector query does not configure these Python runtime connections. The private bucket exists but automatic blob upload/recovery is not yet wired; raw files currently remain in the ignored local data directory. Do not deploy to ephemeral storage until that path is finished and verified.

## Market inputs and evaluation

```powershell
.\.venv\Scripts\python.exe -m atlas.v3.cli download-market --start 2008-01-01 --end 2026-11-27
```

Only CL individual daily contracts are requested, in monthly batches. Raw responses are content-addressed under ignored `data/v3/finz`. This requires a locally configured purchased FinzData key; the ChatGPT connector does not share its key with Python. Avoid repeated full downloads; incremental ten-session refresh orchestration remains a release task.

Populate `config/v3/sessions.csv`, `expiries.csv` and `eia_releases.csv` using the adjacent example headers and reviewed official CME/EIA records. Do not set `verified=true` simply because a date was calculated. Session rows must cover the training range and future expiry buffers; holiday observation dates differ from open trading intervals. Publication times must include timezone offsets. Example files intentionally contain no fabricated dates.

```powershell
.\.venv\Scripts\python.exe -m atlas.v3.cli build-market
.\.venv\Scripts\python.exe -m atlas.v3.cli develop
```

`develop` resumes cached monthly-refit results and evaluates only 2019–2023. It does not access the final holdout, select a final calibration/abstention policy or issue forecasts. 2024 policy validation, freeze, retrospective holdout contamination review and final evaluation remain explicit follow-on work. No model winner or movement threshold has been invented.

## Sources and failures

EIA retrieval is active. OilPrice remains disabled pending the permission issue documented in the approved checklist. `ATLAS_OILPRICE_AUTOMATION_APPROVED=true` is only appropriate after that issue is resolved; it is not a technical bypass. S&P/OPEC are not automated adapters.

RSS timestamps use RFC email date parsing, preserving EST/EDT offsets. Missing dates are quarantined, not assigned guessed publication times. News has a Monday-to-Monday UTC window. Cached collection is six hours; a real deployed scheduler still needs configuring. AI failures preserve facts and links. They do not produce invented neutral forecasts.

After development has completed and its diagnostics have been reviewed, the next commands are:

```powershell
.\.venv\Scripts\python.exe -m atlas.v3.cli validate-policy
.\.venv\Scripts\python.exe -m atlas.v3.cli benchmark
.\.venv\Scripts\python.exe -m atlas.v3.cli forecast
```

These development commands now exist, but have not run on the real archive. Do not treat their presence as completed evaluation. The freeze and benchmark commands refuse to overwrite an existing result. Historical V2 exposure prevents claiming an independently untouched holdout without further audit. Forecasting waits if policy, verified calendar, final bars or eligible features are missing. An old forecast's original dates remain unchanged.
