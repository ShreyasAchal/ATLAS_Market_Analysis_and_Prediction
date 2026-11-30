# V3 implementation checkpoint — 30 November 2026 IST

Status: development in progress. This is not a completed, validated or deployed V3 release.

## Completed in this checkpoint

- Preserved V2.2 at `archive/v2.2-before-v3`; created `v3-development` from main commit `0d9d92a`.
- Added approved references and the complete news context pack to the existing repository.
- Created an isolated Supabase `atlas_v3.records` schema and private bucket. Append-only records support source/data/context/model/forecast versions. Anonymous and ordinary authenticated roles have no access. Weekly worker can append news and diagnostics but cannot edit annual/monthly context. Actual database tests verified those permissions; security advisor returned no findings.
- Added local append-only caching, idempotent inserts, restricted-role Postgres sync and restore with checksums. Initial context, fundamentals and weekly records were imported through the authenticated connector. This validates database storage, not Python runtime credentials or object-store recovery.
- Added 13-series EIA history retrieval with explicit series-ID checks, unit conversion, missing-week handling, seasonal levels and paired four-week seasonal movement, coverage gates, sensitivity checks, monthly summaries and explicit mechanism predicates. Production/SPR are descriptive. Accounting gaps cap strength.
- Retrieved all 13 series successfully. Latest observation returned: 20 November 2026. Historical assessment: insignificant, limited evidence. It is not labelled current because the release window is not verified. This is an engineering result, not a price prediction or validated accuracy claim.
- Added source-limited news collection, URL/title deduplication, publication cutoffs, weekly intervals, EIA article extraction, source health and honest AI-unavailable states. Corrected RFC RSS EST timestamp parsing after a real feed test. One eligible EIA story was collected for the current reporting week. OilPrice is disabled until its documented automated-use permission question is resolved.
- Added schema-checked Groq explanation/weekly-news paths, evidence-ID validation, cache and daily call budgets. No live Groq inference occurred: its key is not configured in this execution environment.
- Added CL daily-bar validation, contract-specific feature calculation, 60-observation warm-up reset after gaps, three-session target, forward volume crossover and expiry safeguard. Negative prices are supported; preliminary bars are excluded.
- Added the logistic/HistGradientBoosting comparison grid, development threshold gates, monthly purged splits, temperature calibration, baseline metrics, moving-block intervals, resumable development, policy freeze and retrospective benchmark commands. Added guarded inference and immutable first issuance with dated waiting states. These paths need validation on the actual full archive; no winner/threshold/performance has been claimed.
- Routed the existing Streamlit entry point to V3, preserving the legacy route for regression checks. Added overview, fundamentals seasonal/monthly views, news annual graph/table/watchlist/weekly tags, developer diagnostics and pop-up explanations. No combined percentage is shown.

## Remaining release gates

| Area | Work remaining | Dependency / consequence |
|---|---|---|
| Runtime credentials | Configure private Groq, FinzData and separate restricted Postgres connection settings; test real requests and sync/restore | Connector access does not automatically provide secrets to Python. Do not put keys in chat or GitHub. |
| Fundamentals | Reconcile release/next-release register; verify adjustments/transfers and accounting; review rule predicates on representative releases; persistent completed-month narrative/current-month scenario | Without these, assessments remain historical/limited where appropriate. Seasonal calculation tests do not establish economic accuracy. |
| News | Resolve OilPrice permission; live Groq pilot/manual review; persistent cross-week event linking and near-duplicate review; approved month-end import UI; source scheduler and week-long continuity run | Historical pack remains review-labelled. Weekly AI has no authority to publish annual/monthly changes. |
| Market data | Retrieve complete CL archive; populate/reconcile official session and expiry registers; audit coverage, revisions, first-final records and provider finality timing | Current small connector sample still has preliminary recent bars. No synthetic calendar/expiry is marked verified. |
| Models | Run development, 2024 policy validation and frozen benchmark; add/report reliability plots, all non-overlapping cohorts, stress/roll slices and 10/40-session block sensitivity; validate inference/outcome scoring | No training or accuracy results yet. Current policy/inference code is development code until these checks pass. |
| Persistent storage | Wire private raw/object upload and recovery; test Python reconnection/outbox concurrency and end-to-end restore; create restricted LOGIN credentials | Bucket creation alone is not persistence of raw files. |
| Dashboard | Finish populated market candles/history/model explanations, completed-month admin approval controls and verified-window context comparisons | Empty/blocked views are visible, not filled with V2 results or invented probabilities. |
| Operations | Incremental ten-session market refresh, actual 08/12/16 NY scheduler, monthly training scheduler, public-safe admin authentication and deployment secrets | No scheduled jobs or deployment configured yet. |

## Tests and limitations

The preserved V2 regression suite initially passed 49 tests with one skip. New V3 tests cover role restrictions/idempotency, baseline year exclusion/year-end wrap, seasonal movement inside a normal level band, missing EIA weeks, negative prices/preliminary exclusion, missing-bar warm-up reset, future-feature leakage, roll ties/expiry buffer, class boundaries, purged targets, calibration support, Brier definition, feed allowlists/duplicates/EST dates, horizon compatibility, AI evidence rejection, context price calculations and Streamlit rendering. Final combined test run: 67 passed, one existing skip. Later additions are recorded in the PR.

All six fundamentals/news subviews were exercised with retrieved EIA data and the supplied context pack, without Streamlit exceptions. Human visual review and live Groq evaluation remain outstanding.

No merge or deployment has occurred. The existing main branch remains V2.2.

## Model-comparison checkpoint

The chronological comparison is recorded in MODEL_COMPARISON.md. This supersedes the earlier statement that no training has occurred once that report is present. Historical reconciliation and exclusions are recorded in RECONCILIATION.md. Deployment, live-data refresh and end-to-end runtime validation remain separate release gates.
