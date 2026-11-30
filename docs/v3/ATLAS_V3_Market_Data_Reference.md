# ATLAS V3 — Market Data Reference

Implementation and model context • 30 November 2026 IST

## 1. Purpose and authority

This is the compact reference for the V3 market-data component and its implementation assistant. It records the approved scope, deterministic calculations, experiment procedure and output rules. The application should encode these rules in versioned configuration and Python; reading a document is not a substitute for those checks. No LLM is needed to calculate market features or probabilities. If an LLM explains results, supply verified forecast/feature records and this context; it must not invent prices, change probabilities or select a model.

The latest decisions supersede the earlier research document where they differ: use FinzData's supplied close without requiring settlement confirmation; daily refresh entitlement is an assumption; check finality at 08:00/12:00/16:00 New York; use verified stored calendars and expiry registers. The report must retain the limitation that the exact economic definition of provider close is unconfirmed.

## 2. Fixed operating rules

| Item | Rule |
|---|---|
| Instrument | NYMEX WTI crude oil futures, root CL; individual delivery contracts |
| Price basis | FinzData daily close, consistently used and labelled; do not call it settlement or last trade |
| Horizon | Three eligible exchange daily-observation sessions after the reference close; not three calendar days |
| Classes | Bullish, bearish and neutral; uncertainty/abstention is separate |
| Models | Regularised logistic regression and HistGradientBoostingClassifier |
| Windows | Compare five and ten years of base fitting, with a separate recent calibration tail |
| Updating | Monthly refit; daily inference when required final data is available |
| Other components | Fundamentals and news support, oppose or contextualise the outlook; neither changes its probabilities |
| Exclusions | No hourly model, LLM-generated numeric forecast, combined probability or mandatory open-interest feature |

The forecast clock starts at the reference close, even if data arrives during the next session. Save reference time, issue time and target date separately. This evaluates close-to-close classification; it is not evidence of returns achievable by trading at the earlier reference close.

## 3. Stored calendar, expiry and finality

Use official CME CL Globex schedules for trading intervals, closures, early closes, maintenance and DST. Store time zones explicitly, timestamps in UTC, and show IST when useful. Review schedules monthly and ahead of holidays. Keep trading intervals, reportable daily observations and expiry business days distinct. Preserve provider trade-date labels and reconcile them against the official schedule; do not silently shift them. A holiday can have trading without a separate new daily settlement/bar. Never generate an extra target step simply because that holiday has some open hours.

Maintain a reviewed expiry register for all historical training contracts and the next 12 delivery months. The authoritative value is the last trading date from CME records. Cross-check with Chapter 200, rule 200102.F: trading terminates on the third business day before the 25th of the month preceding delivery; when the 25th is not a business day, use the business day preceding it as the anchor. Respect exchange exceptions and the rule's treatment of originally listed dates. Calculated dates remain provisional until reconciled. Manual import from reviewed official records is acceptable; an estimated roll date is never an expiry.

Check the latest expected completed daily observation at 08:00 America/New_York; retry at 12:00 and 16:00 if pending. These are ATLAS operating times, not a provider SLA. Use final required bars only. Preliminary or unknown status is not final merely because time passes or values are stable. Log observed finalisation times. A scheduler or explicit refresh process must actually run these checks.

If fresh data is unavailable, retain the last valid forecast and its original dates, showing “Waiting for updated data.” Once its target passes, show “Historical forecast”; if realised data is absent, show “Outcome pending.” Do not shift its horizon. A backup can feed the model only after same-contract, price-definition, session, finality and required-field compatibility is established. Otherwise a recent external quote is display-only and separately labelled.

## 4. Roll and data-quality rules

At final reference session t, compare active and next-contract volume. Let R be the remaining verified exchange trading sessions after t through last trading day. If R ≤ 5, move to the nearest later eligible contract with R > 5. Otherwise move forward when next-contract volume is strictly greater than active volume. One crossover suffices; ties retain the contract. The decision is effective next session, never backwards. Missing required comparison data prevents new inference; it does not establish a crossover. Initialise the historical run from the nearest two eligible contracts using available final volume and record that choice.

