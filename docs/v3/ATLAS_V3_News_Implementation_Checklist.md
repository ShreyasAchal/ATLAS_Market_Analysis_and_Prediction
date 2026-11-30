# ATLAS V3 News Component Implementation Checklist

Prepared 30 November 2026 IST. Scope: changes to the existing ATLAS application, not a replacement build. Companion: `ATLAS_V3_News_Reference_Pack.zip`. This is an implementation specification; unchecked items have not been implemented or validated.

## 1. Preserve the approved design

- [ ] Inspect the current GitHub branch and map existing news retrieval, AI validation, persistence, authentication and dashboard modules. Reuse working modules; record actual file names before editing.
- [ ] Develop on a V3 branch with a reviewable diff, documented setup and rollback path. Keep credentials in environment/deployment secrets, never the repository or context files.
- [ ] Retain three views: annual month-by-month history, current-month watchlist and latest-week news.
- [ ] Remove news voting/weighted aggregation/AI synthesis that changes the market forecast. News supplies an independent contextual check only.
- [ ] Preserve the market model's own horizon/probability. Compare contextual direction only with a named saved forecast and overlapping horizon; do not reconcile horizons by blending probabilities.

## 2. Source register and retrieval

Only OilPrice and EIA are selected. Design selection does not mean a feed is already approved for production automation.

| Source | Address and use | Tested content and dates | Activation and failure rule |
|---|---|---|---|
| OilPrice | `https://oilprice.com/rss/main`; World News listing `https://oilprice.com/Latest-Energy-News/World-News/`. Broad weekly oil developments. | RSS titles, dates, links and descriptions; sampled HTML/NewsArticle JSON-LD bodies extracted. Validate body completeness and article timestamp per item. | Conditional: resolve automated-use permission and test in deployment. On denial stop; on transient failure retry with bounded backoff. Show cached content with timestamp and incomplete-coverage status. |
| EIA Today in Energy | `https://www.eia.gov/rss/todayinenergy.xml`; `https://www.eia.gov/todayinenergy/`. Official analysis and corroboration. | Feed dates/links and sampled article body via `.tie-article`. Preserve date-only precision where time is absent. | Provisionally accepted retrieval; verify in deployment and observe attribution/third-party exceptions. On failure retain stale-labelled cache; never interpret silence as no news. |

- [ ] Store source ID/name, feed/site URL, parser version, intended use, access/permission status, enabled flag, timestamp policy, refresh interval, last attempt/success and failure reason.
- [ ] Keep S&P and OPEC disabled as automated adapters. Their historical research links may remain. S&P's tested general feed was stale and sampled articles restricted; direct OPEC Python retrieval returned HTTP 403.
- [ ] Configure six-hour cached source collection plus a rate-limited developer refresh; polling is a proposed schedule, not a claim of real-time coverage. A deployment needs an actual scheduler independent of dashboard visits.
- [ ] Use request timeouts, conditional requests where supported, bounded retries and provider backoff. Do not bypass access controls or paywalls.
- [ ] Fetch each eligible new/changed article once. Track full-body, excerpt, headline-only or unavailable content; do not infer full articles from structured previews.
- [ ] Filter for WTI/petroleum relevance; reject unrelated copper/rice/general-energy stories unless a clear oil mechanism is supported.
- [ ] Preserve source links, publisher, origin/wire attribution, title, published/modified/fetched times, timezone precision and extraction status. Quarantine ambiguous weekly-boundary dates.
- [ ] Store metadata, original summaries and permitted evidence excerpts, not an unauthorised publisher-content mirror.

## 3. Preprocessing and event grouping

- [ ] Use Monday 00:00 to next Monday 00:00 UTC as a half-open reporting interval. Display the interval, cutoff and local display timezone; mark an ongoing week incomplete.
- [ ] Remove exact duplicates using canonical URLs/GUIDs and content hashes; flag near-duplicates by normalised title, entities, location and action.
- [ ] Create stable parent event IDs with dated updates. Keep meaningful new developments visible; do not repeat background as this week's news.
- [ ] Track syndicated origin and corroborating links. Repeated reporting adds evidence links, never additional votes.
- [ ] Link EIA stories overlapping Fundamentals to the existing report/event, so shared information is not described as independent confirmation.
- [ ] Track missed collection intervals; small feeds cannot reconstruct a missed week automatically.

## 4. Import and protect annual/monthly context

- [ ] Validate and import the companion Markdown/JSON/CSV pack after user review. January–October narratives are completed-month research drafts; November remains provisional.
- [ ] Store annual/monthly narratives, stable event IDs, source references, dates/cutoffs, retrospective flag, review status, author/reviewer and immutable versions.
- [ ] Store the initial monthly watchlist separately: ongoing event, conditional implications, review trigger, active/resolved state and last review time.
- [ ] Use Supabase persistence with schema migrations, backups/export and separate read/write roles. Do not assume a Supabase URL alone provides access.
- [ ] Give the weekly worker read-only access to annual/monthly records and constrained weekly writes. Do not give Groq credentials, SQL tools or administrator privileges. Never use a broad service-role credential to imply read-only enforcement.
- [ ] A weekly item can flag context for human review, but cannot rewrite it. Only the administrator path publishes a new reviewed version.
- [ ] Mark stale monthly context as background; trigger review on major developments and at month-end. A calendar change must not silently approve a month.
- [ ] Keep retrospective summaries out of historical as-of backtests; use timestamped archived versions for any later evaluation.

