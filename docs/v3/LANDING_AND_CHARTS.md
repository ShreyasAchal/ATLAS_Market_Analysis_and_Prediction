# Landing page, dark appearance and interactive price views

This change builds on the V3 reader layout. It does not change training features, forecasts, the frozen primary model, fundamentals rules or news assessments.

## Reader experience

- **Home:** full-width ATLAS wordmark, centred introduction and **Start analysing** action above the market chart and compact quote rail. There is no sidebar or workspace navigation on the landing page. The action opens Overview; the workspace's Home icon returns here.
- **Appearance:** dark by default, with graphite/black gradients, outlined cards, muted gold and sage accents. The workspace sun/moon button switches between dark and ivory designs. Motion respects reduced-motion preferences; unsupported browsers retain a static wordmark.
- **Charts:** choose the available daily series, daily/weekly/hourly bars, candles or close line, current year/current month/all history/custom dates. Drag to pan, use the range navigator, or zoom. Rollover diamonds identify contract changes.
- **Introduction:** a larger dialog explains the purpose of ATLAS through three component cards with robot icons and first-person descriptions. Each **See workflow** button opens a branching technical diagram within the dialog; Back returns to the introduction. Only one modal is active at a time.
- **Workspace:** top navigation replaces the sidebar. Fundamentals combines its reference and monthly history into **Reference & history**; the wider petroleum table opens in a popup. Fundamentals and news view buttons sit beside their page headings. Chart interval, window and style use button-shaped selectors.
- **Related markets:** stored WTI, dollar-index, Brent, natural-gas and gold closes, with individual observation dates, units, instrument identifiers and finality. These are contextual display data, not model inputs or live ticks.

## Price-series distinctions

| Selection | Meaning |
|---|---|
| ATLAS volume roll | Existing audited contract selection joined to final raw daily OHLC. Unadjusted: switching contracts may create a jump, which is not a same-contract investment return. Selection is determined at the session close, not a claim that the selected contract was traded throughout that session. |
| FinzData continuous | Provider continuous, back-adjusted prices and provider roll methodology. Historical levels can differ from spot and individual contracts. Display only. |
| Hourly | One explicit CL contract; provider timestamps in America/New_York. No invented hourly bars, no rollover within this series. The initial pack covers November, not a full year of hourly data. Finality and exact intraday-session alignment are not certified; labelled unverified and excluded from the model. |
| Weekly | OHLC aggregation of the selected daily display series; the last week is labelled partial when applicable. A weekly candle can span a contract switch. |
| Historical spot fallback | Existing monthly EIA WTI spot context remains available if no private chart data has been installed. It is not presented as daily or hourly futures data. |

Daily price controls retain available gaps. Chart inspection and related-market refresh never write the training dataset, model artifacts or forecast record. Preliminary daily bars are excluded from charts by default; a separate reader control allows inspection with a visible status warning.

## Available private data

Authenticated FinzData checks on 30 November 2026 returned a 2026 daily continuous series, November CLF27 hourly bars and recent DXY/BZ/NG/GC observations. Recent daily futures observations include preliminary bars. The private data pack also contains the existing audited 2026 ATLAS contract-selection display series. Dates, retrieval times and provider metadata are retained in each file.

The pack is for the user's local research installation. Paid market data is not committed to the public repository. Installing it does not authorise public redistribution. Public hosting should keep this cache private unless the provider permits the proposed display use.

## Run locally

1. Download the latest `v3-development` code, or update the existing checkout.
2. Install the project using the working environment: `.\.venv\Scripts\python.exe -m pip install -e .`.
3. Extract the separate private chart pack into the directory containing `app.py`. It creates `data/v3/display/`; it does not replace training files or credentials.
4. Run the existing preview command. `ATLAS_RESEARCH_SNAPSHOT=1` continues to select the saved research assessments; private display charts are loaded separately when present.

```powershell
$env:ATLAS_RESEARCH_SNAPSHOT = "1"
.\.venv\Scripts\python.exe -m streamlit run app.py
```

To refresh display prices later, configure the existing private FinzData key and run an explicit bounded request:

```powershell
.\.venv\Scripts\python.exe -m atlas.v3.cli refresh-display --start 2026-01-01 --end 2026-11-30
```

The refresh uses `/v1/futures/bars` and `/v1/index/bars`. Daily CL history follows the supplied date interval; hourly history is bounded to the most recent 35 days and the latest returned contract (or `--contract CLF27`). Quotes use a ten-day request window. A failed request preserves the last cache; status is written to `data/v3/display/health.json`. Nothing is fetched on page load, and no Yahoo or browser-scraped quotes are silently substituted.

Provider documentation: https://finzdata.com/docs . Connector retrieval was exercised successfully; the private-key REST refresh requires validation in the user's configured installation. No key is included in the code or data pack.

## Validation

Tests cover the landing action, top navigation, theme toggle, all three workflow dialogs, reader/developer separation, indicator reference views, quote changes, daily/weekly/hourly rendering, OHLC validation, duplicate/truncated-response rejection, partial weekly candles and failed-refresh cache retention. The existing model and pipeline tests remain part of the regression suite. Full run: 126 passed, one pre-existing skip. Package construction and the deployment startup command also pass; see `TOP_NAVIGATION_REFINEMENT.md`.

Browser-level visual review is still required before merging/deploying. AppTest verifies rendered application elements and callbacks, not pixel-level appearance, mouse-wheel behaviour or scroll animation. No merge or deployment is included in this change.
