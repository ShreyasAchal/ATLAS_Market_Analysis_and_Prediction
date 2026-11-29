# ATLAS V3 — Market Data Implementation Checklist

Approved handoff • 30 November 2026 IST

Scope: implement the market-data component in the existing ATLAS repository. Use the companion Market Data Reference for formulas and policies. This checklist records work to do, not completed implementation. The latest decisions below supersede conflicting recommendations in the earlier research specification.

## 1. Preserve the agreed scope

- [ ] Retain daily individual CL contracts, a three-session target and bullish/bearish/neutral classes. Keep uncertainty separate from neutral.
- [ ] Compare regularised logistic regression and scikit-learn HistGradientBoostingClassifier. Compare five- and ten-year base-training windows; refit monthly.
- [ ] Use FinzData `close` consistently and label it “daily close.” Do not rename it settlement or last trade. Record the unresolved economic definition as a limitation; it is no longer a prerequisite to begin development.
- [ ] Treat continuing daily access as an operational assumption for this implementation, not a verified account entitlement.
- [ ] Keep EIA and news as independent supporting/opposing context. They must not modify market probabilities or supply model features in V3.
- [ ] Do not add hourly forecasts, a combined probability, a separate price regression model or a fabricated future chart path.

## 2. Integrate and audit data

- [ ] Inspect existing modules first; make focused changes in a GitHub branch. Preserve working authentication, UI and source integrations.
- [ ] Load credentials from environment/secrets. Keep secrets and purchased raw data out of public GitHub.
- [ ] Fetch individual-contract daily data explicitly; do not rely on a default continuous series or intraday interval.
- [ ] Audit the required archive from 2008 onward for the proposed experiment: contract coverage, sessions, overlaps, status, gaps and warm-up. Small samples do not establish completeness.
- [ ] Store raw responses and immutable training snapshots, with fetch time, provider snapshot, content hash and source. Retain optional open interest without treating null as zero.
- [ ] Validate unique contract/date keys, finite OHLCV, nonnegative volume, valid dates and OHLC bounds. Investigate bounds exceptions against provider definitions before exclusion.
- [ ] Preserve source-supported negative prices, including April 2020. Do not use log-price returns or percentage labels near zero.
- [ ] Never fill missing OHLCV with interpolated/forward-filled prices or generic Yahoo continuous quotes. Zero prices are not automatically missing; zero-volume origins are ineligible.
- [ ] Re-fetch the last ten scheduled daily observations and version revisions. Preserve original forecasts and first-final versus corrected outcomes.

## 3. Store calendars and expiry records

- [ ] Build a CL-specific session register from official CME Globex schedules. Include overnight trading, DST, closures, early closes, maintenance and holiday exceptions.
- [ ] Keep exchange trading intervals distinct from provider daily-bar labels and reportable daily observations. Preserve provider labels; investigate disagreements instead of shifting dates automatically.
- [ ] Define the three-session target on the reconciled daily-observation calendar. Do not count a holiday segment without a separate daily observation as an extra model bar.
- [ ] Store calendar version, official source and verification date. Review monthly and before upcoming holidays; record exchange amendments.
- [ ] If intraday data is ever used, filter by trading timestamps, not retrieval/publication times. V3 daily data cannot be filtered hour by hour after aggregation.
- [ ] Store expiry records for historical training contracts and the next 12 delivery months. Use verified last-trading dates, not delivery dates or estimated rolls.
- [ ] Reconcile dates with CME records and cross-check the official expiry rule. A reviewed manual import is acceptable. Keep the expiry business-day calendar distinct from session intervals.
- [ ] Block a new forecast when the selected contract's expiry is unresolved. Rule-generated dates remain provisional until verified.

## 4. Finality and stale-data behaviour

- [ ] Check at 08:00 America/New_York and retry at 12:00 and 16:00 when data remains pending. Use a scheduler or explicit refresh process; do not assume the dashboard runs continuously.
- [ ] Require final status and valid required inputs for a new official forecast. Unknown status is not final unless an archive policy is documented.
- [ ] Do not promote a preliminary bar because time passed or its values stopped changing. Log observed arrival/finalisation times.
- [ ] When data is pending, retain the last valid forecast with its original cutoff, contract and target date. Show “Waiting for updated data.”
- [ ] Once the target date has passed, show “Historical forecast.” If the outcome is still unavailable, also show “Outcome pending.”
- [ ] Keep forecast maturity, data freshness and confidence as separate statuses. Record provisional data for diagnostics, without using it for the official forecast.
- [ ] Admit a backup into model inputs only after same-contract, daily-definition, calendar, finality and required-field compatibility checks. If no compatible backup exists, use the stale-data behaviour above.
- [ ] A separately labelled recent quote may be displayed without being fed to the model. Do not silently mix providers.

