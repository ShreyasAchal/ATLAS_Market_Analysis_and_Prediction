# ATLAS --- AI-Driven Tracking and Analysis of Financial Markets

**ATLAS** is an AI-driven market intelligence and forecasting framework
for analysing the short-term direction of **West Texas Intermediate
(WTI) crude oil futures (NYMEX: CL)** over a five-session horizon.

The system brings together three complementary sources of analysis:

1.  **Market analysis** --- a statistical model uses historical price
    and volume data to estimate the probability of a higher close.
2.  **Commodity fundamentals** --- source-linked information about crude
    oil supply and demand is assessed to understand potential pressure
    on the market.
3.  **Macroeconomic and news analysis** --- economic releases and
    relevant news are examined for developments that may influence crude
    oil prices.

The component assessments are combined into an overall outlook and
presented through a local Streamlit dashboard. Users can inspect the
market chart, component estimates, supporting source material,
explanations, diagnostics and saved forecast history.

ATLAS is intended as an **analytical and decision-support tool**, not an
automated trading system. Its probabilities are estimates, not
calibrated confidence or guarantees of future performance.

------------------------------------------------------------------------

## Current release: V2.2

V2.2 includes the following main capabilities:

-   A fixed source pool covering EIA, FRED, Federal Reserve releases and
    OilPrice RSS, with optional CNBC energy RSS.
-   Passage-based AI assessment, where Python selects and supplies
    source passages for the contextual components.
-   Validation of AI responses, with one bounded repair attempt per
    role.
-   Retention of valid individual signals when a complete component
    response cannot be accepted.
-   Separate quality labels and conservative quality adjustment for
    contextual estimates.
-   AI synthesis using usable component assessments and their accepted
    evidence.
-   Equal-vote and quality-weighted comparison outputs.
-   Clear unavailable states, explanations, source links and separate
    user/developer views.
-   Versioned forecast history, configuration records, forward
    probability-error scoring and baseline comparison.

The market model is evaluated separately from the contextual
assessments. Historical results have not established a convincing
advantage over the simple baseline, and the combined system still
requires prospective evaluation.

## Repository structure and file guide

The repository contains the application, its analytical modules, setup
utilities, documentation and validation evidence.

### Main application and analytical modules

  -----------------------------------------------------------------------
  File / directory                    Purpose
  ----------------------------------- -----------------------------------
  `app.py`                            Main Streamlit application.
                                      Provides the dashboard, charts,
                                      explanations, dialogs and local
                                      developer controls.

  `src/atlas/`                        Main Python package containing the
                                      ATLAS application and supporting
                                      modules.

  `evidence22.py`                     Collects information from the
                                      configured sources and applies
                                      recency and duplicate checks.

  `reasoner22.py`                     Handles AI requests, passage
                                      validation, bounded repair and
                                      rough directional estimates.

  `hybrid22.py`                       Coordinates component assessments,
                                      synthesis, baselines, saved runs
                                      and scoring.

  `model.py`, `market.py`             Statistical market modelling and
                                      the existing chronological
                                      modelling workflow.

  `finz.py`, `crosscheck21.py`        Retrieves a separate
                                      futures-contract feed and supports
                                      price comparison. Yahoo and
                                      FinzData series are kept separate
                                      rather than blindly combined.
  -----------------------------------------------------------------------

The source modules are located under `src/atlas/`. Earlier research
modules and documentation are retained for reproducibility; they do not
drive the current V2.2 dashboard.

### Setup and migration

  -----------------------------------------------------------------------
  File / directory                    Purpose
  ----------------------------------- -----------------------------------
  `START_HERE.md`                     Detailed Windows and VS Code setup
                                      guide, migration instructions,
                                      launch commands and
                                      troubleshooting. Read this before
                                      running the application.

  `scripts/`                          Windows setup and launch utilities,
                                      along with the non-overwriting
                                      V2.1-to-V2.2 migration script.

  `requirements-tested.txt`           Tested Python dependency set used
                                      by the setup process.

  `pyproject.toml`                    Python project and development-tool
                                      configuration, including editable
                                      installation and test dependencies.
  -----------------------------------------------------------------------

### Documentation and validation

  -----------------------------------------------------------------------
  File / directory                    Purpose
  ----------------------------------- -----------------------------------
  `docs/V22_IMPLEMENTATION.md`        V2.2 implementation decisions,
                                      observations, limitations and
                                      release notes.

  `reports/validation22/`             Validation evidence associated with
                                      the V2.2 release.
  -----------------------------------------------------------------------

Runtime files such as API credentials, working datasets, binary models
and the SQLite forecast-history database are not included in the release
repository. They are created locally during setup.

------------------------------------------------------------------------

## Requirements

The documented setup is for **Windows using PowerShell and VS Code**.

-   Python **3.11--3.13** (Python 3.12 is tested).
-   Git, if cloning the repository.
-   Internet access for public data collection and configured
    AI-provider requests.
-   An AI-provider API key for live contextual AI assessments.

The default AI configuration uses Groq with `openai/gpt-oss-120b`. No
paid OpenAI account is required. Provider access, model availability and
request quotas still apply.

> **Important:** Never commit API keys, `.env` files, passwords or other
> credentials to GitHub. Configure them locally through the setup
> process.

------------------------------------------------------------------------

## How to install and run

