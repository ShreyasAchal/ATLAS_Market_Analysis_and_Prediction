# ATLAS V2.2 — local run record

Generated 2026-11-22T22:50:49.747516+00:00

This describes the saved local run, not validated forecasting accuracy.

Reference: 2026-11-20; target: 2026-11-27; information cutoff: 2026-11-22T22:49:26.470795+00:00.

| Component | Actual method | Direction | Estimated P(higher) |
|---|---|---|---:|
| fundamentals | Rule-based fallback | downward | 45.0% |
| macro news | Rule-based fallback | no clear direction | 50.0% |
| market | Statistical market model | upward | 55.6% |
| combined | Quality-weighted fallback | no clear direction | 50.0% |

AI/rule percentages are subjective or heuristic; the statistical market probability is uncalibrated. None represents established surety.

## Retained limitations

- fundamentals: AI disabled explicitly for this run
- macro_news: AI disabled explicitly for this run
- combined: AI synthesis disabled or fewer than two usable components

## Market-only development results

| Split | Model | N | Accuracy | Balanced accuracy | Brier error |
|---|---|---:|---:|---:|---:|
| validation | market_logistic | 205 | 0.4293 | 0.4713 | 0.2580 |
| validation | train_majority | 205 | 0.4537 | 0.5000 | 0.2570 |
| test | market_logistic | 210 | 0.5238 | 0.5068 | 0.2519 |
| test | train_majority | 210 | 0.5190 | 0.5000 | 0.2506 |
| test_nonoverlapping | market_logistic | 45 | 0.5556 | 0.5455 | 0.2512 |
| test_nonoverlapping | train_majority | 45 | 0.5111 | 0.5000 | 0.2514 |

These development metrics are not a backtest of fundamentals, macro/news or synthesis. They do not establish a convincing baseline advantage.

Saved V2.2 outcome records: 3. Records include pending and repeated versions; this count is not the number of independent test observations.

Use the developer Evaluation page for primary forward outcomes and baseline comparison. Review source passages and actual methods before making submission claims.
