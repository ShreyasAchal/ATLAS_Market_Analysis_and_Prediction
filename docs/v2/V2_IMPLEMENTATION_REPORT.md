# ATLAS V2 — implementation report

Prepared 23 November 2026 (India). Execution timestamps in the attached JSON records use UTC. Scope: free-first CL research, five-session forecasting, a revised local dashboard and explicit evidence tracking.

## 1. Delivery status

**V2 software is implemented and locally tested; a complete three-factor forecasting result is not yet demonstrated.** The market model runs. FinzData and free AI adapters are implemented, but the new credentials were not configured in this workspace, so their live V2 checks remain pending. Verified contextual training history is also missing.

The working V1 project was kept intact. V2 is a separate folder. There were no actual Groq/OpenRouter requests or paid calls during this implementation.

| Area | Implemented | Current limitation |
|---|---|---|
| Market data | Existing free price pipeline retained; missing sessions, incomplete bars and negative prices handled; paired indicator experiment | CL=F historical contract/roll mapping and settlement definition remain unresolved |
| FinzData | Daily individual-contract adapter; strict bar checks; separate selectable chart; failed refresh preserves old data with a warning | New key not available here; full coverage, expiry and exchange timing unverified |
| Fundamentals | EIA inventory/production capture; backward availability joins; audited CSV importer; independent logistic model trainer; official-report AI extraction path | Zero eligible historical training rows in the actual captured dataset; numerical forecast withheld |
| Macro/context | Broad dollar index and two-year yield capture; independent trainer; official-text AI extraction path | Same history gap; no trained text forecasting features |
| AI | Fixed Groq 120B/20B pilots; optional fixed OpenRouter free model; bounded requests; schema, quotation and numeric checks; comparison/review export | Adapter tested with simulated responses; real extraction quality and quota behaviour pending |
| Combined forecast | Matching-target checks, equal weights over usable numerical models, explicit reduced mode | Current market weight is 1; AI interpretations do not supply numerical probabilities |
| UI | Dark three-page layout; candles/volume; visible-range reference lines; component cards; metrics, sources and monthly history views | Advanced dialogs/settings editor and related-market cards deferred |
| Storage/access | Immutable SQLite evidence/version/forecast records; primary forward-record rule; local developer password, expiry/logout and server-side action checks | Local demo security, not public multiuser authentication |

## 2. Measured results

All **13 attempted public-source requests succeeded** in the live collection check: Yahoo, EIA/FRED data, feeds, one EIA archive sample and four official articles. Parsing success does not establish long-term reliability or historical vintage correctness.

The price table has 2,518 provider rows, 2,580 scheduled rows and 2,515 valid closes, covering 2016-11-22 through 2026-11-20. **65 scheduled closes are missing** and stay missing. No prices are interpolated. The genuine nonpositive April 2020 price remains included.

The market split contains 626 training, 205 validation and 210 development-test observations after exclusions and boundary purging. Regularisation was selected on validation Brier score.

| Development test | Accuracy | Balanced accuracy | Brier score (lower is better) |
|---|---:|---:|---:|
| Seven-feature logistic model | 52.38% | 50.68% | 0.2519 |
| Training-majority baseline | 51.90% | 50.00% | 0.2506 |

These results show **no convincing forecasting advantage**. Do not describe software completion as predictive success. This is an inspected development test, not a new untouched final holdout; daily five-session outcomes also overlap.

The small feature experiment added RSI-14, ATR-14 and momentum acceleration on identical eligible dates:

| Feature set | Validation Brier | Development-test Brier | Decision |
|---|---:|---:|---|
| Existing seven features | 0.2580 | 0.2519 | Retain |
| Existing + three candidates | 0.2581 | 0.2570 | Do not activate |

The first usable V2 development forecast uses reference session 20 November and a five-session target of 27 November 2026. It is market-only and exploratory. Its outcome is not yet known; there are no completed prospective V2 results to report.

## 3. Verification

