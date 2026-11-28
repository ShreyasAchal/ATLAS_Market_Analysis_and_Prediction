# ATLAS V2.1 — Windows setup

Keep V2 intact. Extract this ZIP into a **new folder** and open the folder containing `app.py` in VS Code. Use a PowerShell terminal. Python 3.12 is tested; 3.11–3.13 is allowed. The Windows quoting error has been removed: the script no longer passes quoted Python code through `-c`.

## Upgrade from your working V2

1. Stop the old dashboard with **Ctrl+C** in its terminal.
2. In the new V2.1 terminal, check `python --version`.
3. Copy your private keys, data and model history with this command, replacing the path with the **old** V2 folder containing `app.py`:

```powershell
python .\scripts\migrate_v2.py --from "C:\path\to\old\ATLAS_V2"
```

This preserves the old folder, copies `.env` privately and backs up the research database. It refuses to overwrite an existing destination dataset. It does not copy your old virtual environment.

4. Install and initialise V2.1:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\setup_windows.ps1 -SkipKeys
```

The script installs dependencies, collects data, trains the market model and its short-feature fallback, then generates all three outlooks. **This update requests up to two AI judgments using your configured free-provider account.** There is no paid fallback. Retain free account settings at the provider; the local request limit is not a provider billing control.

5. Launch:

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Open the localhost URL in your browser. Your copied developer password still works. If none was configured, run the setup command below and restart the app.

## Fresh setup instead

Skip migration and run:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\setup_windows.ps1
```

Enter your FinzData/Groq keys and optional OpenRouter key at the hidden prompts. Choose a developer password of at least 12 characters. Input is intentionally invisible. No OpenAI account is required. Never paste `.env` into chat, reports or Git.

If the global `python` command is broken, pass the full path of a working Python executable using `-Python`. No script can repair a missing Python executable automatically.

## Manual installation if needed

Run each line separately and stop if a command fails:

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

## Using the site

**User mode:** price charts, three directional outlooks, combined interpretation, pop-up explanations and readable source links. No developer statistics, backend identifiers, raw diagnostics or settings.

**Developer mode:** sign in through the popup, then choose **Update data & generate outlook**. Inspect Sources, Diagnostics, Evaluation, History and Configuration. Each view has a **?** explanation. Sources and private records open in dialogs. Refreshing never retrains a model.

The fundamentals and macro cards should say **AI judgment** when the AI call succeeds. If they say **Rule-based fallback**, the displayed direction comes from transparent numeric rules, not AI. Open Diagnostics to see why the call failed. No-clear-direction is a valid abstention; a failed/no-evidence status is shown separately.

The included **demonstration snapshot** appears only before you have a live V2.1 record and is explicitly labelled as historical rule-based output. It is not live AI evidence or a performance claim.

## Commands after setup

```powershell
# Collect and generate the three-component outlook:
.\.venv\Scripts\python.exe -m atlas.cli update

# Generate using cached market data; still collect evidence and request AI if needed:
.\.venv\Scripts\python.exe -m atlas.cli outlook

# Reproduce the market model's stored predictions:
.\.venv\Scripts\python.exe -m atlas.cli verify

# Tests:
.\.venv\Scripts\python.exe -m pytest -q

# Change credentials/password privately, then restart:
.\.venv\Scripts\python.exe -m atlas.cli setup
```

Use the V2.1 `update`/`outlook` commands above. Older `analyze`, `benchmark-ai`, `export-review`, `refresh` and `train-factors` commands are retained for legacy V2 research and do not drive the new hybrid dashboard.

## Before presenting

- Update once, review the three methods and source dates, and open each reasoning popup.
- Check developer Diagnostics for rejected AI responses or source outages.
- Switch back to user mode before presenting. Keep the terminal running.
- State whether your demonstrated contextual judgments used AI or rule fallbacks.
- The combined score is a directional vote, **not a percentage probability**. Historical market-model metrics do not measure the accuracy of the new combined system.

The data/model/database folders and private keys remain excluded from Git. Back them up privately. This local demo login is not public multiuser authentication.