The forecast contract is the one selected for the next session. Use its own reference close and own historical OHLCV; retain that contract for the entire three-session label even if later forecasts roll. Require 60 consecutive valid scheduled observations for warm-up. Do not join outgoing and incoming raw prices or volumes for model features. This avoids treating a roll gap as a price move.

Validate contract/date uniqueness, finite values, OHLC bounds, nonnegative volume, session dates and expiry. Investigate suspicious bounds before rejection because the close's precise definition is unresolved. Preserve verified negative prices; zero is not automatically missing. No forward-fill/interpolation of missing OHLCV. Missing expected bars invalidate affected lookbacks/targets, not the whole dataset; report exclusions. Open interest is optional, never zero-filled. Zero-volume origins are ineligible.

Version raw observations and corrections; re-fetch the recent ten scheduled observations. Never overwrite an issued forecast. Store first-final and corrected outcomes separately. Historical as_of date filtering has not demonstrated historical record vintages: describe initial evaluation as revised-history research unless better evidence exists.

## 5. Target and core features

All calculations below use the selected forecast contract. C, H, L and V denote close, high, low and volume; subscripts are valid exchange sessions. ΔC_t = C_t − C_(t−1). TR_t = max(H_t−L_t, |H_t−C_(t−1)|, |L_t−C_(t−1)|). A_t is the simple mean of the last 20 valid TR values (SMA ATR20, explicitly not Wilder ATR). S_t is SMA20 of close. Sample standard deviation uses ddof=1.

**Target:** z_t = (C_(t+3) − C_t) / A_t. Bullish if z_t > k; bearish if z_t < −k; neutral otherwise. Boundaries are neutral. A_t and k are known when forecasting; future ATR is never used. The neutral zone C_t ± kA_t is a classification boundary, not a prediction interval or expected price path.

| Feature | Formula | Purpose |
|---|---|---|
| Movement 1, 5, 20 (three features) | (C_t − C_(t−n)) / A_t | Recent movement at different scales |
| MA distance | (C_t − S_t) / A_t | Position relative to trend |
| MA slope | (S_t − S_(t−5)) / (5A_t) | Trend direction per session |
| RSI14 | (RSI14 − 50) / 50 | Momentum balance |
| Acceleration | (C_t − 2C_(t−5) + C_(t−10)) / A_t | Change in five-session momentum |
| ATR20 | A_t, in $/barrel | Absolute recent volatility |
| Volatility ratio | sd(ΔC, last 5) / sd(ΔC, last 20) | Short-term volatility expansion |
| Prior-range position | (C_t − min prior 20 lows) / (max prior 20 highs − min prior 20 lows) | Breakouts; values may exceed [0,1] |
| Relative volume | V_t / mean(V_(t−20)…V_(t−1)) | Activity versus its own contract history |
| Volume change | ln(1+V_t) − ln(1+V_(t−5)) | Recent activity change without log zero |

RSI uses Wilder smoothing: initialise average gains/losses with the first 14 price differences; update each as (13 × previous average + current gain/loss)/14. RSI = 100 × average gain / (average gain + average loss); both zero gives 50, loss-only zero gives 100. The 60-observation warm-up is a minimum, and calculations retain available earlier valid history. Missing sessions restart recursive state/warm-up.

Zero ATR, zero range or zero long-volatility denominator means the relevant feature is undefined: mark ineligible, do not insert a huge ratio. Core missing values are not silently imputed just because a tree implementation can handle NaNs. For both models use the same eligible observations and feature availability rules.

## 6. Models and limited feature experiments

**Structural candidate pair:** spread = (C(selected,t) − C(next,t))/A_t and remaining exchange sessions to expiry. Positive spread means the selected nearer contract is more expensive. Include only when both legs and expiry data pass a coverage audit; otherwise use the 12-feature core. Missing expiry still blocks safe contract selection even if time-to-expiry is removed as a predictor.

