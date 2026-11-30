# Fundamentals AI commentary — approved change, 30 November 2026

This amendment supersedes the compact reference's requirement that Groq must agree with the Python fundamentals label. It changes commentary handling, not the deterministic assessment, seasonal calculations, evidence strength or market forecast.

## Behaviour

- Python remains the owner of the official fundamentals assessment. AI output is stored under a separate `ai` record and never feeds the market model or context-comparison label.
- Groq may offer a conditional alternative interpretation. A valid alternative is visibly labelled if it differs from Python. The disagreement is not itself a validation failure.
- Standard method notation (4-week, 5-year, P10–P90), short/long wording and list-length preferences do not reject an entire response.
- Each commentary point needs supplied evidence IDs. A point with missing/unknown references is withheld from normal display; remaining usable points are kept.
- Measured values are inserted by Python using verified field placeholders, such as `{{crude.value}}`. Python supplies the indicator name, field name, stored value and unit. This prevents the AI from inventing the substituted number. Unbound numerical claims and invalid/unavailable field references cause only the affected point to be withheld.
- Unchecked text is retained in local developer diagnostics with its reason. Normal users see warnings and the accepted portion, not unsupported claims.
- If the summary is withheld, its alternative direction label is also withheld. If no usable points remain, or the API/schema fails, show commentary unavailable while retaining Python's result.
- Source IDs and correct numeric substitutions do not prove that all qualitative assertions are true. The interface explicitly marks the commentary as not independently fact-checked. Spelled-out invented facts, causal overstatement and relevance still need human review.

## Status and tests

`accepted`: usable commentary with no detected issues.
`accepted_with_warnings`: usable commentary with presentation warnings or withheld points.
`unavailable`: no displayable points / no configured provider / no evidence.
`rejected`: API, JSON or structural response failure.

Prompt/cache version is `3.0-commentary-3`, preventing reuse of an old strict explanation as if it followed this policy. Existing news analysis is unchanged; this adjustment addresses the fundamentals explanation failure.

Tests cover partial retention, unknown citations, unchanged Python labels, labelled disagreement, deterministic numeric insertion including percentage-point units, all-points-unavailable handling, schema requirements, API failure fallback and user-facing rendering. Live Groq behaviour must be checked on the user's configured environment; no local key was supplied to this execution environment.

## Follow-up from the first live commentary review

Version `3.0-commentary-4` normalises Unicode hyphens for notation checks and recognises ordinal percentiles and explicitly labelled historical percentile bands. Approved, fixed methodology caveats can be returned without an EIA citation and are labelled as ATLAS methodology notes. This is not a blanket exemption for uncited factual claims.

The observed live response incorrectly called `crude.value` and `utilisation.value` medians and claimed a largest observed SPR decline without a calculated ranking. Targeted checks now withhold these patterns and the prompt explicitly distinguishes current observations from seasonal medians. General semantic correctness is still not guaranteed by automated reference checking.
