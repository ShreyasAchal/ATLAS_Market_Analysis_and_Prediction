# Historical reconciliation implemented

This supersedes the blanket historical-verification blocker in DATA_READINESS_AUDIT.md. It does not certify reconstructed history as exchange-verified.

## Commands

After extracting the private CL checkpoint into the project root, run:

```powershell
.\.venv\Scripts\python.exe -m atlas.v3.cli reconcile-market
.\.venv\Scripts\python.exe -m atlas.v3.cli build-market
```

`reconcile-market` uses the raw archive, the provider roll/expiry snapshot, and the officially retrieved current registers. It writes production historical registers and a private exception report. No model is trained by either command.

## Acceptance policy

- Historical sessions use the pinned CL calendar, cross-checked against observed provider dates and an equity-market business-day calendar. A date absent from every contract and also a known equity holiday is treated as a non-observation date. This is a provider-daily-data convention reconciliation, not a verified historical Globex schedule.
- Missing regular sessions remain in the sequence. Features restart their 60-observation warm-up and targets cannot bridge those gaps.
- Six historical equity closures with CL bars are conservatively quarantined. CME may legitimately trade when equities are closed; these are uncertain mappings, not proof of bad prices. The bars are retained in raw storage and not merged or shifted.
- Expiries are computed from CME chapter 200's termination rule using a NYSE business-day proxy. They are accepted for historical research only when the provider's expiry agrees. The proxy is not claimed to be the official CME business calendar. Listing-time holiday exceptions can explain disagreements.
- CLZ11 and CLZ12 disagree and remain quarantined. Neither active-contract selection nor next-contract comparison may silently skip an unresolved contract. Selection can resume after the unresolved interval has passed.
- Official CME sessions and last-trade dates override reconstructed entries in their coverage. Live forecast generation uses only the separate `*.verified-current.csv` files; historical acceptance cannot weaken that gate.
- Preliminary bars remain excluded. Negative prices remain valid. No synthetic OHLC values, interpolation or continuous-series substitutes are introduced.

## Provenance and limitations

`data/v3/reconciliation.json` includes the input archive SHA-256, calendar library version, statuses, assumptions and exceptions. `market_quality.json` records rejected bars and excluded origins. Current official timestamps use America/Chicago converted to UTC. Historical close timestamps are library-derived and cannot authorise live publication.

This is a latest-vintage retrospective dataset. Its quality controls do not establish real-time historical availability or forecast accuracy. Calendar decisions are independent of prices, model performance and evaluation outcomes.

## Executed result

```json
{
  "eligible_origins": 4323,
  "matured_labels": 4308,
  "excluded_origins": 432,
  "rejected_rows": 389,
  "first": "2008-03-28",
  "last": "2026-11-24",
  "excluded_reasons": {
    "Missing features or warm-up": 342,
    "Unresolved expiry: CLZ11": 47,
    "Unresolved expiry: CLZ12": 43
  },
  "checks": [
    "unique origins",
    "finite features",
    "all labelled targets exactly three accepted sessions ahead",
    "quarantined contracts absent"
  ],
  "yearly_rows": {
    "2008": 135,
    "2009": 193,
    "2010": 252,
    "2011": 205,
    "2012": 177,
    "2013": 235,
    "2014": 252,
    "2015": 252,
    "2016": 252,
    "2017": 251,
    "2018": 234,
    "2019": 210,
    "2020": 253,
    "2021": 252,
    "2022": 251,
    "2023": 250,
    "2024": 252,
    "2025": 191,
    "2026": 226
  },
  "training_started": false
}
```

49 targeted tests passed, including historical/live gate separation, expiry disagreement blocking, and the far-future expiry safeguard regression. No model fitting on this archive or deployment has occurred.
