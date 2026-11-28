# ATLAS V2.1 — implementation and submission notes

Prepared 23 November 2026, India. Execution logs use UTC.

## What changed

V2.1 is a hybrid five-session directional forecasting prototype. The market component uses the historical statistical model. Fundamentals and macro/context now request a **directional judgment**, with quoted evidence, counterarguments and invalidation conditions, rather than stopping at event extraction. They do not require a historically trained contextual model before producing an AI assessment.

A failed AI call can invoke an explicitly labelled rule-based fallback using observed EIA inventory/production changes or broad-dollar/two-year-yield changes. These mechanical relationships are simplified assumptions, not trained or validated contextual forecasts. When sufficient current observations are absent, the component remains unavailable. A no-clear-direction judgment is different from failure or absent evidence.

## Data and prediction workflow

1. Collect completed Yahoo CL=F daily prices and available FinzData contract bars separately. Validate dates, OHLCV and missing rows.
2. Discover the latest three EIA release pages and fetch their archived summaries/tables. Compute numeric changes in Python.
3. Gather macro observations, recent official releases and relevant dated publisher news. Publisher RSS summaries are explicitly identified when full article extraction is unavailable.
4. Freeze the evidence cutoff and completed reference close. Ask the two AI roles for the same five-session target. Model, prompt/schema and exact supplied input are retained.
5. Validate source IDs, quotes and numeric factual claims. Normalize commas, trailing decimals and Unicode minus signs without changing sign or magnitude. Rejected responses are retained privately for diagnosis.
6. Convert usable component directions to +1/upward, 0/no clear direction and −1/downward. Equal weighting gives the combined bias. Reduced coverage is labelled. **The score is not a probability.**
7. Preserve the saved run, source snapshot and version. Score outcomes only after all required closes exist. Count primary forward records and report abstention coverage separately from directional accuracy.

The market model's uncalibrated P(higher) remains visible in its detail dialog. It is not averaged with fabricated AI percentages. A shared LLM and related sources create correlated judgments, not three independent confirmations.

## Missing prices and provider boundaries

The original long-window model remains primary. A separately trained short-feature logistic model uses one- and five-session dollar changes plus the current daily range when long rolling windows are unavailable. It is evaluated on its own eligible dates, not declared superior through an unmatched comparison.

Missing outcome prices are never imputed, and the five-session endpoint is never shifted. A delayed reference up to two scheduled sessions old can produce an explicitly dated outlook; older reference prices block a new run. Generation after the first target session opens is flagged and excluded from the primary full-forward selection rule.

FinzData is used for a separate recent contract chart and, when current metadata identifies a matching date/contract, a comparison with Yahoo's latest price. This is a comparison only: historical contract mapping and close-definition compatibility are not verified. The code does not splice these feeds or fill arbitrary Yahoo gaps with another contract.

## UI and roles

| User mode | Developer mode |
|---|---|
| Price chart and readable dates | All user views |
| Three component directions and method labels | One-click data update and AI outlook generation |
| Combined outlook and fixed weights | Source collection checks and private failure diagnostics |
| Popup reasoning, caveats and source titles/links | Market evaluation, saved history and configuration |
| No raw IDs, private diagnostic records or backend settings | Question-mark popup explanations for every research view |

Dialogs replace the old expanders. The login is also a popup, with salted password verification, session expiry and logout. Protected actions check developer access server-side. This remains a local demo, not a public authentication service.

## Observations and unresolved limits

- The EIA index and all three archived summary/table pairs were accessible in this implementation run.
- GDELT returned HTTP 503 and CNBC RSS returned HTTP 403. Access was not bypassed. The publisher RSS fallback supplied relevant OilPrice summaries, explicitly labelled as summaries rather than full articles. Current news coverage is limited and concentrated in one publisher; this must be stated when presenting the sample.
- The numeric-validation failure seen in V2 now has a diagnostic record. Equivalent formatting is accepted; unsupported numbers still fail validation. Schema/quote checks do not prove semantic correctness.
- Free-model requests are bounded and cached. No rotating paid fallback, automatic paid upgrade or unrestricted retry is implemented.
- The developer's new Groq/OpenRouter/FinzData credentials were not available in this workspace. No live AI or new-key FinzData success is claimed. AI success/failure paths were tested with controlled responses; the delivered local workflow uses the user's private configured keys.
- The included demonstration uses actual downloaded observations and **rule fallbacks**, not invented AI outputs. It is historical and visibly marked.
- The previous Windows `python -c` quoting failure was eliminated by removing embedded Python command strings. Full V2.1 Windows execution still needs the user's local smoke run.
- A headless Chromium visual screenshot attempt was blocked by the execution environment. App execution, navigation, dialogs and role access were tested through Streamlit's application testing interface; no screenshot-based visual verification is claimed.

## Verification and evaluation

The automated suite checks horizon preservation, negative prices, training-only preprocessing, split purging, source/quote validation, numeric normalization, daily AI budgets, caching, retained failures, future-evidence exclusion, immutable forecasts and the viewer/developer UI. Exact counts and test results are in the validation folder.

The retained market model has not demonstrated a convincing advantage over its majority baseline. Historical market evaluation is separate from AI factual assessment and prospective combined-outlook evaluation. V2.1 does not claim a historical three-factor backtest or proven combined accuracy. Newly generated five-session outcomes have not matured during this implementation session.

## Recorded market results

The primary development test contains 210 observations. The figures below evaluate the market model only; they do not evaluate the AI judgments or combined vote.

| Model | Accuracy | Balanced accuracy | Brier score |
|---|---:|---:|---:|
| market_logistic | 52.38% | 50.68% | 0.2519 |
| train_majority | 51.90% | 50.00% | 0.2506 |

The 32-test suite passed. A replay of 415 stored validation/test probabilities matched exactly (maximum absolute difference 0.0). The complete three-component sample executed with a statistical market forecast and two clearly labelled rule fallbacks. No live AI performance is claimed.

## Suggested course-report description

“ATLAS is a hybrid prototype for five-session crude oil direction assessment. It integrates historical price modelling, source-grounded language-model interpretation of commodity fundamentals and macroeconomic news, and a transparent fixed-weight directional aggregation. The project demonstrates data acquisition, cleaning, feature engineering, chronological model evaluation, evidence validation and an interactive dashboard. Contextual AI judgments and mechanical fallbacks are explicitly distinguished. Predictive improvement of the combined system remains an empirical question for prospective evaluation.”

Show a completed run, the source-linked explanations, a rejected-response diagnostic, the market baseline comparison and the limitations. A polished interface and successful API call are implementation results, not evidence of forecasting skill.

## Next research phase

Audit real AI outputs for source support and usefulness; broaden reliable news access; verify contract/settlement mapping; collect forward outcomes; then consider calibrated contextual models, weight learning, magnitude forecasting or paid data. Do not tune the fixed weights using already-observed outcomes from the demonstration.
