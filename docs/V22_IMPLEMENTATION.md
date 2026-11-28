# ATLAS V2.2 — implementation record

Prepared 23 November 2026 (India). This is an implementation upgrade, not evidence of improved forecasting accuracy.

## 1. Retained functionality

The three-component dashboard, daily five-session target, dark layout, popup explanations, user/developer separation, readable source links, Yahoo history, separate optional FinzData feed, chronological market evaluation, short-feature fallback and immutable history remain.

Historical CL=F contract/roll mapping is unresolved. The model uses the provider close series; the app does not claim exchange-settlement equivalence or interpolate missing prices.

## 2. Observed failures and implemented changes

| V2.1 issue | V2.2 change |
|---|---|
| One unsupported number rejected the full response | AI selects supplied passage IDs; Python supplies text and numbers. Signals are validated individually. |
| Generated quotation did not match a news summary | AI no longer generates quotations. A valid ID retrieves the original passage. |
| Useful signals disappeared with a rejected response | One repair uses surviving evidence. If it fails, valid individual AI impacts can form a conservative partial-signal output. Rejected overall probability/narrative are discarded. |
| Collected sources existed but missing macro output looked neutral | `Awaiting evidence` is distinct from balanced evidence / `No clear direction`. |
| Equal votes did not interpret interactions | A third AI call synthesizes accepted evidence from every usable component. Missing component citations trigger repair/fallback. |
| No probability-like output | Estimated P(higher), explicit statistical/subjective/rule labels and separate evidence quality. |
| Broad discovery was inconsistent | Fixed source pool; GDELT discovery removed from the current flow. |
| Generic market explanation | Actual standardized-feature log-odds contributions and intercept are saved, with major influences explained. |
| Optional FinzData malformed response could stop processing | Empty/non-list bar responses are handled as optional-provider failures. |

## 3. Data and sources

| Component | Inputs |
|---|---|
| Market | Yahoo CL=F daily history; separately trained short-feature fallback. FinzData remains a separate contract view/cross-check where a matching identity/date can be verified. |
| Fundamentals | Up to three recent EIA weekly releases, their summaries and inventory/production tables. Python calculates weekly changes. |
| Macro & news | FRED broad dollar and two-year Treasury series, recent relevant Federal Reserve releases, OilPrice RSS and optional CNBC energy RSS. |

Recency gates: EIA within thirty-five days, numerical macro observations/documents within fourteen days, news within seven days. Retrieval and reported publication must precede the saved shared cutoff. Unknown publication times remain labelled. Macro history is current-vintage data, not reconstructed historical releases.

Deduplication checks URLs while removing tracking parameters, identical text and near-identical news titles. Data-selection parameters remain intact, preventing the dollar and yield series from being incorrectly merged. EIA weekly-inventory news is removed from macro to reduce overlap. EIA tables/summaries share a release group. Different descriptions of one event can still survive; synthesis is instructed to avoid double-counting. This is not perfect semantic deduplication.

Release checks found six EIA documents and three eligible OilPrice RSS summaries. Full OilPrice article-body extraction failed in those checks; summaries remain labelled and downweighted. CNBC returned HTTP 403. Successful EIA/OilPrice reads were reproduced from recent cached responses; not every check was a fresh network download. No access restriction was bypassed. Both numerical FRED series remain after correcting query-aware deduplication.

## 4. AI assessment and repair

Each component receives bounded passages, source URLs/timestamps and the same forecast reference/cutoff. Documents are treated as untrusted data. The model selects passage IDs, interpreted impact and causal channel, then provides a conditional explanation, counterarguments, invalidation and subjective probability.

Validation checks passage existence, repeated selections, schema, probability increments and numerical narrative. Source numbers/quotations are attached in Python. A bad signal does not remove other signals. One repair per role is allowed under a shared daily request budget: normally three calls for a complete run, at most six with all repairs. HTTP failures do not silently switch to paid models.

