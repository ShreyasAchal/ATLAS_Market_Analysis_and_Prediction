# V3 market model comparison

## Evaluation protocol

Three classes (bearish, neutral, bullish), three accepted sessions ahead. Development: 2019–2023; policy validation: 2024; frozen retrospective benchmark: January 2025–30 October 2026. Monthly refits use matured labels, a separate 126-observation calibration tail and a purge between fit/calibration periods. The final benchmark does not choose the model. V2 exposure means this is not a pristine independent holdout.

Historical calendar reconciliation and exclusions are described in RECONCILIATION.md. Data are latest-vintage. No transaction costs, trading profits or causal claims are evaluated.

Training-window coverage requires the archive to begin before the requested window and at least 200 usable observations per requested year; excluded edge months do not shorten the window. Two execution fixes were tested: list-compatible class labels and gap-aware coverage checking. All 51 targeted tests passed.

## Development comparison

| Family | Best mean annual macro-F1 | Training years |
|---|---:|---:|
| logistic | 0.3164 | 5 |
| boosting | 0.3326 | 5 |

The predeclared one-standard-error preference can select a simpler candidate rather than the maximum development score.

Selected specification: `{"family": "logistic", "years": 5, "C": 0.1}`.
Neutral band: ±0.5183 ATR. Calibration: temperature. Abstention threshold: None.

## Frozen benchmark

| Method | Macro-F1 | Balanced accuracy | Log loss | Multiclass Brier |
|---|---:|---:|---:|---:|
| Selected model | 0.3222 | 0.3230 | 1.1046 | 0.6714 |
| frequency | 0.1811 | 0.3333 | 1.0914 | 0.6620 |
| majority | 0.1811 | 0.3333 | 22.5959 | 1.2538 |
| neutral | 0.1811 | 0.3333 | 22.5959 | 1.2538 |
| momentum | 0.3523 | 0.3523 | 23.1448 | 1.2843 |

Benchmark observations: 394. Class counts (bearish, neutral, bullish): [108, 147, 139].

Block-bootstrap macro-F1 difference intervals against momentum: `{"10": [-0.12523267406014668, 0.05524184178366712], "20": [-0.12521526744994826, 0.047267140325856924], "40": [-0.12063047057955406, 0.04340328350923555]}`. These are dependence-aware diagnostics, not a guarantee of future performance.

No confident-direction claim is enabled if the validation-derived abstention threshold is null. The website must distinguish exploratory model probabilities from demonstrated confidence.

Reproduce: `develop`, then `validate-policy`, then `benchmark`, then `python scripts/summarize_v3_models.py`. Frozen policies and benchmark reports cannot be overwritten by the evaluation commands. Private artifacts include predictions, calibration diagnostics and the fitted monthly estimator.

## Interpretation and application behaviour

The selected model does not demonstrate predictive superiority. It trails momentum in macro-F1 and balanced accuracy, and trails historical-frequency probabilities in log loss and Brier score. All three non-overlapping cohorts also trail momentum in macro-F1; block-bootstrap intervals include zero. Calibration improved the predeclared validation probability criteria, but does not by itself establish reliable confidence.

Macro-F1 balances performance across the three classes; it is not percentage accuracy. Balanced accuracy averages class recall. Lower log loss and Brier are better. The one-hot majority/neutral/momentum rules incur very large probability losses whenever wrong, so the frequency baseline is the meaningful probability comparison.

Keep this as a transparent research model with exploratory probabilities and no confident-direction claim. The current results justify neither a guaranteed direction nor trading performance claims. Gradient boosting was compared during development; the later frozen benchmark evaluates the selected logistic model only. No post-benchmark retuning or switch of model was performed. No deployment or merge occurred.