For the full Windows/VS Code workflow, migration instructions and
troubleshooting, follow **[START_HERE.md](START_HERE.md)**. The
essential steps are outlined below.

### 1. Open the project

Clone or download the repository, extract it into a new folder, and open
the V2.2 project folder---the folder containing `app.py`---in VS Code.

Open a PowerShell terminal in that folder.

### 2. Optional: migrate an existing V2.1 installation

If you already have a V2.1 installation, stop its running Streamlit
process with `Ctrl+C`. From the new V2.2 folder, run the migration
script, replacing the example path with the location of your old V2.1
folder containing `app.py`:

``` powershell
python --version
python .\scripts\migrate_v2.py --from "C:\path\to\your\ATLAS_V2_1"
```

Migration copies private settings, provider choices, data/model history
and the SQLite database. It preserves the old folder and does not
overwrite an existing destination dataset. It does not copy the old
virtual environment.

### 3. Install dependencies and initialise ATLAS

For an existing installation migrated from V2.1:

``` powershell
powershell -ExecutionPolicy Bypass -File .\scripts\setup_windows.ps1 -SkipKeys
```

For a fresh installation, run the setup script without `-SkipKeys`:

``` powershell
powershell -ExecutionPolicy Bypass -File .\scripts\setup_windows.ps1
```

During a fresh setup, enter the requested provider keys at the hidden
prompts and set a developer password of at least twelve characters. The
setup process installs dependencies, collects public data, trains the
market model and its short-feature fallback, and generates the component
assessments and combined outlook. Allow several minutes for the initial
setup.

If a setup command fails, stop and inspect the first error before
proceeding.

### 4. Check AI configuration and launch the dashboard

Check which AI methods are configured:

``` powershell
.\.venv\Scripts\python.exe -m atlas.cli ai-status
```

Launch the Streamlit application:

``` powershell
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Open the localhost URL printed in the terminal. Keep the terminal
running while using the dashboard.

### 5. Update data and generate a new outlook

From the developer view, use **Update data & generate outlook**, or run:

``` powershell
.\.venv\Scripts\python.exe -m atlas.cli update
.\.venv\Scripts\python.exe -m atlas.cli ai-status
```

Additional commands:

``` powershell
# Bypass the six-hour source cache
.\.venv\Scripts\python.exe -m atlas.cli update --force

# Reproduce cached-source output with AI disabled
.\.venv\Scripts\python.exe -m atlas.cli update --offline

# Score completed V2.2 five-session outcomes
.\.venv\Scripts\python.exe -m atlas.cli score

# Replay stored market-model predictions
.\.venv\Scripts\python.exe -m atlas.cli verify

# Update private keys or developer password
.\.venv\Scripts\python.exe -m atlas.cli setup

# Run the test suite
.\.venv\Scripts\python.exe -m pytest -q
```

------------------------------------------------------------------------

## Understanding the outputs

After a successful AI generation, the expected methods are:

  -----------------------------------------------------------------------
  Output                              Expected method
  ----------------------------------- -----------------------------------
  Market                              Statistical market model, or its
                                      labelled short-feature fallback

  Fundamentals                        AI assessment

  Macro and news                      AI assessment

  Combined                            AI synthesis
  -----------------------------------------------------------------------

The dashboard may show alternative methods when an AI response is
unavailable or fails validation:

-   **AI partial signals** --- valid individual AI signals were retained
    even though the complete response or repair was rejected.
-   **Rule-based fallback** --- numerical rules were used instead of an
    accepted AI assessment.
-   **Quality-weighted fallback** --- AI synthesis was unavailable, so
    the combined estimate was calculated using the available component
    quality weights.
-   **Awaiting evidence** --- there was not enough usable information to
    produce an estimate.

A successful assessment may still show **no clear direction**. This is
an intentional outcome, not an application error.

------------------------------------------------------------------------

## Limitations and responsible interpretation

-   Market-model evaluation has not established a convincing improvement
    over the baseline.
-   AI and rule-based percentages are rough, unvalidated estimates; they
    are not proven accuracy, calibrated confidence or certainty.
-   The market-model probability is also an uncalibrated statistical
    estimate.
-   The two outcome classes are **higher** and **not higher**; not
    higher includes an unchanged close.
-   A 50% estimate indicates no directional preference. It does not
    predict that the price will remain unchanged.
-   Correct source links establish which evidence was used, but do not
    prove that an AI interpretation or forecast is correct.
-   News coverage, source availability, provider limits and differing
    update schedules can affect the evidence available to the system.
-   Yahoo and FinzData contract series are not automatically
    interchangeable and are not blindly stitched together.
-   Local developer authentication is a demonstration control, not
    public multi-user security.
-   The included historical demo is a labelled rules-only snapshot, not
    a live AI-generated forecast. Check `ai-status` and the dashboard
    diagnostics to confirm the methods actually used in a live run.

For implementation details and release-specific limitations, see
**[docs/V22_IMPLEMENTATION.md](docs/V22_IMPLEMENTATION.md)**. For setup
and troubleshooting, see **[START_HERE.md](START_HERE.md)**.

------------------------------------------------------------------------

## Project scope

The current implementation focuses on WTI crude oil futures. The broader
aim is to develop a reusable framework for bringing together
quantitative market analysis and contextual information, with potential
future extension to other futures markets and commodities once data
quality and evaluation support those extensions.
