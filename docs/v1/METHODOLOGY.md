# Implemented methodology — version 0.1

## Scope and target

Only CL=F and five scheduled trading sessions are implemented. There is no one-session extension. `target=1` when the observed provider close five sessions later exceeds the reference close; otherwise `target=0`. Unknown future outcomes remain missing, including the final five rows. An outcome is excluded if any close in the six-date reference-to-outcome window is missing.

CL=F is a provider-assembled futures series. Per-row historical contract identity and roll adjustments have not been established. All fitted results and forecasts carry `strict_evaluation_allowed=false`. This flag cannot be removed by a config edit. A later contract-aware implementation needs a reviewed data contract, feature lookback treatment, and roll-crossing target exclusions.

## Calendar and cutoff

`pandas_market_calendars` supplies the `CMEGlobex_CL` session-date index. Its version is recorded with each model. It is package code, not a live exchange calendar service. Yahoo's daily Unix timestamps are converted to America/New_York calendar labels. Differences from the calendar are reported, not silently repaired. Early-close times are not used to claim earlier price availability.

The prototype cutoff is the end of each labelled date, 23:59:59 America/New_York. A 30-minute completion grace follows. This avoids using the current day's incomplete provider bar. The actual generation and retrieval times are stored separately. At this cutoff, the next Globex session may already have opened; the prototype is not an executable close-to-close strategy. The provider bar convention and calendar still need reconciliation before strict claims.

## Data handling

Successful HTTP responses are stored by SHA-256 with URL, retrieval time and content type. Cache pointers are updated atomically; cached bytes are hash-checked. A six-hour cache reduces requests. Each request has a timeout and at most two attempts; 401/403/404/429 are not retried to work around access controls. Cached fallback after a network failure is explicitly marked, and a failed price refresh blocks a new forecast.

Prices are sorted; duplicate dates fail validation. Nonfinite values become missing. Inconsistent OHLC relationships and negative volume quarantine the affected bar. Zero/negative prices are retained. Every scheduled date stays in the frame, even when Yahoo has no row. Price gaps are never interpolated or forward-filled.

EIA stocks (thousand barrels), table inventory (million barrels), production (thousand barrels/day), FRED dollar index and 2-year yield are parsed with explicit units. These contextual values are displayed as current observations only. Historical observation dates are not assigned guessed release timestamps. Current-vintage downloads and a single historical EIA release pilot do not establish a complete point-in-time dataset. The EIA JSON release timestamp describes the current release, not each historical row.

The official RSS feeds and a small linked-article pilot are collected and cached. Feed URL duplicates are removed. EIA's `EST` labels in daylight-saving months are flagged for review. Article text has not undergone a factual extraction audit or relevance classification. No text enters model training in version 0.1.

## Feature definitions

For close `P`, high `H`, low `L`, and volume `V`:

| Feature | Definition |
|---|---|
| change_1 | P[t] − P[t−1] |
| change_5 | P[t] − P[t−5] |
| ma_gap_5 | P[t] − mean of P[t−4:t] |
| ma_gap_20 | P[t] − mean of P[t−19:t] |
| volatility_20 | Sample standard deviation of the last 20 one-session dollar changes |
| range_1 | H[t] − L[t] |
| volume_log_change_5 | log(1+V[t]) − log(1+V[t−5]) |

All price-based features must be present. Only missing volume features are imputed with training medians. No backward filling or log-price return is used. Rolling-window requirements deliberately exclude extended regions around missing prices; the resulting sample reduction is reported rather than hidden.

## Training and evaluation

Eligible examples are divided 60%/20%/20% in date order. Training rows with outcome dates at or beyond the first validation reference date are removed. Validation rows with outcome dates at or beyond the first test reference date are also removed. This uses actual dates, not a fixed number of surviving rows.

Each candidate fits a median imputer, standard scaler and regularized logistic regression only on training data. C is selected from 0.1, 1 and 10 by validation Brier score; ties prefer smaller C. The chosen model is not refitted on validation or test observations. The threshold remains 0.5. Random forest comparison is deferred, rather than added without a specific need.

The baseline emits the training higher-class frequency as its probability and predicts the corresponding training majority class. Both models use exactly the same evaluation dates. Reports include accuracy, balanced accuracy, Brier score, confusion matrices, class balance and five fixed calibration bins. No post-test calibration is fitted.

For non-overlapping evaluation, retain the first test date, then the earliest reference date at or after the preceding selected outcome date. Shared endpoints are allowed; return intervals do not overlap. This does not establish statistical independence under serial dependence.

This is a development holdout used while building the first model. A final three-component experiment needs a separately reserved future test period or prospectively collected outcomes. Do not tune new features against this test and then call it untouched.

## Forecasts and explanations

Routine inference loads the saved model and preprocessing. Every forecast stores reference/outcome sessions, cutoff/generation times, source hash, model ID, inputs and feature effects. There is one immutable forecast per reference date/model; refreshing does not rewrite it when the provider revises history. A new model can make a separate record and will have a different ID.

The aggregation interface validates common targets, cutoffs, probabilities and nonnegative weights summing to one. Version 0.1 uses the explicit `market_only_development` configuration with weight 1. Fundamentals and context are unavailable, not zero-valued estimates. The three-component engine remains incomplete.

Feature effects are standardized feature values multiplied by fitted logistic coefficients; they add to the intercept in log-odds space. They describe this model, not causal influence. Explanations use deterministic templates and recorded inputs. Prospective flags only mean a record preceded its outcome cutoff; they do not prove a completely unseen training process or immediate execution at the reference close.

## Sources and technical references

- Yahoo chart endpoint and [CL=F page](https://finance.yahoo.com/quote/CL=F/). Direct JSON reader; no claim of a supported public API or unrestricted redistribution.
- [EIA Weekly Petroleum Status Report](https://www.eia.gov/petroleum/supply/weekly/) and [archive](https://www.eia.gov/petroleum/supply/weekly/archive/).
- [FRED DTWEXBGS](https://fred.stlouisfed.org/series/DTWEXBGS), [DGS2](https://fred.stlouisfed.org/series/DGS2), [ALFRED](https://alfred.stlouisfed.org/).
- [EIA Today in Energy RSS](https://www.eia.gov/rss/todayinenergy.xml), [Federal Reserve monetary releases RSS](https://www.federalreserve.gov/feeds/press_monetary.xml).
- [CME CL specifications](https://www.cmegroup.com/markets/energy/crude-oil/light-sweet-crude.contractSpecs.html).
- [pandas-market-calendars](https://pandas-market-calendars.readthedocs.io/en/latest/), [scikit-learn logistic regression](https://scikit-learn.org/stable/modules/generated/sklearn.linear_model.LogisticRegression.html), [Streamlit AppTest](https://docs.streamlit.io/develop/api-reference/app-testing/st.testing.v1.apptest).