**Optional alternatives from the approved plan:** evaluate individually, never as an unrestricted combination search. Bollinger position z = (C−SMA20)/sd(C,20), replacing MA distance. HMA20 = WMA4(2WMA10(C)−WMA20(C)); use (HMA20_t−HMA20_(t−5))/(5A_t), replacing MA slope; WMA gives weights 1…n, newest largest. Month-of-year uses sin/cos(2π(month−1)/12), two features, descriptive seasonality does not establish usefulness.

Supertrend is a lower-priority alternative, not a required feature: use Wilder ATR10 and multiplier 3, basic bands midpoint(H,L) ± 3ATR10. Carry the upper band unless the new upper is lower or previous close exceeded the old upper; carry the lower unless the new lower is higher or previous close fell below the old lower. Flip to up only on close above prior upper, down only below prior lower, otherwise retain direction; initialise down at first valid bands and warm up. Test its direction as a replacement for trend slope. Fix these conventions before any trial. Defer an optional feature if the small validation gain does not justify added code.

**Models:** StandardScaler fitted on base-training data then L2 multinomial LogisticRegression (lbfgs); compare C in {0.01, 0.1, 1, 10}. HistGradientBoostingClassifier uses multiclass log loss, learning_rate=0.05, max_leaf_nodes in {7,15}, max_iter in {100,200}, l2_regularization in {1,10}, min_samples_leaf=30, early_stopping=False and a recorded random seed. This is an eight-configuration boosting search, not eight separate model families. No random internal validation split, SMOTE, class weighting or time weighting initially. Pin compatible Python/package versions after environment verification.

Compare each family with five- and ten-year base-fitting windows. First compare the core; then run structural/optional ablations under the same folds and frozen label definition. Retain added complexity only if it improves the development comparison consistently, including probability quality and stress-period behaviour. Log all trials; do not keep searching after final-test results are visible.

## 7. Chronological evaluation

Data acquisition for the experiment should cover CL contracts from January 2008 onward, including warm-up and next-contract overlap. Full coverage is a required audit, not established by the small samples. This longer archive supports an honest ten-year training window before early validation; “ten years of training” is not “ten years total including validation.”

| Period | Purpose and allowed decisions |
|---|---|
| 2008–2018 | Initial history; 2013–2018 eligible origins supply target-scale candidates. No claim of out-of-sample model performance here. |
| 2019, 2020, 2021, 2022, 2023 | Five annual walk-forward development folds; monthly refits. Compare families, windows, core/optional features and small hyperparameter grids. |
| 2024 | Policy validation: final model/window shortlist, calibration choice and abstention policy. Record decisions and freeze the complete configuration. |
| Jan 2025–30 Oct 2026 | Proposed final sequential holdout. Evaluate once after freeze, with predeclared monthly refits using only then-available matured outcomes. Origins must end their three-session target within the interval. |
| After model freeze in real use | Genuine prospective monitoring. November history before actual issuance is still retrospective; do not call it forward testing. |

At each monthly refit, reserve the most recent 126 eligible, matured origin dates as a calibration tail. Base fitting uses the preceding five or ten calendar years, ending before that tail. Therefore total history extends beyond the nominal base-fit window. All transformations fit only on base data. Require at least 30 calibration examples per class; otherwise leave probabilities uncalibrated and display that status.

Purge any base label whose outcome reaches the calibration block; purge calibration labels reaching the evaluation origin. At a fold boundary, require each earlier label's target session strictly before the next block begins. Use actual target-session/availability timestamps, not a random split or a three-row gap after missing rows have been removed. During a test-year monthly refit, prior test outcomes may enter training only after maturity under this frozen prequential protocol; no human retuning is allowed.

