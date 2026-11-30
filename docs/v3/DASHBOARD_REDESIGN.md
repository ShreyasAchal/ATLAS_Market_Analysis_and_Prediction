# ATLAS V3 dashboard redesign

The interface is prepared on `v3-development`, before merging into `main`. It retains the existing Streamlit application, model, data pipelines and authentication. No retraining, main-branch merge or production deployment is part of this change.

## Design

- Deep pine navigation, warm ivory pages, restrained amber highlights and muted red/green directional labels.
- Bundled Noto Sans body typography with Georgia display headings. Fonts load locally; their licence is included with the package.
- A clear overview followed by dedicated Fundamentals, News & Context and Market Data views.
- Native buttons, radio navigation and modal dialogs for explanations, evidence, sources and AI commentary.
- Subtle hover and entrance transitions, visible keyboard focus and reduced-motion support. Narrow-screen spacing and wrapping are included.
- Consistent chart colours, hover details, historical-range shading and explicit provisional-month styling.

## Reader and developer views

| View | Reader sees | Developer additionally sees |
|---|---|---|
| Overview | Price context, dated outlook, fundamentals and news summaries, component navigation | Same briefing |
| Fundamentals | Weekly assessment, key observations, readable indicator definitions and ranges, seasonal chart, monthly record, source and commentary dialogs | Full calculation reference, raw evidence and withheld AI claims |
| News & Context | Article cards with directional tags, readable source links, interpretation dialog, monthly watchlist and annual context | Collection and interpretation diagnostics |
| Market Data | Final contract candles when locally available, experimental outlook, forecast and model explanations | Evaluation metrics, original experiment grid, data exclusions and forecast provenance |
| Research Operations | Not accessible in reader mode | Configuration-presence checks, source health and interpretation diagnostics with help |

Reader mode does not display raw JSON, source identifiers or the model-evaluation grid. Indicator and monthly-history tables remain available because they explain the evidence. Developer access still expires after 30 minutes; expiry removes the protected navigation option.

## Data and interpretation safeguards

- A local market chart shows final daily bars for one contract, without stitching contract prices or inventing missing bars.
- The public snapshot uses the supplied EIA WTI spot history. It is explicitly labelled historical spot context, not live CL futures prices.
- November's historical price context remains provisional, with the stored cutoff shown. Annual/monthly narratives retain their review status.
- An unavailable forecast shows a waiting state. Expired forecasts are labelled historical in the overview, market view and forecast dialog.
- AI commentary stays separate from the Python fundamentals assessment; withheld claims remain developer-only.
- The market model remains experimental. No new accuracy or confidence claim is introduced by the design.

## Validation and review

Automated tests cover reader/developer separation, developer-session expiry, navigation, indicator dialogs, partial AI commentary, expired forecasts, missing source links and all existing research views. The full suite passes with one pre-existing skip.

Pixel-level desktop/mobile review remains outstanding: the browser in this execution environment could not connect to the local Streamlit preview. Automated Streamlit tests validate rendering and interactions at the application level, not visual appearance in a browser.

Before merging, open the updated branch locally using the normal `python -m streamlit run app.py` command and review:

1. Overview and each component at desktop and phone widths.
2. Explanation/source dialogs, close controls and keyboard navigation.
3. Readability of the seasonal chart, price-range shading and indicator tables.
4. Developer sign-in, protected diagnostics and sign-out.

After visual review and any final adjustments, merge the V3 branch and proceed with the separately planned research-prototype deployment.
