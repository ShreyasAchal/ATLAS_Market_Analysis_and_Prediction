# Roadblocks and observations

Implementation session: 29 October 2026, Asia/Kolkata (raw execution timestamps use UTC, 28 October). This is a development log, not a claim that all project milestones are complete.

| ID | Observation | Effect | Action / status |
|---|---|---|---|
| R01 | CL=F downloads contain price bars but no historical per-row contract IDs or documented roll rule. | Roll jumps may affect both features and labels. Strict futures evaluation cannot be completed. | **Open, core blocker.** All results explicitly exploratory. Keep the existing source for engineering; research a free documented series or mapped contracts before strict evaluation. No spot substitution. |
| R02 | 66 scheduled CL calendar dates lack a Yahoo close in the downloaded ten-year window; many are holidays. | Dropping rows would silently change the five-session horizon. Keeping gaps reduces usable examples substantially. | **Open data-definition issue, safely contained.** Reindex to the calendar, keep missing rows and exclude incomplete feature/target windows. Reconcile provider holiday/settlement conventions and calendar dates before final research claims. |
| R03 | No paid OpenAI API account or budget. | Planned GPT-4.1 mini automation cannot be used as specified. | **Open for full text component.** No paid calls. Template explanations implemented. Official text collection works. Local text-model selection and factual extraction audit remain pending hardware information. Free chat is not treated as a runtime API. |
| R04 | Current EIA/FRED history is not proven to reproduce historical release vintages. | Joining by observation date could leak future/revised information. | **Open for fundamentals/context backtesting.** Current values displayed only. Availability-aware join implemented/tested; full archive and vintage reconstruction still needed. One archived EIA release successfully parsed, not a full archive. |
| R05 | EIA table CSV contains Windows-1252 punctuation and multiple table layouts. Domestic production is in the second label column. | A UTF-8-only reader failed; a single-layout parser initially omitted production. | **Resolved for observed samples.** UTF-8→Windows-1252 decoding fallback, explicit inventory/production field offsets and units. Regression test covers both. |
| R06 | Yahoo returned a current-date price bar while the US day was still in progress. | Using it could mix incomplete prices into training and live forecasts. | **Contained.** End-of-labelled-day cutoff plus 30-minute grace; current-date row excluded. Calendar and provider timing remain prototype conventions, not verified settlement timing. |
| R07 | The 20 April 2020 close is nonpositive. | Log-price returns would be undefined or misleading. | **Handled.** Retain genuine nonpositive closes; use dollar changes and price gaps. Test covers zero and negative prices. |
| R08 | EIA RSS uses an EST label during a daylight-saving month; the sampled feed also lagged the current date. | News timing could be wrong or stale; feeds are not complete historical archives. | **Open for text training.** Keep original timestamps, flag timezone review, display publication dates, collect prospectively. No news features yet. |
| R09 | Generic HTML extraction initially included EIA navigation. | Navigation could contaminate later text features. | **Resolved for sampled page layout.** Prefer `.tie-article`; keep raw HTML and extracted text for future manual review. Four article fetches do not establish a validated extraction pipeline. |
| R10 | The market model has 57.5% test accuracy vs 56.5% for the majority baseline, but a worse Brier score (0.2469 vs 0.2458). Balanced accuracy is only 51.2%. | No convincing evidence of forecasting advantage; the model mostly predicts higher. | **Recorded result.** Do not tune against this development test to improve the headline. Add fundamentals/context only after their data timing is verified; reserve a fresh final evaluation. |
| R11 | A few development versions generated forecasts for the same reference date while infrastructure was being corrected. | These are correlated versions, not independent prospective observations. | **Documented.** Records identify model/version. Count unique reference sessions separately; one reference session is not evidence of predictive performance. |
| R12 | Implementation and tests ran on Linux/Python 3.12; user's target is Windows. | Windows-specific installation has not been executed on the user's machine. | **Pending local smoke run.** Paths use pathlib, timezone data is explicit, and instructions avoid shell activation. Supply exact PowerShell commands and pinned tested package versions. |

## What would require a scope decision?

The baseline can continue using the free provider series for exploratory development. However, completion of the planned rigorous CL evaluation requires resolving R01 and R02. If no suitable free source or mapping is found, explicitly revising the research claim to a provider-series experiment would require discussion; the software does not silently make that change.

Text automation also remains a core outstanding item. A local model is a possible zero-budget route, but its feasibility and quality have not been established. The current deterministic explanation is not described as a replacement that completes the planned language-model component.

## Ongoing evidence

Source checks: `reports/runs/*/source_checks.json`. Validation: matching `market_quality.json`. Training: `reports/latest_training.json` and `artifacts/<model_id>/training.json`. Forecasts: `artifacts/forecasts/*.json`. Errors: `reports/errors/*.json`. Test results: `reports/test_results.xml`. Replay: `reports/reproducibility_check.json`.

Future runs should append observations here when they reveal new issues. Automated errors retain timestamps and commands, even when the previous successful result is preserved.
