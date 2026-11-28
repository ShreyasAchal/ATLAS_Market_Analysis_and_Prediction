# Implementation status — 29 October 2026

## Completed in this implementation increment

- Modular Python project, Windows setup instructions, Git ignore rules, versioned configuration and dependency records.
- Keyless collection of Yahoo daily CL=F data, EIA inventory/table/summary, FRED dollar index and two-year yield, EIA/Federal Reserve RSS and a small linked-article pilot.
- Raw response hashes, retrieval logs, cache reuse, explicit network failure handling and separate raw/processed files.
- Session calendar, completed-date filter, OHLC validation, missing-date preservation and handling of zero/negative prices.
- Five-session targets, seven market features, chronological/purged train–validation–test split, logistic regression and majority baseline.
- Accuracy, balanced accuracy, Brier score, confusion matrices, calibration bins and a non-overlapping test subset.
- Saved model/preprocessing, separate inference, immutable session/model forecast records and pending-outcome tracking.
- Streamlit/Plotly dashboard with prices, model output, unavailable component status, evidence, evaluation and run history.
- Aggregation interface and release-time join checks, ready for later components but not claiming those models exist.
- Automated checks of leakage/target rules, data failure paths and dashboard execution; saved prediction replay.

## Milestone assessment

| Milestone | Status | Remaining work |
|---|---|---|
| M1: data feasibility | **Partial** | Source extraction works, but CL contract/roll definition, calendar differences, historical contextual availability and free text-model feasibility remain unresolved. |
| M2: quantitative baseline + initial dashboard | **Implemented and tested as an exploratory prototype** | User's Windows smoke run pending. Strict interpretation depends on M1 data issues. |
| M3: fundamentals/context models | **Not completed** | Source readers and current observations exist; release-time historical datasets, trained models and audited text features do not yet exist. |
| Full three-component combination | **Not completed** | Only market probability is available. The dashboard clearly labels the market-only development configuration. |

## Changes from the reference plan

1. Five sessions only; remove any lingering one-session extension language in plan sections 5.2/9.3.
2. No paid model/API dependency. Template explanations support M2; local text extraction remains pending, not completed.
3. Direct lightweight Yahoo JSON reader instead of a yfinance dependency. Same intended price source and same documented limitations; no adjustments/repairs applied.
4. A conservative end-of-labelled-date cutoff is implemented. This does not establish the provider's settlement convention.
5. Random forest comparison deferred; the required initial logistic baseline is implemented.
6. Local data/artifacts are excluded from Git and the distributable code package. Run evidence and retrieval instructions are included; exact local source snapshots are retained in the working environment.

## Next implementation work

First reconcile free CL series mapping and missing holiday labels. Then collect a sufficiently broad EIA archived-release sample and establish publication timestamps before fitting the fundamentals model. FRED history must be audited for release timing/vintages. News collection can continue now, but a few weeks of prospective text will not by itself supply adequate training history.

Ask for hardware specifications when selecting the local text model. No new paid service or subscription is assumed. Public deployment remains outside this increment.

The code and dashboard were tested in the execution environment; they still need to be run on the user's Windows computer. The midterm should describe implemented work and actual metrics from `reports/IMPLEMENTATION_RESULTS.md`, including negative findings and incomplete milestones.
