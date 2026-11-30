# Research-primary model finalisation

The approved primary is histogram gradient boosting with the exact Cycle 3 `boost_curve` configuration: 11 features, five-year training window, 150 iterations, seven leaves, minimum 40 samples per leaf, L2=10, learning rate .035, early stopping off and seed 17. Inputs are the seven core features plus spread/ATR, curvature/ATR, five-session same-pair spread change/ATR and relative next-contract log volume. The three-session target and frozen movement threshold are unchanged.

This is a deliberate research selection after inspecting historical results. The reported 38.60% balanced accuracy is not a probability, independent validation, or demonstrated trading edge. The confidence gate remains unsupported. Temperature scaling follows the prior validation decision and is fitted only on the chronological calibration tail; unsupported calibration is labelled uncalibrated.

## Routine use

After updating FinzData inputs and rebuilding the market dataset with the existing commands, run these from the repository root in Windows PowerShell:

```powershell
.\.venv\Scripts\python.exe -m atlas.v3.cli forecast
.\.venv\Scripts\python.exe -m atlas.v3.cli score-outcomes
.\.venv\Scripts\python.exe -m streamlit run app.py
```

The first forecast builds a cached monthly model from the private historical archive. Cache identity includes training/calibration inputs and policy metadata. Later forecasts reuse that model when inputs are unchanged. No paid archive or model binary is committed publicly. Existing original logistic policy is retained for comparisons and rollback; the new separate configuration is `config/v3/market_primary.json`.

Each issuance stores the primary direction/probabilities, logistic comparison, momentum direction, contract, reference/target dates, threshold, calibration status and model signature. Repeated issuance preserves the original forecast. Outcome scoring waits for a final target-contract bar, ignores forecasts issued after the target, and appends one outcome per forecast. Future corrections remain a provider-vintage limitation. No scheduler has been added: these CLI operations must be run explicitly or scheduled separately.

Current inference requires final, finite same-date companion-contract features. Missing live curve data produces a waiting state rather than training-time median substitution. Current source close must match the dataset reference close. Verified calendars, expiry safeguards and the next-day 08:00 New York gate remain active. The dashboard labels output experimental and provides a comparison popup. Fundamentals and news do not alter the probabilities.

## Verification and current state

112 tests passed and one existing legacy model test skipped. A real archive fit used 1,190 training origins and reproduced identical predictions after cache reload. An isolated historical end-to-end check exercised issuance, comparison recording and repeat issuance; these temporary forecasts are not forward-performance evidence. Real-time invocation remains in the existing waiting state at the next-day final-bar check. No new live forecasting accuracy or deployment is claimed.

The public preview remains a saved research snapshot. Fresh runtime data, private credentials and deployment setup are still required for live operation. Main is unchanged; this integration belongs to v3-development.
