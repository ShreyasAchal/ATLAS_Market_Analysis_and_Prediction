# V2 design and boundaries

```mermaid
flowchart TD
    A[Yahoo daily prices] --> B[Session and price checks]
    B --> C[Market model]
    B --> D[Shared five-session outcome]
    E[EIA and FRED releases] --> F[Availability-aware evidence store]
    G[Official report text] --> H[Bounded AI extraction]
    H --> F
    F --> I[Quoted dashboard assessments]
    F --> J[Verified numerical history]
    D --> K[Independent factor training]
    J --> K
    C --> L[Available numerical estimates]
    K --> L
    L --> M[Immutable forecast and version]
    N[FinzData contracts] --> O[Separate contract chart]
```

## Forecast rules

Target: Yahoo's unadjusted `CL=F` close higher after **five scheduled CL sessions**. Unchanged belongs to not higher. Calendar: `CMEGlobex_CL`; missing scheduled rows stay missing. End of the labelled New York day plus 30 minutes is a conservative completion convention, not verified settlement timing.

Real nonpositive prices are retained; dollar-based features avoid invalid logarithms. Percent change is suppressed for nonpositive previous closes or negative current closes. Training preprocessing fits only on training rows. Five-session labels crossing a split boundary are purged.

All numerical components must share reference, cutoff, target session, horizon and price definition. Available components receive equal weights, with reduced configurations labelled. AI assessments are excluded. Contributions are model arithmetic, not causal impacts.

Display bands: at least 55% P(higher) is Bullish; at most 45% is Low upward probability; otherwise Inconclusive. Evaluation retains its fixed 50% classification threshold. These labels are not calibrated confidence claims. No magnitude or exact price path is supplied.

## AI and evidence

Text is untrusted input, with no tool/browsing authority. A strict schema allows at most eight events, source quotes, interpretations and uncertainty. Python checks quoted evidence and factual numbers. These checks cannot establish paraphrase fidelity, economic reasoning, complete context or universal prompt-injection resistance; manual audit remains necessary.

The primary pilot is Groq GPT-OSS 120B; 20B is the comparator. OpenRouter requires a compatible fixed `:free` model. No automatic paid fallback or model substitution occurs. Defaults: three documents, 10,000 characters each, 12 attempts per UTC day across providers. HTTP failures consume the local budget; cache hits do not. Free service availability may change.

Document identity uses URL and content; extraction identity also includes model, prompt and schema. Raw responses remain local. Exact duplicates are cached; semantic event clustering/conflict resolution are deferred. Source availability and AI generation time remain separate. Current evidence may be newer than a saved forecast, and is labelled accordingly.

## FinzData

Requests daily, unadjusted, non-continuous CL contracts over a 29-day lookback; this is a request window, not guaranteed free coverage. Validation checks contract IDs, schema, duplicates, finite OHLCV, price consistency, nonnegative volume, final flags and completed sessions. Missing sessions become chart gaps. Paginated/unknown responses fail closed.

Expiry, exchange timing, most-active selection and historical rolls remain unresolved. Open interest is retained when supplied but not trained on. Users select a contract for display; these bars are never spliced into Yahoo training or labelled as the same forecast series.

## History and access

SQLite retains immutable evidence, versions, forecasts and observed outcomes. Version snapshots include settings, market configuration, model IDs/splits, environment and code/app hashes; never credentials. Forecasts record exact inputs, sources, weights and generation time. Repeating a session/version returns its saved forecast; a new version creates a distinct development record.

The first forecast saved for a reference session/price definition is designated for forward evaluation only if generated before the first target session opens. Later versions do not replace it. This rule does not resolve underlying contract-data limitations. Count unique sessions separately from versions.

Outcomes require six valid scheduled closes from reference through target. Pending and missing-price exclusions differ. First observed outcomes retain their source hash and are not rewritten by later provider revisions.

Viewer mode permits market/component views and safe version details. Developer mode permits refresh/AI, evaluations, source logs and history. Protected actions check the role server-side. Passwords use salted PBKDF2-SHA256; sessions expire in 30 minutes. Localhost binding, one shared password and a session-local retry delay are local demo controls, not public multiuser security. Configuration editing and training remain explicit CLI/file actions.

## Deferred

Verified historical archives and roll mapping; live AI quality audit; complete three-factor evaluation; calibration/weight selection; magnitude; event similarity; additional markets; public accounts/Google login/hosting; advanced settings editor; paid services. These are not claimed complete by this release.