Known historical prices/news do not constitute a model evaluation, but previous ATLAS performance exposure may have contaminated a proposed holdout. Check the V1/V2 evaluation date ranges before claiming it untouched. If it was used for design or tuning, label this period a retrospective benchmark and rely on prospective frozen forecasts for independent confirmation; do not promise a clean test that does not exist.

## 8. Thresholds, calibration and selection

**Movement threshold selection:** calculate candidate k values as the 25th, 33⅓rd and 40th percentiles of |z| over eligible 2013–2018 origins. These are development candidates, not chosen numeric thresholds. On 2019–2023 data inspect class proportions and stability: require each class at least 15% in every annual fold and neutral share 20–45%. Among feasible candidates prefer the quantile nearest one third, then lower variability of neutral share. If none is viable, revise the target policy before test access and document why. Freeze one k before model ranking; never compare models on different label definitions or pick k merely because neutral accuracy becomes easy. The actual dollar boundary remains volatility-adaptive through A_t.

**Calibration:** compare uncalibrated probabilities with a single-temperature transformation p'_j = exp(log(max(p_j,ε))/T) / Σ_l exp(log(max(p_l,ε))/T), ε=1e−12. Fit T>0 only on the calibration tail by log loss; a bounded numerical search, e.g. 0.25–4, is a numerical safeguard. Select identity versus temperature using later policy-validation performance; do not optimise on calibration fitting loss alone. Avoid isotonic calibration with small samples. If support is insufficient, publish explicitly exploratory probabilities, not “surety”. Calibration can improve reliability but cannot manufacture predictive information.

**Baselines on identical rows/targets:** training-majority class; class-frequency probabilities with additive-one smoothing; always neutral; and a fixed momentum rule using (C_t−C_(t−3))/A_t against the same ±k. A zero-change numeric prediction corresponds to neutral, not a separate trained regressor. Keep V2's binary five-session accuracy separate because its task is different.

**Metrics:** primary directional metric is macro-F1 on all eligible origins; report balanced accuracy, each class's precision/recall, confusion matrix and class counts. Probability metrics are multiclass log loss and Brier score defined as mean Σ_j(p_j−1[y=j])², without dividing by three. Include classwise reliability plots with bin counts; Brier alone is not proof of calibration. Report availability/abstention coverage and excluded-data reasons.

Use paired moving-block bootstrap over consecutive origin dates, block length 20 sessions, 1,000 resamples and 95% intervals, with 10/40-session sensitivity. These are uncertainty estimates under dependence, not guarantees. Also report all three non-overlapping offset cohorts (every third exchange-session origin), without choosing the best offset. Keep stress periods, roll versus non-roll, and normal/high volatility slices visible; do not tune on the final-test slices.

Choose development candidates by mean annual macro-F1, then probability quality and stability. Use the standard deviation of the five annual scores divided by √5 as a descriptive standard-error tie rule, not an independence guarantee. Within one standard error of the leading score, prefer logistic regression, fewer features, and then the shorter training window if performance remains tied. In 2024 validate the selected shortlist and calibration; freeze before the final test. Claim an advantage only if the final test supports it against declared baselines. If not, retain an experimental model with honest status rather than inventing a win.

**Uncertainty is not neutral:** neutral predicts an endpoint inside ±kA_t; uncertainty means evidence for any class is weak. On 2024 only, test max-probability abstention cutoffs at the 0/10/20/30/40/50th percentiles of validation max-probabilities. Choose the largest coverage with at least 50% availability and a positive paired-block lower confidence bound for macro-F1 improvement over the best declared baseline on the same accepted dates. Require at least 20 accepted examples per class; if no candidate qualifies, do not claim confident forecasts. These minimums are conservative reporting policies, not fitted winners. Freeze the cutoff; evaluate both all-row and accepted-row results on the final test.

## 9. Dashboard and stored records

