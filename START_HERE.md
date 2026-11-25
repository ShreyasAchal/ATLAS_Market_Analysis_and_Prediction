# ATLAS V2.2 — Windows / VS Code

Extract into a **new folder** and keep your working V2.1 folder. Open `ATLAS_V2_2`, containing `app.py`, in VS Code. Use a PowerShell terminal. Python 3.12 is tested; the project supports Python 3.11–3.13.

## 1. Stop V2.1 and migrate

Press **Ctrl+C** in the terminal running the old site. In the **new V2.2 folder**, run the following, replacing the path with your **old V2.1 folder containing app.py**:

```powershell
python --version
python .\scripts\migrate_v2.py --from "C:\path\to\your\ATLAS_V2_1"
```

Migration copies your private `.env`, public provider choices, data/model history and SQLite database. It preserves your developer password, leaves the old folder unchanged and refuses to overwrite an existing destination dataset. It does not copy `.venv`. Previous forecasts remain in their original database namespaces; the V2.2 dashboard shows V2.2 records.

## 2. Install and initialise

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\setup_windows.ps1 -SkipKeys
```

This installs dependencies, collects public data, trains the market model and short-feature fallback, then generates the three assessments and combined outlook. Allow several minutes. Stop if a command fails and read its first error.

For a fresh installation, skip migration and omit `-SkipKeys`. Enter keys at the hidden prompts and set a developer password of at least twelve characters. No paid OpenAI account is required. Do not post keys in chat.

Default AI: Groq `openai/gpt-oss-120b`. Migration preserves your provider/model settings. OpenRouter requires a fixed model ending in `:free`, with no automatic paid-model fallback. A successful full run usually uses three AI calls; one repair per role permits up to six. The local default limit is twelve requests per UTC day. Provider quotas also apply; the local limit is not a billing control.

Requests use compact evidence packets. When the provider reports low remaining token capacity, the next call can pause for up to one minute. Longer resets are reported for a later retry. Allow the update to finish instead of clicking repeatedly.

If the global `python` command is broken, pass a working executable with `-Python "C:\full\path\to\python.exe"`. The earlier PowerShell quoting bug is avoided: setup uses `--version`, not quoted inline Python.

## 3. Check AI status and launch

```powershell
.\.venv\Scripts\python.exe -m atlas.cli ai-status
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Open the localhost link printed in the terminal and leave the terminal running.

| Output | Expected method after successful AI generation |
|---|---|
| Market | Statistical market model, or its labelled short-feature fallback |
| Fundamentals | AI judgment |
| Macro & news | AI judgment |
| Combined | AI synthesis |

`AI partial signals` means valid individual AI signals survived a failed overall response/repair. `Rule-based fallback` means numerical rules were used. `Quality-weighted fallback` means the combined AI synthesis was unavailable. `Awaiting evidence` means no usable estimate. A successful assessment may legitimately show no clear direction.

## Updating and troubleshooting

Sign in as developer and click **Update data & generate outlook**, or run:

```powershell
.\.venv\Scripts\python.exe -m atlas.cli update
.\.venv\Scripts\python.exe -m atlas.cli ai-status
```

Additional commands:

```powershell
# Bypass the six-hour source cache:
.\.venv\Scripts\python.exe -m atlas.cli update --force

# Reproduce cached-source output with AI disabled:
.\.venv\Scripts\python.exe -m atlas.cli update --offline

# Score completed V2.2 five-session outcomes:
.\.venv\Scripts\python.exe -m atlas.cli score

# Replay stored market-model predictions:
.\.venv\Scripts\python.exe -m atlas.cli verify

# Change private keys/password, then restart the site:
.\.venv\Scripts\python.exe -m atlas.cli setup

# Run checks:
.\.venv\Scripts\python.exe -m pytest -q
```

| Message/situation | Action |
|---|---|
| Key not configured | Run `setup`, enter the key privately, restart and update. |
| HTTP 401 / 403 | Check provider key, account verification and model access. |
| HTTP 429 / local daily limit | Check quota and wait for its reset; repeated updates consume more requests. |
| Validation/repair failure | Developer → Diagnostics → inspect component/combined validation. Review supported passages rather than removing checks. |
| News sources visible but macro unavailable | Check AI diagnostics. Collected news is not automatically accepted reasoning; FRED is only a numerical fallback. |
| RSS summary only | Feed text is usable, but full article extraction failed. Summary-based reasoning receives lower quality weight. |
| FinzData failed | Yahoo remains the forecast input. Inspect entitlement/schema separately; different contract series are not blindly joined. |
| Reference date is old | Refresh. More than two missing completed reference sessions blocks a new outlook; missing prices are not invented. |

## Presentation and limitations

User mode shows charts, estimates, source links and popup explanations. Developer mode contains diagnostics, evaluation, configurations and history with `?` explanations. Sign out before presenting.

AI and rule percentages are **rough, unvalidated estimates**, not proven accuracy or surety. The market percentage is an uncalibrated statistical estimate. AI estimates are conservatively adjusted and rounded to five points. The other outcome is **not higher**, including unchanged. Fifty percent means no directional preference, not a flat-price prediction.

The included demo is a labelled historical rules-only snapshot, not live AI. Private live keys were unavailable during release testing; check actual methods with your own keys before presenting. Market-model evaluation still shows no convincing advantage over baseline, and synthesis has no established forward accuracy yet.

See `docs/V22_IMPLEMENTATION.md` for the change record. Legacy `analyze`, `refresh`, `train-factors` and related V2 commands do not drive this dashboard; use `update`.

## Manual install if the setup script fails

Run each line separately, stopping at any error. Skip `setup` if migration already copied valid private settings.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-tested.txt
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m atlas.cli setup
.\.venv\Scripts\python.exe -m atlas.cli collect
.\.venv\Scripts\python.exe -m atlas.cli train
.\.venv\Scripts\python.exe -m atlas.cli train-short
.\.venv\Scripts\python.exe -m atlas.cli update
.\.venv\Scripts\python.exe -m streamlit run app.py
```