## 5. Roll, targets and features

- [ ] Implement the forward-only volume state machine in the reference. Use completed final volume; one strict crossover triggers the next-session roll; ties retain the contract.
- [ ] Apply the five-session expiry safeguard before the volume decision. Save every selection, reason and effective date.
- [ ] Use the selected contract's own history for all features and its own reference close. Keep that contract fixed for each forecast's three-session outcome.
- [ ] Require at least 60 consecutive valid scheduled observations before feature eligibility. A missing expected observation invalidates affected lookbacks/labels and resets recursive warm-up.
- [ ] Implement the 12 exact core features, units and zero-denominator rules in the reference. Fit scaling on base training only.
- [ ] Freeze one common volatility-scaled target definition for all model comparisons. Future ATR must never enter a label boundary.
- [ ] Evaluate spread/time-to-expiry only after coverage checks; treat optional indicators as limited ablations, not an unrestricted search.
- [ ] For longer charts, chain same-contract dollar changes using prior-session contract selection. Label the resulting series synthetic; do not treat it as executable price or an investment return.

## 6. Evaluation and model selection

- [ ] Save the chronological protocol before training. Audit V1/V2 date exposure before calling any final period untouched.
- [ ] Use annual development folds 2019–2023, policy validation 2024, and the proposed Jan 2025–30 Oct 2026 final period, subject to coverage and contamination checks.
- [ ] Use monthly sequential refits; only matured, available outcomes may enter fitting. Purge targets crossing block boundaries using dates, not row counts.
- [ ] Reserve the most recent 126 eligible matured origins for calibration; base-fit on the preceding five or ten years. Use the minimum class support rule.
- [ ] Derive candidate movement thresholds from development history; select using class balance/stability before model ranking. Never optimise labels to inflate accuracy.
- [ ] Run the small fixed model grids. Disable boosting's random internal early-stopping split. No SMOTE, extra class weights or recency weights initially.
- [ ] Compare majority, class-frequency, neutral and momentum baselines on identical targets/rows. Keep V2 five-session binary metrics separate.
- [ ] Report macro-F1, balanced accuracy, classwise precision/recall, confusion matrix, log loss, Brier score, reliability and availability/abstention coverage.
- [ ] Use dependent-data uncertainty checks and all three non-overlapping origin offsets. Log stress-period and roll/non-roll results without test-driven retuning.
- [ ] Let development results determine model, window, retained features, calibration and confidence cutoff. Freeze the configuration before final evaluation.
- [ ] If no convincing baseline advantage exists, label the model experimental. Do not claim a confidence level unsupported by evaluation.
- [ ] Start immutable prospective forecast tracking after freeze. Explain revised-history limitations of retrospective tests.

## 7. Dashboard and persistence

- [ ] Main card: direction or no confident forecast; three class probabilities with calibration status; contract, daily close, reference date, issuance time and exact target date.
- [ ] Chart: selected-contract candles, volume and SMA20; optional neutral boundary labelled as a class boundary, not a forecast interval.
- [ ] Historical view: roll-neutral dollar movement, monthly movement/volatility table and roll/gap explanations. Market seasonality is optional descriptive context.
- [ ] Forecast history: pending/matured outcomes and original versus corrected records. User evaluation: simple comparison with baselines.
- [ ] Use pop-ups for understandable explanations. Developer mode contains feature inputs, source IDs, roll decisions, finality, revisions, folds and full metrics.
- [ ] Preserve the separate news monthly price/event view and fundamentals five-year indicator-seasonality view; label each benchmark and unit.
- [ ] Store forecasts/models/calibration/thresholds and data/calendar/expiry/feature versions. Use Supabase metadata and private storage with local caches as planned.
- [ ] For each forecast save the neutral price boundaries, probabilities, abstention reason, reference contract/price, target date and exact model/data versions.

## 8. Acceptance and report evidence

- [ ] Test holiday/early-close/DST mapping, expiry buffers, ties/crossovers, no backward roll and unknown-expiry abstention.
- [ ] Test final/preliminary/unknown status, missed refreshes, stale display and expired forecast display.
- [ ] Test negative prices, missing sessions, revision history, fixed-contract outcomes and no future-data leakage.
- [ ] Verify formulas and identical model eligibility on a larger archive; the existing 14 research checks are only a small-sample starting point.
- [ ] Verify calibration separation, label maturity, baseline comparability, probability sums and reproducibility from a saved snapshot.
- [ ] Check Windows/VS Code setup, secrets, user/developer separation and refresh persistence.
- [ ] Record actual coverage, exclusions, chosen parameters, performance, limitations and unresolved provider semantics for the project report.
- [ ] Claim completion only after these gates are checked with evidence. Do not mark this checklist complete merely because the specification exists.
