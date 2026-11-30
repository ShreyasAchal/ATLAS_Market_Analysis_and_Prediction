# ATLAS V3 — extended modelling experiment

## Outcome

Selected candidate: `ensemble`. Replacement gate passed: **False**. Results are exploratory because the later historical period has already been examined. The existing frozen policy is unchanged.

## What was tested

24 configurations across logistic regression, histogram gradient boosting, random forest, Extra Trees and RBF support-vector classification. Windows: three, five and ten years, plus expanding history since 2008. The archive contains 317,689 contract-day bars; these are not independent prediction examples. There are 4,308 matured, eligible forecast origins. More contract rows were used to describe the curve, not to multiply overlapping training targets.

New information: same-date nearby-contract price spread, curve curvature, five-session change in the same contract-pair spread, relative next-contract volume, liquidity share, distance to expiry, annual seasonality, candle body/close location/overnight gap and relative volatility. Open interest remains excluded because its historical coverage is incomplete. All calculated values are available by the reference close. Historical records can still contain provider revisions: this is not a first-publication-vintage backtest.

Core features retain 1/5/20-session changes, RSI14, volatility ratio, range position and relative volume. The curve subset adds four features: spread/ATR, curvature/ATR, five-session spread change/ATR and log next/current volume. Missing new inputs are imputed only from each training window, with missingness flags. No EIA/news contextual votes are incorporated into market probabilities.

## Evaluation clarification

An initial concern about missing month-end forecasts was not confirmed: the original later-period evaluator already retained targets crossing month ends. The later review therefore uses the same 394 origins as before. Cycle 3 development evaluates 2019–2023 as one continuous interval, so targets crossing internal year boundaries are retained; the earlier development batches stopped at each year end. The original control is rerun under the same Cycle 3 procedure. Archived earlier results are preserved. Regression tests explicitly protect month-boundary inclusion.

Development: 2019–2023. Validation: 2024. Later reused review: January 2025–30 October 2026. Monthly refits use only matured labels; a 126-origin chronological calibration tail is separated from training with purged targets. Threshold and horizon remain fixed. Random splits were not used. Top development candidates from at most three model families and their equal-weight probability ensemble were compared in validation; the best validation macro-F1 selected the review candidate. SVM uses an explicit softmax of decision scores followed, where validation supports it, by chronological temperature calibration; these are exploratory probability estimates.

## Later-period results

| Approach | Examples | Macro-F1 | Balanced accuracy | Log loss ↓ | Brier ↓ |
|---|---:|---:|---:|---:|---:|
| Selected experiment | 394 | 0.3122 | 34.43% | 1.1102 | 0.6754 |
| Original logistic control | 394 | 0.3222 | 32.30% | 1.1046 | 0.6714 |
| Momentum rule | 394 | 0.3523 | 35.23% | — | — |
| Historical class frequencies | 394 | 0.2413 | 29.15% | 1.0940 | 0.6640 |

Momentum is a hard direction rule, so its one-hot probability losses are not presented as meaningful probability comparisons. Use historical frequencies as the probability benchmark. Macro-F1 gives each class equal weight while considering precision and recall; balanced accuracy is the mean recall across classes. Neither is a predicted probability of profit.

## Year-by-year stability

| Year | Model macro-F1 | Momentum macro-F1 | Model balanced accuracy |
|---|---:|---:|---:|
| 2025 | 0.3099 | 0.3438 | 35.22% |
| 2026 | 0.3147 | 0.3479 | 34.19% |

## Ensemble members: diagnostic comparison

These members were evaluated to construct the selected ensemble. Inspecting their individual later scores is a post-selection diagnostic; it does not make the best-looking member a preselected test winner.
| Member | Macro-F1 | Balanced accuracy | Log loss | 95% macro-F1 difference vs momentum |
|---|---:|---:|---:|---|
| lr_curve_3 | 0.3271 | 34.07% | 1.1016 | [-0.1062, 0.0548] |
| svm_curve | 0.2949 | 33.29% | 1.1969 | [-0.1397, 0.0328] |
| boost_curve | 0.3790 | 38.60% | 1.0947 | [-0.0510, 0.0957] |

The curve-feature boosting member is worth forward observation, but its interval includes zero and its probability losses remain slightly worse than its historical-frequency benchmark. It is retained in the experimental checkpoint, not promoted to the production policy. The selected ensemble identified only 20 of 147 neutral outcomes; poor neutral recognition explains why its balanced accuracy rose while macro-F1 fell.

## Uncertainty and sensitivity

Paired moving-block 95% intervals for macro-F1 difference versus momentum:
- 10-origin blocks: [-0.1326, 0.0572].
- 20-origin blocks: [-0.1319, 0.0491].
- 40-origin blocks: [-0.1374, 0.0413].

