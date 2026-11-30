# V3 improvement cycle and research release

No demonstrated predictive advantage. Probabilities are exploratory; no confident forecast is enabled.

## Audit
200 independent checks matched ATR, price-change features and same-contract three-session labels. No numeric mismatches found. This is not independent provider-price verification. Original model weakness was greater in 2026 than 2025. Rollover subsets are small.

## Controlled experiments
Ten controlled variants tested smaller feature sets, robust scaling, relative volatility, class weighting, recency weighting, five/ten-year windows, boosting and random forest.

| Variant | Development macro-F1 | Log loss |
|---|---:|---:|
| original_lr | 0.3139 | 1.1225 |
| lr_reduced | 0.3133 | 1.1026 |
| lr_robust | 0.3180 | 1.1200 |
| lr_balanced | 0.3285 | 1.1039 |
| lr_recent | 0.3127 | 1.1013 |
| boost_normalized | 0.3238 | 1.2455 |
| boost_reduced | 0.3308 | 1.2311 |
| rf_depth6 | 0.3130 | 1.1162 |
| rf_depth10 | 0.3153 | 1.1197 |
| lr_ten_year | 0.3097 | 1.0985 |

## Later-period exploratory review
Later-period review: January 2025–30 October 2026, 394 examples. Previously inspected data; this improvement cycle is exploratory.

| Model | Macro-F1 | Balanced accuracy | Log loss |
|---|---:|---:|---:|
| Default logistic regression | 0.3222 | 32.30% | 1.1046 |
| Experimental reduced boosting | 0.3460 | 34.64% | 1.1252 |
| Simple momentum baseline | 0.3523 | 35.23% | 23.1448 |
| Historical-frequency baseline | 0.1811 | 33.33% | 1.0914 |

Momentum is a hard-label baseline: its one-hot log loss is not a useful probability benchmark. Use historical frequency to compare probability quality.
Original logistic regression remains the default: experimental boosting improves directional scores but worsens probability losses and does not beat momentum. All annual/monthly news and EIA context remains separate from market probabilities.
Boosting-minus-momentum macro-F1 block interval: [-0.10382506790420819, 0.07975538454666622]. It includes zero.

## Next research priorities
Stop this bounded search rather than tune repeatedly against known outcomes. Next useful inputs are same-date futures-curve spreads and contract liquidity measures, with point-in-time construction and renewed development rules. Record forward predictions before claiming independent improvement. Changing horizons defines a new task and must not be presented as improvement on the original three-session benchmark.

## Application and deployment
User view shows a readable evaluation summary and pop-up explanations. Full candidate grids and data diagnostics remain in developer mode. Current versus historical dates are explicit. A secret-free, read-only public-EIA/aggregate-evaluation snapshot is prepared; it contains no paid CL raw bars or trained model pickle. Live ingestion/storage/AI credentials are not enabled by this snapshot.
Deployment pending Render reauthentication. No live URL or successful cloud deployment is claimed.

## Verification
Full automated suite: 102 passed, one existing optional test skipped. Streamlit AppTest exercised all workspace pages, fundamentals/news subviews and the evaluation popup with both local and snapshot data. The local deployment entry point returned HTTP 200 from the health endpoint. These checks do not validate live cloud ingestion or provider availability.
