# ATLAS V3 — logistic regression feature optimisation

## Outcome

56 unique logistic configurations were tested. Selected feature group: **curve_seasonality**, with **14 inputs**. The predeclared replacement gate returned **False**. The production policy and current model remain unchanged.

## Scope and controls

All candidates use multinomial logistic regression and the existing three-session, three-class target. Contract selection, expiry safeguard, target threshold, final-bar checks and chronological pipeline remain intact. EIA and news remain independent context. Both the seven-feature reference and original twelve-feature model are evaluated as controls. There is no external-data download or hidden change to the forecasting task.

The work adds interpretable feature groups, tests removal of potentially redundant inputs, and varies L2 regularization, standard/robust scaling, class weighting and recency weighting. It does not claim that any individual indicator has already proven predictive value.

## Procedure

1. Compare 14 feature groups under three- and five-year windows, plus two existing controls.
2. For the top two distinct development feature groups, test C = 0.01, 0.1 and 1; standard/robust scaling; balanced/unweighted classes; and two/four-year recency half-lives. Smaller C means stronger coefficient shrinkage.
3. Rank development using mean annual macro-F1 minus 0.25 × its standard deviation across 2019–2023. Break ties by probability loss and then feature count. This rewards stability as well as average score.
4. Compare the top three distinct feature groups on 2024 validation. Prefer candidates achieving at least 20% recall for every class, then select macro-F1 and log loss. If none passes, retain a diagnostic candidate but do not endorse it.
5. Evaluate only the selected candidate and controls on the already-reviewed January 2025–30 October 2026 period. No random split or relabelling of reused data as a fresh holdout.

Each monthly refit uses matured labels only. A 126-origin chronological calibration tail is separated from training with purged targets. Imputation and scaling are fitted on training observations. Temperature calibration is used only if validation log loss and Brier both improve and all folds have calibration support.

## Selected configuration

- Window: 3 years.
- C: 0.1; scaler: standard; class balancing: True.
- Recency half-life: not used.
- Calibration: temperature; validation class-recall gate: False.

| Input | Meaning |
|---|---|
| move_1 | One-session close change / ATR20 |
| move_5 | Five-session close change / ATR20 |
| move_20 | Twenty-session close change / ATR20 |
| rsi14 | Wilder RSI14 centred at 50 and scaled by 50 |
| volatility_ratio | 5-session / 20-session standard deviation of close changes |
| range_position | Close position relative to prior 20-session high/low range |
| relative_volume | Current volume / prior 20-session mean volume |
| spread_atr | Selected contract close minus next contract close, divided by ATR20 |
| curvature_atr | Selected minus twice next plus second-next close, divided by ATR20 |
| spread_change5 | Five-session change in the same contract-pair spread / current ATR20 |
| log_next_volume | log(1 + next-contract volume) minus log(1 + selected-contract volume) |
| season_sin | Sine of annual calendar phase |
| season_cos | Cosine of annual calendar phase |
| days_to_expiry | Eligible exchange sessions remaining to contract expiry |

## Later-period comparison

All figures below use the same 394 eligible forecast origins. Higher macro-F1 and balanced accuracy are better; lower probability losses are better. Balanced accuracy is mean recall across the three classes, not a probability of profit.
| Model | Macro-F1 | Balanced accuracy | Log loss | Brier |
|---|---:|---:|---:|---:|
| Selected logistic candidate | 0.3279 | 34.00% | 1.1078 | 0.6720 |
| Original twelve-feature logistic | 0.3222 | 32.30% | 1.1046 | 0.6714 |
| Seven-feature logistic control | 0.3097 | 31.52% | 1.1029 | 0.6699 |
| Momentum direction rule | 0.3523 | 35.23% | — | — |
| Historical class frequencies | 0.2413 | 29.15% | 1.0940 | 0.6640 |

Momentum makes hard direction decisions; its one-hot probability losses are not a useful probability benchmark. Historical frequencies are the probability baseline. Both logistic controls use the original temperature-calibration policy without tuning on review outcomes.

## Stability

| Period | Candidate macro-F1 | Momentum macro-F1 | Candidate balanced accuracy |
|---|---:|---:|---:|
| 2025 | 0.3446 | 0.3438 | 35.51% |
| 2026 | 0.2998 | 0.3479 | 31.31% |

Paired moving-block 95% intervals for macro-F1 improvement over momentum:
- 10-origin blocks: [-0.1049, 0.0625].
- 20-origin blocks: [-0.1075, 0.0557].
- 40-origin blocks: [-0.1126, 0.0511].

These intervals are conditional diagnostics, not correction for repeated model searches. Previous exposure to this period prevents an independent success claim.

| Non-overlapping offset | Examples | Candidate macro-F1 | Momentum macro-F1 |
|---|---:|---:|---:|
| 0 | 132 | 0.3766 | 0.3827 |
| 1 | 131 | 0.3139 | 0.3318 |
| 2 | 131 | 0.2892 | 0.3402 |

## Direction-specific errors

| Actual class | Examples | Recall | Precision |
|---|---:|---:|---:|
| bearish | 108 | 46.3% | 31.1% |
| neutral | 147 | 32.0% | 34.1% |
| bullish | 139 | 23.7% | 34.7% |

## Feature-group consistency in development