- **24 tests passed** in a fresh Python 3.12 virtual environment, including the V1 safeguards and V2 evidence, timing, import, budget, failure, persistence and access tests.
- Fresh installation from the pinned dependency file succeeded; dependency consistency check passed.
- Both empty and populated dashboards executed without application exceptions across viewer/developer pages. Local Streamlit HTTP health returned 200.
- Two identical forecast refreshes returned the same saved record, without duplication.
- Saved model replay matched **415 probabilities exactly** (maximum difference 0.0). The frozen replay is included under `evidence/replay`; it is separate from live app state.
- The test runner emitted one third-party pytest deprecation warning; it did not affect results.
- Windows V1 launch had previously succeeded. These new V2 scripts still require a Windows smoke run on the user's machine.

FinzData/AI request schemas and failure paths were tested with synthetic responses. This does **not** establish live provider access, output quality or coverage. No fabricated AI result is displayed as a real extraction.

## 4. Status of the 12 roadblocks

| ID | Roadblock and effect | V2 response / remaining action |
|---|---|---|
| R01 | Unmapped CL=F contracts/rolls can distort features and outcomes | FinzData contract adapter added and kept separate. Expiry/history/roll policy still unresolved; strict evaluation remains blocked. |
| R02 | Missing scheduled prices can shift the horizon if dropped | Preserve gaps and reject incomplete feature/target windows. Reconcile provider holidays/shortened sessions; 65 gaps remain in this download. |
| R03 | No paid OpenAI budget prevents the original text automation | Free-provider adapters and two-model benchmark/review workflow implemented. Add current keys locally and audit real outputs. |
| R04 | Revised EIA/FRED history can leak information | First-seen capture, backward joins, bounded carry-forward and audited archive import implemented. Full historical reconstruction remains necessary. |
| R05 | EIA encoding/layout differences omit or break fields | Encoding fallback retained; require both inventory and production rows. Live sample and regression tests passed. |
| R06 | Incomplete daily bars can corrupt inputs | Conservative completed-date cutoff retained; final/completion checks added to FinzData. True exchange timing still needs verification. |
| R07 | Zero/negative crude prices break log returns | Dollar-based features retained; percentage display guarded. Regression tests passed. |
| R08 | RSS timezone/staleness problems undermine news timing | Preserve raw publication labels and review flags; use conservative source availability and recent-document window. No historical text model claimed. |
| R09 | Navigation mixed into article text contaminates extraction | Article-container extraction required; no whole-page fallback. Source quote/numeric checks added; manual audit remains necessary. |
| R10 | Market performance does not beat the baseline convincingly | Report actual metrics; extra indicators rejected on validation. Need better verified inputs and a fresh final evaluation. |
| R11 | Several versions on one date inflate apparent sample size | Immutable session/version records, distinct-session counts and first eligible forward-record rule added. Multiple versions remain development records. |
| R12 | V2 Windows installation is not yet verified | Provide checked PowerShell setup, explicit Python-path option, pinned dependencies and instructions. Fresh Linux install passed; user Windows run pending. |

## 5. What must happen next

1. Run the package in a new Windows folder, configure current FinzData/Groq keys privately and smoke-test the dashboard. OpenRouter is optional. Never commit the real `.env`.
2. Confirm FinzData's returned contract coverage, final-bar semantics and expiry/session information. Keep its chart separate while these checks remain unresolved.
3. Run `benchmark-ai`; manually review the same reports under both models. Record schema/quote failures, factual support, oil relevance, interpretation quality and real service limits. A valid JSON response is not a quality result.
4. Reconstruct/import release-timed EIA and macro history before activating their numerical models. Today's values must not be backdated. A short free price window is insufficient for this training.
5. Evaluate all available components on matched dates; reserve fresh data for the final assessment. Consider weight selection/calibration only once the component models and history are usable.

Magnitude, event-similarity analysis, more markets, public accounts/Google sign-in, advanced settings management and paid integrations remain later work. No paid upgrade has been assumed or enabled.

## 6. Evidence and reproducibility

`reports/validation/` contains the actual collection, quality, training, feature-comparison, readiness, replay, runtime and test records. `evidence/replay/` contains the compact frozen market experiment used for the reported replay. Fresh downloads may change source revisions and the rolling date window, so fresh training need not reproduce these particular headline metrics.

`START_HERE.md` supplies setup and commands. `docs/VERIFIED_HISTORY.md` defines the contextual import contract. `docs/V2_DESIGN.md` states the data, forecast, AI and access boundaries. Historical V1 notes remain in `docs/v1/`.