## 5. Annual price graph and table

- [ ] Import `monthly_wti_2026.csv` and its provenance. Display monthly mean, minimum/maximum daily spot observation, count, date coverage, mean change and first/last price.
- [ ] Show the mean line with a shaded monthly minimum–maximum band. Use a dashed provisional November segment and a visible cutoff label.
- [ ] Label the benchmark **EIA Cushing WTI spot, USD/barrel**. These are not rolled CL futures, intraday highs/lows, forecast intervals or model-training data.
- [ ] Use identical CSV values for table and chart. Recalculate from approved daily observations when administrators upload a month; do not ask Groq to calculate or redraw numerical history.
- [ ] Do not fill missing prices or months. Distinguish ordinary non-reporting days from unresolved gaps; preserve the observation count and exact last date.
- [ ] November is partial through 24 November (17 observations). Its average change compares partial November with full October. January's mean change uses December 2025 as the denominator.
- [ ] Add manual month-end upload/preview/validation/approval controls, with archived prior versions and a regenerate-chart step. Verify low ≤ mean ≤ high, count/date coverage and consistent benchmark before publishing.

## 6. Weekly Groq analysis

- [ ] Test the connection in the configured project environment. No live Groq test has been completed during this research because its key was unavailable here.
- [ ] Send only permitted eligible evidence plus relevant read-only context, fixed instructions and schema. Treat article text as untrusted data, never instructions.
- [ ] Return per article: source IDs, short summary, what changed, price-pressure mechanism, horizon, evidence, uncertainty and **Bullish / Bearish / Mixed / Unclear**.
- [ ] Record `direction_origin`: publisher_explicit or atlas_inference. Explicit publisher outlooks retain attribution and horizon. Mixed means opposing mechanisms; unclear means the direction is not supported.
- [ ] Validate schema, source IDs, dates, quotations and numerical support. Use deterministic numeric normalisation and Python calculations where needed; do not simply disable validation to obtain an output.
- [ ] Cache by source evidence, context, prompt and model versions. Reanalyse changed evidence only; record model/provider, run time, rejection reason and accepted output.
- [ ] If AI fails, retain links and supported factual excerpts, labelled **Interpretation unavailable**. Do not invent a directional fallback or use “unclear” to hide a failed run.
- [ ] Summarise distinct events collectively, with competing mechanisms. Do not average article sentiment or count bullish/bearish headlines.
- [ ] Compare the independent weekly assessment with the saved market forecast in Python. Display **Supporting / Opposing / Mixed / Unclear**, plus **Insufficient coverage** and **Not directly comparable** when applicable. Keep the monthly comparison separate.

## 7. User and developer dashboard

- [ ] Annual view: month selector, up to three event summaries, readable source links, retrospective interpretation, monthly table and shaded range chart.
- [ ] Monthly view: active watchlist, implications, triggers, overall contextual label and last-reviewed/stale status.
- [ ] Weekly view: source/date, new development, summary, short mechanism and coloured article tag: green Bullish; red Bearish; amber Mixed; grey Unclear. Always include text, not colour alone.
- [ ] Preserve supporting/opposing/mixed/unclear for the final contextual summary only. Article direction is price pressure, not agreement with the market forecast.
- [ ] Use clickable pop-ups for reasoning, evidence and explanations; avoid backend IDs and low-level statistics in user mode.
- [ ] Developer mode: source health, cutoffs, content access level, duplicate/event links, AI provider/model, validation failures, collection gaps and context versions. Include simple “?” help.
- [ ] Separate source refresh, weekly analysis and administrator context import controls. Keep annual/monthly edit controls unavailable to the weekly worker.

## 8. Acceptance tests and release

- [ ] Review 12–20 permitted items covering both sources, irrelevant stories, previews, duplicates, opposing mechanisms and ongoing-event updates. Log relevance, grouping, tag agreement and unsupported claims; manually review disagreements.
- [ ] Require no unsupported numerical claims or quotations in accepted pilot output. This does not establish financial forecasting accuracy.
- [ ] Run one complete reporting week to assess collection continuity, missed items, retries and source freshness; save the results.
- [ ] Verify timezone/week boundaries, stale monthly records, date-only ambiguity and meaningful article corrections.
- [ ] Simulate AI outage, source denial, empty feed, stale feed and invalid output. Each must produce an honest state without deleting the last valid record.
- [ ] Attempt annual/monthly modification from the weekly role; deny it at the application/database boundary. Verify administrator updates create new versions.
- [ ] Verify monthly statistics against approved raw data and exact chart/table agreement; ensure November cannot be shown as complete.
- [ ] Confirm no news output changes the market model probability or contributes a separate numerical forecast.
- [ ] Record remaining source-access blockers, test outcomes, configuration and code changes for the project report. Merge and deploy only the reviewed V3 changes.

## Definition of completion

The three views work with traceable sources, useful weekly tags and contextual summaries; annual/monthly history is protected; source and AI failures are visible; the manual month-end update path is reproducible; and accepted sources have working retrieval in deployment. OilPrice permission and Groq validation remain open dependencies, not completed work.