Repeated source metadata is compacted in the API packet, and completion length is capped. When response headers report insufficient remaining token capacity, the next call waits for the reported reset, up to one minute; longer resets require a later retry. Token usage is retained when reported. These controls follow [Groq's rate-limit documentation](https://console.groq.com/docs/rate-limits); actual account limits may differ. Strict JSON schemas follow the [structured-output interface](https://console.groq.com/docs/structured-outputs). Neither interface guarantees correct financial reasoning.

If repair fails, the original overall estimate is discarded. Valid individual impacts may produce a labelled `AI partial signals` estimate. If none survive, available numeric rules can supply a fallback; otherwise the component is unavailable. Failed synthesis falls back to the deterministic quality-weighted estimate.

These checks establish traceable source selection, **not** correct interpretation, causation, news relevance or whether an event is already priced in. Manual review remains necessary.

## 5. Probability and weighting policy

The target is a higher close after five scheduled sessions relative to the saved reference close. The alternative is not higher, including unchanged. Fifty percent means no directional preference; it does not predict a flat price.

| Output | Policy |
|---|---|
| Market | Existing uncalibrated logistic probability. Fixed quality weight 0.50 because baseline advantage and contract mapping remain unresolved. |
| AI components | Subjective raw P(higher) from 20% to 80%, in five-point steps. Displayed estimate = round to five points of `0.5 + q × (raw_p − 0.5)`. |
| Quality `q` | Start 0.75; subtract `0.20 × summary-only source share`, 0.15 for macro evidence from one publisher, and 0.10 for older selected evidence within the allowed window. Floor 0.25. Hand-chosen heuristics, not measured reliability. |
| Partial AI | Derive raw estimate from valid individual impacts around 50%, at most ten points away. Quality capped at 0.40, then shrink/round. Rejected overall reasoning is not retained. |
| Numeric rules | Upward/not-higher/no-preference map to 55%/45%/50%, quality weight 0.25. Illustrative mapping, not fitted probabilities. Missing input produces no percentage. |
| AI synthesis | Uses component methods, accepted evidence, estimates and quality. Same shrinkage; quality also capped by summed available component weights divided by three, reducing confidence with missing coverage. |
| Weighted baseline | Average available estimates using their quality weights, then round to five points. Weights are not learned from performance. |
| Equal-vote baseline | Original +1/0/−1 direction average; exclude unavailable components. No probability is assigned. |

Displayed estimates are the values saved for forward probability scoring. Directions use the displayed 45%/55% bands. Related sources/shared models remain correlated; quality weighting does not create independence or prove accuracy.

## 6. Dashboard and reproducibility

User mode contains charts, component/combined outlooks, rough percentages, methods, evidence quality and source-linked popup explanations. Developer mode contains raw diagnostics, feature tables, evaluation, configuration and history, with `?` explanations and a thirty-minute local session. A combined popup compares active synthesis with both baselines.

`python -m atlas.cli ai-status` reports key presence, daily request count and saved methods without exposing keys. Key presence alone is not a successful API test. Validation/repair records remain private in developer mode.

V2.2 uses separate SQLite namespaces. It retains inputs, selected passages, model/provider, prompt, responses, settings, source checks and forecast timing. Migration preserves earlier records. Changed inputs/methods create new immutable results. Updating never retrains the market model.

## 7. Evaluation

Forward scoring requires all six scheduled closes from reference through target. It records component/combined binary correctness, abstention coverage, equal-vote correctness and Brier errors for component/combined/weighted probabilities. Unchanged correctly belongs to not-higher. A primary observation is the first run for a reference date produced before the first target session opens. Repeated versions are not independent samples; late/intraday runs are labelled and excluded from full forward primary selection.

Existing market test accuracy was about 52.4%, versus 51.9% for its baseline, and balanced accuracy about 50.7%. That does not establish a convincing edge and says nothing about AI-component accuracy. No completed V2.2 primary forward outcomes or live-key AI accuracy results are claimed. Future comparisons should use matched dates and non-overlapping horizons where possible.

## 8. Verification and remaining work

Release checks cover partial validation, bounded repair, invalid-ID rejection, budgets/cache, synthesis coverage, source deduplication, scoring, contribution reconstruction, popup rendering, viewer/developer boundaries, optional FinzData failure and non-overwriting migration. The final actual test count is in `reports/validation22/`.

**AI calls were tested with simulated provider responses.** Private live keys were unavailable here; real Groq/OpenRouter behavior must be checked on the user's machine. Cached real-data runs exercised collection and numerical fallbacks. Streamlit AppTest exercised navigation/dialogs; no visual browser screenshot or Windows-native execution is claimed.

| Remaining issue | Next action |
|---|---|
| Live AI behavior and quotas | Run update with local keys, then `ai-status`; inspect method, passage and explanation before presenting. |
| Summary-only news / unavailable publisher | Keep labels and lower quality. Review accessible alternatives before adding them. |
| Source-linked reasoning can still be wrong | Review evidence manually; retain unsuccessful outputs for comparison. |
| Rough percentages | Present as exploratory; collect forward Brier/calibration evidence. |
| Weak market-model performance | Keep baseline comparison; do not claim synthesis repairs the statistical model. |
| Contract continuity / FinzData entitlement | Keep feeds separate until contract/date mapping and provider access are verified. |
| Free quotas | Cache, bound requests and show explicit fallbacks. |
| Local-only authentication | Suitable for a local course demo; public multiuser hosting is outside this release. |

## 9. Suggested submission wording

“ATLAS V2.2 combines a statistical market model with source-linked AI assessments of crude-oil fundamentals and macro/news context. It provides an experimental five-session directional outlook, rough probabilities, supporting evidence and explicit fallback states. The interface and evaluation workflow are implemented; reliable predictive advantage and probability calibration have not yet been established.”