These conditional intervals do not correct for repeated model searches. Even a positive interval on reused data is not independent confirmation.

| Non-overlapping offset | Examples | Model macro-F1 | Momentum macro-F1 |
|---|---:|---:|---:|
| 0 | 132 | 0.3190 | 0.3827 |
| 1 | 131 | 0.3300 | 0.3318 |
| 2 | 131 | 0.2840 | 0.3402 |

## Error analysis

| Slice | Examples | Model macro-F1 | Momentum macro-F1 |
|---|---:|---:|---:|
| high_volatility | 155 | 0.3055 | 0.3216 |
| ordinary_volatility | 239 | 0.3127 | 0.3669 |
| backwardation | 392 | 0.3114 | 0.3541 |
| contango_or_flat | 2 | 0.2222 | 0.0000 |
| expiry_switch | 19 | 0.2056 | 0.4212 |

Volatility cut is the pre-2024 80th percentile of ATR/absolute-price with a $20 denominator floor. Slices are diagnostic and are not used to select regimes for live forecasts. Small roll samples do not establish roll-specific skill. Only two later-review observations are flat/contango, so this period cannot establish performance across both curve regimes.

## Development comparison

| Configuration | Mean annual macro-F1 | Mean annual log loss |
|---|---:|---:|
| lr_curve_3 | 0.3801 | 1.1046 |
| svm_curve | 0.3707 | 1.3728 |
| lr_curve_10 | 0.3633 | 1.0971 |
| boost_curve | 0.3622 | 1.1398 |
| lr_curve_strong | 0.3539 | 1.0980 |
| lr_curve_5 | 0.3518 | 1.1026 |
| rf_curve | 0.3493 | 1.1065 |
| boost_full_3 | 0.3479 | 1.1770 |
| svm_full | 0.3463 | 1.4272 |
| lr_full_recent | 0.3432 | 1.1138 |
| lr_curve_expanding | 0.3426 | 1.0957 |
| lr_full | 0.3423 | 1.1360 |
| rf_full | 0.3403 | 1.1087 |
| lr_full_robust | 0.3381 | 1.1333 |
| extra_full_expanding | 0.3360 | 1.1042 |
| rf_full_expanding | 0.3317 | 1.1095 |
| lr_core | 0.3268 | 1.1037 |
| boost_core | 0.3258 | 1.1543 |
| boost_full_5 | 0.3246 | 1.1598 |
| boost_full_expanding | 0.3196 | 1.1253 |
| extra_full | 0.3189 | 1.1056 |
| boost_full_10 | 0.3173 | 1.1355 |
| original_lr | 0.3155 | 1.1220 |
| boost_full15 | 0.3140 | 1.2007 |

## Data and engineering checks

Missing companion-contract inputs: {'move_1': 0, 'move_5': 0, 'move_20': 0, 'rsi14': 0, 'volatility_ratio': 0, 'range_position': 0, 'relative_volume': 0, 'spread_atr': 2, 'curvature_atr': 43, 'spread_change5': 2, 'log_next_volume': 2, 'front_share': 43, 'days_to_expiry': 0, 'season_sin': 0, 'season_cos': 0, 'body_atr': 0, 'close_location': 0, 'gap_atr': 0, 'relative_atr': 0}. No extra dates were dropped to improve reported scores; train-only imputation handles these gaps.

106 automated tests passed; one legacy fitted-model test was skipped because its private V2 model artifact is absent. New tests check month-crossing targets, training/calibration separation, feature invariance to future bars, preliminary companion-bar exclusion and frozen imputation. A discovered empty-rejection data-cleaning bug was fixed. These checks establish implementation behavior, not predictive skill.

## Recommendation

Development ablation: compare lr_core and lr_curve_5 for the added curve inputs under the same five-year window and class balancing. Compare lr_curve_3/5/10/expanding for the history-length effect. These comparisons are development evidence, not independent proof of causality or future performance.
Do not enable stronger confidence claims unless both directional and probability comparisons support them. Keep unsuccessful variants as documented research, not hidden tuning. Use forward-recorded predictions to assess any promising candidate. Longer histories, more features and more complicated models are not automatically better. The deployment and existing fundamentals/news components are unaffected by this experiment.

## Reproduction

Run `python scripts/research_v3_cycle3.py`, then `python scripts/summarize_v3_cycle3.py` from the repository root with the private archive and reconciled registers present. Keep numerical-library thread counts at one for reproducible runtime. The frozen plan records data/module hashes and the predeclared search; development predictions, selection, review, diagnostics and experimental model checkpoint are stored under ignored `artifacts/v3/cycle3/`. Do not upload private bars, predictions or model artifacts to the public repository.