The table uses matched C=.1, standard scaling and balanced classes. Results are development evidence; there is no guarantee an input remains useful in future markets.
| Group | Years | Mean annual macro-F1 | Annual standard deviation | Stability score |
|---|---:|---:|---:|---:|
| core_curve | 3 | 0.3801 | 0.0460 | 0.3686 |
| curve_without_rsi | 3 | 0.3809 | 0.0552 | 0.3671 |
| curve_seasonality | 3 | 0.3659 | 0.0209 | 0.3607 |
| core_liquidity | 3 | 0.3675 | 0.0324 | 0.3594 |
| curve_neutral | 3 | 0.3684 | 0.0379 | 0.3589 |
| curve_candle | 3 | 0.3696 | 0.0486 | 0.3575 |
| curve_without_long_trend | 5 | 0.3669 | 0.0460 | 0.3554 |
| core7 | 3 | 0.3604 | 0.0223 | 0.3548 |
| core_liquidity | 5 | 0.3658 | 0.0503 | 0.3532 |
| curve_without_rsi | 5 | 0.3595 | 0.0307 | 0.3519 |
| lean_curve | 3 | 0.3549 | 0.0138 | 0.3515 |
| curve_flow | 3 | 0.3597 | 0.0392 | 0.3499 |
| core_curve_price | 3 | 0.3587 | 0.0422 | 0.3482 |
| curve_neutral | 5 | 0.3544 | 0.0421 | 0.3439 |
| curve_without_long_trend | 3 | 0.3526 | 0.0359 | 0.3436 |
| curve_candle | 5 | 0.3510 | 0.0328 | 0.3428 |
| curve_risk | 3 | 0.3493 | 0.0264 | 0.3427 |
| lean_curve | 5 | 0.3496 | 0.0315 | 0.3417 |
| core_curve | 5 | 0.3518 | 0.0411 | 0.3415 |
| curve_seasonality | 5 | 0.3472 | 0.0307 | 0.3396 |
| curve_flow | 5 | 0.3479 | 0.0355 | 0.3391 |
| lean | 3 | 0.3396 | 0.0211 | 0.3344 |
| lean_curve_neutral | 3 | 0.3373 | 0.0201 | 0.3322 |
| lean_curve_neutral | 5 | 0.3355 | 0.0204 | 0.3303 |
| core_curve_price | 5 | 0.3366 | 0.0369 | 0.3274 |
| core7 | 5 | 0.3268 | 0.0448 | 0.3156 |
| curve_risk | 5 | 0.3191 | 0.0377 | 0.3097 |
| lean | 5 | 0.3137 | 0.0286 | 0.3065 |

## Validation shortlist

| Group | C | Scaler | Class weights | Macro-F1 | Minimum class recall |
|---|---:|---|---|---:|---:|
| core_curve | 1 | robust | balanced | 0.3261 | 14.7% |
| curve_without_rsi | 1 | standard | balanced | 0.3238 | 14.7% |
| curve_seasonality | 0.1 | standard | balanced | 0.3449 | 13.7% |

## Additional variables evaluated

| Variable | Definition |
|---|---|
| move_3 | Three-session close change / ATR20 |
| move_10 | Ten-session close change / ATR20 |
| downside_share20 | Sum of squared negative daily changes / sum of all squared daily changes, over 20 sessions |
| range_ratio5 | Mean five-session intraday range / ATR20 |
| signed_volume5 | Five-session sum of sign(close change) × volume / sum of volume |
| volume_ratio5_20 | Five-session mean volume / twenty-session mean volume |
| efficiency20 | Absolute net 20-session movement / sum of absolute daily changes |
| abs_move_1 | Absolute one-session ATR-normalised movement |
| abs_move_3 | Absolute three-session ATR-normalised movement |
| abs_move_5 | Absolute five-session ATR-normalised movement |
| abs_rsi | Distance of centred RSI from zero |

Absolute-value transformations let logistic regression distinguish magnitude from direction; they remain fixed input transformations, not a replacement ML algorithm. Rolling inputs use the same contract and restart after missing sessions. Missing new inputs are represented explicitly and imputed from training-only medians. Raw prices can be negative. Open interest is excluded because availability is inconsistent; outside markets were not mixed in without verified session alignment.

## Engineering verification

109 tests passed; one existing legacy fitted-model test skipped. New checks cover hand-calculated features with negative prices, future-data invariance, missing-session resets, unique feature lists and use of logistic regression in every candidate. Historical archive revisions and source-price accuracy still require independent provider checks; numeric tests do not establish predictive skill.

## Recommendation

Logistic regression remains the approved model family. Contract spreads and relative contract volume are promising research inputs, but no new combination has demonstrated consistent later-period improvement. The 14-input diagnostic candidate is not recommended as a production replacement: all three shortlisted candidates failed the validation recall gate, and performance weakened in 2026. Keep the existing production feature set while preserving this experiment for review.

Keep any improvement labelled experimental until new forecasts confirm it. Adding indicators is not automatically helpful; retain the smallest supported group rather than every variable. The original current model is not overwritten by the experiment. Saved artifacts include the selected fitted logistic pipeline and calibration details, so a supported candidate can later be integrated without redesigning the application.

## Reproduction

Run `python scripts/research_v3_logistic.py`, then `python scripts/summarize_v3_logistic.py`, with the existing private archive, reconciled calendar and Cycle 3 enriched dataset available. Set OMP_NUM_THREADS=1, OPENBLAS_NUM_THREADS=1 and MKL_NUM_THREADS=1 for controlled CPU usage. The frozen plan records source/data hashes and selection rules. All per-configuration predictions, selection, later review and private fitted model are retained in ignored `artifacts/v3/logistic_cycle4/`.
