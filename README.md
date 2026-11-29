# ATLAS V3 development branch

V3 is being built incrementally on V2.2. Start with [V3 setup](docs/v3/SETUP.md) and [implementation status / remaining gates](docs/v3/STATUS.md). This branch is not yet a validated release. Main and the V2.2 archive are unchanged.

---


# ATLAS — AI-Driven Tracking and Analysis of Financial Markets

ATLAS is an AI-driven market intelligence and forecasting framework designed to analyse the short-term direction of **West Texas Intermediate (WTI) crude oil futures (NYMEX: CL)** over a five-session horizon.

The system combines three analytical components:

- **Market Analysis:** Uses historical price and volume data to estimate market direction through a statistical model.
- **Commodity Fundamentals:** Examines supply, demand, inventory and production-related developments.
- **Macroeconomic and News Analysis:** Evaluates economic releases and relevant news for potential market implications.

The outputs are combined into an overall market outlook and presented through an interactive Streamlit dashboard, with supporting evidence and explanations.

---

## Version History

| Version | Overview |
|---|---|
| V0.1 | Initial implementation and research prototype establishing the project's market-analysis workflow. |
| V2.1 | Earlier working application release, providing the foundation for the subsequent V2.2 development. |
| **V2.2** | Expanded three-component framework with improved evidence collection, AI validation, component synthesis, diagnostics and forecast history. |

## Current Version — V2.2

V2.2 focuses on making the analytical workflow more structured, explainable and reproducible.

Key features:
- Statistical market model with a short-feature fallback.
- Source-linked commodity fundamentals and macro/news assessments.
- Passage-based AI processing with response validation and limited repair attempts.
- AI synthesis alongside equal-vote and quality-weighted comparisons.
- Interactive dashboard with market charts, explanations and source links.
- Developer workspace for diagnostics, configurations, evaluation and forecast history.

The default AI provider is Groq, using `openai/gpt-oss-120b`.

## Repository Structure

| File / Directory | Description |
|---|---|
| `app.py` | Main Streamlit dashboard and application interface. |
| `src/atlas/` | Core application and analytical source modules. |
| `evidence22.py` | Source collection, recency checks and duplicate handling. |
| `reasoner22.py` | AI assessments, evidence validation and response repair. |
| `hybrid22.py` | Component combination, synthesis, baselines and forecast scoring. |
| `model.py`, `market.py` | Statistical market modelling. |
| `finz.py`, `crosscheck21.py` | Separate futures-contract data and price comparison. |
| `scripts/` | Setup and application utilities. |
| `docs/` | Implementation documentation and technical notes. |
| `reports/validation22/` | V2.2 validation evidence. |
| `START_HERE.md` | Setup, installation and execution instructions. |

Earlier research modules and documentation are retained for reference and reproducibility.

## Setup Requirements

- Windows 10/11
- Python 3.11–3.13 (Python 3.12 tested)
- VS Code
- Internet connection
- Groq API key for live AI assessments

API credentials and local runtime data are not included in the repository. Configure credentials locally and never commit them to GitHub.

## Installation and Execution

**1. Clone the repository and open its folder in VS Code.**

Open a PowerShell terminal in the directory containing `app.py`.

**2. Run the setup script.**

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\setup_windows.ps1
```

Enter the required API credentials through the hidden prompts and configure a developer password when requested.

The setup process installs dependencies, collects data, trains the market models and generates the initial assessments.

**3. Check AI configuration.**

```powershell
.\.venv\Scripts\python.exe -m atlas.cli ai-status
```

**4. Launch ATLAS.**

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Open the localhost address displayed in the terminal. Keep the terminal running while using the application.

For additional commands and troubleshooting, refer to `START_HERE.md`.

## Current Results, Limitations and Future Work

The current market model has not demonstrated a convincing improvement over its historical baseline. The contextual and combined assessments also require further prospective evaluation.

Performance is currently limited by:
- Missing observations and differences in data-source update schedules.
- Incomplete historical contract and rollover information.
- Limited news-source coverage and occasional AI validation failures.
- The absence of sufficient forward observations to establish combined-system accuracy.

Future development will focus on improving data quality, evidence validation and contract alignment, followed by prospective evaluation of the individual components and their combined outputs. Additional market inputs, more complex models and other commodities can be explored as the framework develops.

**Project developed by Shreyas Achal**  
Department of Computer Science and Engineering  
Shiv Nadar University, Delhi NCR

© 2026 Shreyas Achal. Project work developed as part of academic and independent research at Shiv Nadar University.