| View | Required content |
|---|---|
| Main card | Direction or no confident forecast; three probabilities and calibration status; contract, daily close, reference and issue times, exact target date and freshness |
| Current chart | Selected-contract daily candles/volume and SMA20; optional neutral band explicitly labelled a classification boundary, not a predicted range |
| Historical market | Roll-neutral dollar movement and monthly volatility/movement; labelled gaps and contract switches |
| Optional market seasonality | Last five completed years' monthly roll-neutral dollar changes, median and observed min/max with counts; current year separate; descriptive only |
| History and evaluation | Immutable issued forecasts and outcomes; simple baseline comparison for users; full fold/metric/calibration details in developer mode |
| Explanations | Pop-ups with plain-language definitions. Logistic class-score contributions or global held-out permutation importance for boosting; no causal claims |

For a synthetic historical series, select a contract using information before session s, then chain its same-contract change C(s) − C(s−1). Do not present the chain as an executable contract price or percentage return. Monthly movement is the sum of these changes; volume is the mean selected-contract daily volume; volatility is the sample standard deviation of daily dollar changes. Mark incomplete months and missing intervals; do not silently compare partial months with full ones.

Keep the other components' charts distinct: News uses the approved monthly WTI spot average/range and events; Fundamentals uses five-year indicator seasonality and monthly/weekly EIA comparisons. Those displays do not provide additional numerical votes.

Store these small reference tables/configurations for V3:

| Record | Minimum fields | Initial population |
|---|---|---|
| Session register | trade date, eligible daily-observation flag, trading intervals, UTC times, exchange zone, closure/early-close reason, source, verified_at, version | Required before validated historical labels/current inference |
| Expiry register | contract, delivery month/year, last trading date, source, verification status/time, version | Historical training contracts and next 12 months; not populated by this document |
| Feature/target config | formulas, windows, warm-up, units, zero rules, k and selection provenance, version | Formulas fixed here; winning k remains unset |
| Model/evaluation manifest | grids, periods, purge/calibration rules, winning family/window/parameters, metrics, data snapshot | Procedure fixed; winners unset until experiments |
| Forecast record | ID, reference and issue times, selected contract/close, target date, probabilities, boundaries, confidence/freshness status, model/calibration/data/calendar versions | Append on actual issuance; never backdate |
| Outcome/revision record | forecast ID, target close/class, first-final value, revised value, timestamps and reason | Append after target maturity |

Use private raw snapshots and local caches; Supabase can hold structured metadata and forecast history. Keep purchased raw data and credentials out of public GitHub. The implementation assistant must not invent missing calendar rows, expiry dates or fitted parameters from prose.

## 10. Readiness and evidence limits

The research sampled historical CL contracts back to 2008, recent preliminary/final bars, missing open interest, an absent current expiry and the negative April 2020 price. Fourteen small engineering checks passed; no model performance was measured. Full archive coverage, expiry/calendar population and integration acceptance checks still need execution. Continuing updates are assumed operationally, not verified contractually. Price semantics remain documented as unknown. These limits should appear in the implementation report alongside actual results.

## Official references

- CME trading hours and holiday schedules: https://www.cmegroup.com/trading-hours.html
- CME CL expiry calendar: https://www.cmegroup.com/markets/energy/crude-oil/light-sweet-crude.calendar.html
- CME NYMEX Chapter 200: https://www.cmegroup.com/rulebook/NYMEX/2/200.pdf
- FinzData API documentation: https://finzdata.com/docs
- FinzData futures coverage: https://finzdata.com/futures-data
- scikit-learn logistic regression: https://scikit-learn.org/stable/modules/generated/sklearn.linear_model.LogisticRegression.html
- scikit-learn histogram gradient boosting: https://scikit-learn.org/stable/modules/generated/sklearn.ensemble.HistGradientBoostingClassifier.html
- scikit-learn calibration guidance: https://scikit-learn.org/stable/modules/calibration.html

The accompanying research specification and evidence archive contain source checks and sample calculations. This reference records ATLAS policy; refresh schedules, buffers, grids and selection gates are design choices, not provider guarantees or demonstrated forecasting advantages.
