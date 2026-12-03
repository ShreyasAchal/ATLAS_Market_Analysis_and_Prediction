# ATLAS — AI-Driven Tracking and Analysis of Financial Markets

ATLAS is an integrated market-research workspace that brings price behaviour, physical supply and demand, and news into one explainable dashboard. **V3.0** uses **West Texas Intermediate (WTI) crude oil futures (NYMEX: CL)** as its initial application, with a market-direction estimate over **three trading sessions**.

**[Open the deployed ATLAS dashboard](https://atlasmarketanalysisandprediction-gciraebuupckhzgqttdldw.streamlit.app/)**  
**[V3.0 release — Integrated Market Intelligence](https://github.com/ShreyasAchal/ATLAS_Market_Analysis_and_Prediction/releases/tag/V3.0-submission)**

The system has three analytical components:

- **Market Data:** Uses individual-contract prices, volume and nearby-contract features to estimate bullish, neutral or bearish movement.
- **Fundamentals:** Interprets 13 EIA petroleum indicators through seasonal baselines, recent changes and linked economic groups.
- **News and Context:** Collects relevant weekly news and provides source-linked interpretations alongside curated monthly and annual context.

The outputs appear together as **one market forecast with independent contextual checks**. Where their time windows align, fundamentals and news can support, oppose or qualify the outlook. They are not averaged into a combined probability and do not change the market model's probabilities.

---

## Version History

| Version | Overview |
|---|---|
| V0.1 | Initial implementation and research prototype establishing the project's market-analysis workflow. |
| V2.1 | Earlier working application release, providing the foundation for the subsequent V2.2 development. |
| V2.2 | Expanded three-component framework with AI validation, component synthesis, diagnostics and forecast history. |
| **V3.0** | Integrated research workspace with a three-session futures model, independent seasonal fundamentals and news context, interactive forecast windows, and protected cloud persistence. |

## Current Version — V3.0

V3.0 focuses on making market evidence inspectable, dated and reproducible, with separate responsibilities for numerical analysis and AI-assisted explanation.

Key features:

- **Retained market model:** Histogram gradient boosting with 11 price/volume and nearby-contract features, a five-year fitting window and a volatility-scaled three-session classification target. Logistic regression and momentum remain comparisons.
- **Contract-aware data handling:** Session and expiry checks, volume-based contract selection and same-contract outcome comparisons. Missing prices remain gaps.
- **Dated forecast availability:** Completed-session preliminary bars may be used for inference with their provider flags and revision warnings retained. Training and final outcome scoring remain final-only. If the latest session is unavailable, an eligible older forecast retains its original reference and target dates.
- **Seasonal fundamentals:** Five-year historical baselines, weekly changes, grouped tentative indications and a separate formal assessment. AI commentary does not overwrite the Python calculations.
- **News and context:** Reporting-window filters, URL/title duplicate handling, article or RSS extraction, evidence links and directional interpretation. Weekly AI cannot overwrite curated monthly or annual records.
- **Interactive dashboard:** Full-page landing view, light/dark appearance, top navigation, overview and component pages, explanation popups, seasonal charts and selectable monthly three-session forecast windows.
- **Protected online operations:** Supabase administrator sign-in, separate reader access, administrator-triggered refreshes and immutable private releases that can be restored after an application restart.

Groq is used for optional AI explanations; the configured default model is `openai/gpt-oss-120b`. EIA retrieval is active. OilPrice automation remains disabled pending permission; S&P Global is not an integrated news adapter.

## Repository Structure

| File / Directory | Description |
|---|---|
| `app.py` | Streamlit entry point; routes to the V3 dashboard by default. |
| `src/atlas/v3/` | Current analytical pipelines, evaluation, storage and interface modules. |
| `src/atlas/v3/dashboard.py`, `ui.py`, `assets/` | Dashboard layout, presentation helpers and appearance styles. |
| `src/atlas/v3/market.py`, `primary.py`, `inference.py` | Contract features, retained market model and inference handling. |
| `src/atlas/v3/monthly_market.py`, `market_view.py` | Monthly forecast index, selected three-session windows and chart presentation. |
| `src/atlas/v3/fundamentals.py`, `tentative.py` | EIA baselines, deterministic assessment and grouped tentative indications. |
| `src/atlas/v3/news.py`, `ai.py` | News retrieval and validation of AI-assisted explanations. |
| `src/atlas/v3/cloud.py`, `cloud_operations.py`, `cloud_ui.py` | Private release persistence, access checks and browser-based administration. |
| `config/v3/` | Model policy and session, expiry and publication reference configuration. |
| `scripts/` | Setup, research and deployment utilities. |
| `docs/v3/` | Design decisions, experiments, implementation checkpoints and operation guides. |
| `tests/` | Regression tests for analytical, interface and storage behaviour. |

Earlier modules and documentation are retained for reference and reproducibility. Some documents describe earlier development checkpoints; use [online operations](docs/v3/ONLINE_OPERATIONS.md) together with [monthly forecast windows and preliminary inference](docs/v3/MONTHLY_MARKET_WINDOWS.md) for the current deployed workflow.

## Setup Requirements

- Python **3.12 recommended** for the pinned dependency environment.
- Git and a terminal; the commands below use Windows PowerShell. VS Code is optional.
- Internet access for installation and provider refreshes.
- FinzData credentials and appropriate provider access for private market-data retrieval.
- A Groq API key for optional AI explanations.
- Supabase configuration and approved administrator/reader accounts for private cloud operations.

The saved public research snapshot can be opened without provider keys. API credentials, the private FinzData archive and the fitted private model are not included in the public repository. Keep secrets in local configuration or Streamlit Secrets; never commit credentials, private bundles or model binaries to GitHub.

## Installation and Execution

**1. Clone the repository and open its folder.**

```powershell
git clone https://github.com/ShreyasAchal/ATLAS_Market_Analysis_and_Prediction.git
cd ATLAS_Market_Analysis_and_Prediction
```

Run the following commands from the directory containing `app.py` and `src/`.

**2. Create the environment and install dependencies.**

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

The first command requires an installed Python 3.12. The requirements file also installs the local package. Installation does not download the private archive, train a model or generate a current forecast.

**3. Check the V3 configuration.**

```powershell
.\.venv\Scripts\python.exe -m atlas.v3.cli doctor
```

Missing credentials or private inputs are expected for a snapshot-only preview. The doctor command checks presence; it does not establish successful provider connections or model validity.

**4. Launch ATLAS.**

```powershell
$env:ATLAS_RESEARCH_SNAPSHOT = "1"
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Open the localhost address displayed in the terminal and keep the terminal running. This starts the saved research preview, not an automatically refreshed live feed.

For the hosted application, use the **[deployed dashboard](https://atlasmarketanalysisandprediction-gciraebuupckhzgqttdldw.streamlit.app/)**. Approved administrators can use **Developer mode → Research operations** to restore a private bundle, refresh fundamentals/news/charts, update market data and generate or score forecasts. The market sequence is **Update market data → Generate forecast**.

Follow [browser-based setup and operations](docs/v3/ONLINE_OPERATIONS.md) for Streamlit Secrets, separate Supabase reader/admin accounts and private release recovery. Set `ATLAS_RESEARCH_SNAPSHOT = "0"` only after the saved cloud release and reader access are configured and checked. Hosted refreshes use the approved fitted artifact; they do not retrain the model or run a background schedule.

For a separate deployment, [deployment instructions](docs/v3/DEPLOY_RESEARCH.md) cover Streamlit Community Cloud and the Render startup alternative. Community Cloud uses this repository, the `main` branch, `app.py` and Python 3.12. Read its original snapshot instructions together with the later online-operations guide.

Use `atlas.v3.cli` for V3 command-line operations. The older `atlas.cli update/run/train` commands belong to the preserved V2.2 workflow.

## Current Results, Limitations and Future Work

On **394 common retrospective forecast origins**, the retained model achieved:

| Measure | Retained boosting model | Comparison |
|---|---:|---:|
| Balanced accuracy | **38.60%** | 35.23% momentum |
| Macro-F1 | **0.3790** | 0.3523 momentum |
| Log loss — lower is better | 1.0947 | **1.0914** matching historical-frequency baseline |
| Brier score — lower is better | 0.6630 | **0.6620** matching historical-frequency baseline |

The directional gain is **3.37 percentage points**, not a trading return or confidence in the next forecast. Probability quality did not improve over the matching frequency baseline. The 95% paired block-bootstrap interval for the macro-F1 improvement was **−0.0510 to +0.0957**, including zero. The review period was reused during research, so these results are not an independent final test.

Recorded release verification included **155 passing automated tests**, one optional legacy test skipped, **200 formula cross-checks without mismatches**, Windows/Ubuntu checks and an incognito reader check. These establish tested software behaviour, not predictive profitability or comprehensive security.

Current limitations include:

- Provider revisions, preliminary recent bars and incomplete first-publication data history.
- Remaining uncertainty in historical calendar reconciliation, data coverage and changing market regimes.
- Limited approved news coverage and AI interpretations that still require inspection.
- Overlapping forecast windows and repeated model selection during retrospective review.
- No established prospective forecasting advantage; trading costs, slippage and profitability were not evaluated.
- Explicit administrator refreshes rather than an unattended live scheduler. Historical chart reconstructions are distinguished from forecasts actually issued before their outcomes.

Future work prioritises **prospective evaluation with a frozen policy**, stronger data finality and revision records, broader approved news coverage, and operational refinements. The architecture can extend to other commodities, but each requires its own fundamentals research, contract/data checks, sources, training and evaluation.

ATLAS is a **research prototype**, not a trading recommendation or automated execution system.

**Project developed by Shreyas Achal**  
Department of Computer Science and Engineering  
Shiv Nadar University, Delhi NCR

© 2026 Shreyas Achal. Project work developed as part of academic and independent research at Shiv Nadar University.
