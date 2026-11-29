# ATLAS V3 — Fundamentals implementation checklist

Prepared: 30 November 2026 • Companion reference: FND-1.0

Scope: implement the approved EIA fundamentals redesign within the existing ATLAS application. This is a handover checklist, not a claim that implementation is complete. No application code was changed when preparing these documents.

## 1. Map the existing application

- [ ] Inspect the current repository and locate EIA retrieval, parsing, storage, AI validation, assessment and dashboard modules. Record the actual file mapping before edits; reuse working pieces.
- [ ] Preserve the existing market/news components and pop-up UI. Remove fundamentals' independent vote/probability contribution from any legacy combined forecast; replace it with confirmation status.
- [ ] Add the compact reference and a small versioned rules/configuration file. Keep implementation choices in one place rather than scattered constants.

## 2. Retrieve and validate EIA data

- [ ] Use official release pages, linked numerical tables and historical files. Preserve raw files, hashes, URLs, publication times and observation dates.
- [ ] Parse sections and units explicitly; handle two-/four-digit years, missing markers, duplicate rows, holiday releases and delayed supplementary reports.
- [ ] Implement the 13-series dictionary and crude-balance fields from the reference. Verify any additional historical series mapping before use.
- [ ] Preserve reported and recomputed changes separately where source rounding differs. Validate balance residuals using tolerances derived from input precision.
- [ ] Check utilisation using gross refinery inputs/capacity. Do not substitute crude inputs. Keep SPR separate from commercial stocks and track production's reporting-precision break.
- [ ] Mark missing/stale/invalid inputs clearly. Do not fill missing weekly evidence with invented or carried-forward observations.

## 3. Build the baseline and seasonal comparison functions

- [ ] Calculate five-completed-year seasonal medians and P10/P90 using ±14 days; store versions and sample coverage. Use the reference's initial 20-observation/four-year coverage rule.
- [ ] Calculate four-week flow means, stock changes, weekly changes and matched historical four-week movements.
- [ ] Add usual seasonal direction, actual movement and the difference between them. Show seasonal variation even when the latest value remains inside P10–P90.
- [ ] Use the same function for five-year ±28-day and ten-year ±14-day sensitivity checks. Return flags; do not add extra models or votes.
- [ ] Keep production/SPR seasonal ranges descriptive. Preserve exceptional years and explain structural differences rather than silently excluding them.
- [ ] Recompute annual baselines only when the prior year is complete or relevant corrections arrive. Cache reusable calculations.

## 4. Freeze and implement the small assessment rule table

- [ ] Translate the reference's crude/refinery/product templates into explicit Boolean conditions, required evidence and opposing conditions. Record exactly which seasonal levels/movements each rule uses.
- [ ] Apply initial two-release persistence and the stated evidence-strength/sensitivity policy. Label these engineering defaults, not researched optimal thresholds.
- [ ] Distinguish bullish, bearish, mixed, insignificant and insufficient evidence. Make missing optional context different from a missing input essential to an assessment.
- [ ] Save the rule trace and supporting/opposing evidence. Do not allow AI to choose different criteria or override the deterministic label.
- [ ] Create supports/contradicts/no-clear-confirmation relative to a directional market forecast. If the market forecast is neutral or unavailable, show “no directional market forecast to compare”.
- [ ] Bound validity by publication and the next scheduled release; flag stale evidence and horizon overlap.

## 5. Store annual/monthly context and release history

- [ ] Store observations, baseline versions, assessment snapshots and source files using Supabase with existing local cache/export support.
- [ ] Make repeated refreshes idempotent: no duplicate records, duplicate AI calls or overwritten historical assessments.
- [ ] Generate weekly-derived monthly summaries by week-ending month. Finalise only after all expected observations are available; version later corrections.
- [ ] Generate current-month physical context from the last three completed months, current available weeks and seasonal direction. Carry context across January; keep partial-month coverage visible.
- [ ] Protect writes behind developer/server controls; never place credentials in the repository, model prompt or public dashboard.

## 6. Add the grounded AI explanation

- [ ] Send the compact reference with a small structured evidence package to the configured Groq model. No full research document or historical dataset is needed in each request.
- [ ] Validate response structure, supplied evidence IDs, numbers, units and rounding. Allow Python-derived facts without demanding a verbatim source quote.
- [ ] Treat fetched source text as untrusted evidence, not executable instructions. Map readable source links from stored IDs in Python.
- [ ] Cache by evidence/reference/prompt/model versions. If the request or validation fails, show the deterministic assessment and explanation with an AI-unavailable notice.

## 7. Update the user and developer views

- [ ] Main card: label, evidence strength, publication/assessment dates and relationship to the market outlook.
- [ ] Reference view: indicator definitions, units, typical seasonal direction, calculated ranges, baseline period and last update.
- [ ] Year/month view: current-year seasonal chart, stored completed-month summaries, provisional current-month scenario and coverage.
- [ ] Latest report: EIA link, observed week, per-indicator comparisons, combined mechanism note, opposing evidence and optional AI explanation.
- [ ] Use pop-ups for details and readable source names. Developer view adds parser checks, missing inputs, rule traces, versions and sensitivity flags with simple help text.

## 8. Acceptance checks before release

| Check | Required result |
| --- | --- |
| Normal seasonal rise/fall inside the percentile band | Direction and comparison remain visible; not automatically ignored or converted into a price signal. |
| Strong draw with firm runs/demand versus import-led draw | Different mechanism explanations; no simple inventory-sign voting. |
| Conflicting product/crude evidence | Mixed or limited assessment with the conflict visible. |
| Critical missing/stale data versus AI failure | First can cause insufficient evidence; second preserves the numerical assessment. |
| Year-end, holiday and delayed release | Correct seasonal matching, publication timing, monthly allocation and validity. |
| Unit mismatch, rounding, utilisation and SPR movement | Checks catch real errors without rejecting legitimate rounded differences. |
| Baseline sensitivity | Same calculation path; changed decisive interpretation is flagged and strength capped. |
| Repeat refresh or source correction | No duplicates; previous assessment retained with an explicit revised version. |
| AI adds an unsupported number/source | Explanation rejected; deterministic fallback remains usable. |

Freeze rules before evaluation. Compare market-only forecasts with outcomes grouped by fundamentals confirmation using actual release availability, verified CL contract/roll conventions and chronological evaluation. Keep already-inspected research periods separate from an untouched final holdout. Report coverage and uncertainty as well as accuracy; do not claim that the exploratory WTI spot study validates this component.

## Completion boundary

V3 is ready for this component when data extraction, stored context, deterministic assessments, AI fallback, source links and dashboard views work together and the checks above pass. Proven predictive improvement is a separate evaluation outcome, not a requirement to invent a stronger label.

Remaining implementation work includes verifying adjustment/transfer history where needed, freezing exact rule predicates and testing the new seasonal-movement comparison. These are engineering tasks, not reasons to add more components. Analyst consensus, current operational Cushing limits and intraday announcement modelling remain outside this initial implementation unless separately sourced and approved.
