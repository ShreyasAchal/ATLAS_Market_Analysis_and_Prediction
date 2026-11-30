# Weekly indications and recent-data readiness

The Tentative forecast popup beside Assessment limitations is a deterministic,
descriptive view. It is visible even when seasonal significance or overall evidence
is insufficient. It never modifies the main assessment or market probabilities.

Groups: (1) national crude storage and nested Cushing stocks; (2) production,
imports and exports, using change in production + imports − exports as a partial
domestic availability measure; (3) refinery crude inputs and corroborating
utilisation; (4) gasoline stocks and products supplied; (5) distillate stocks and
products supplied; (6) overlapping total products supplied and SPR as context only.
Missing/nonfinite inputs produce Unclear. Opposing pressure signs produce Mixed.
Zero changes produce Little change. These are conditional signs, not magnitude
weights, statistical significance tests, independent votes or causal findings.
Seasonal levels, observation date and EIA series links remain visible.

For the supplied November 20 observations the readings are Mixed / Bearish /
Bullish / Bearish / Mixed / Context only. This does not override the official
insignificant assessment. Products supplied is a consumption proxy, not measured
retail demand; rising demand ordinarily supports prices all else equal.

## Market investigation — November 30, 2026

A fresh authenticated FinzData MCP query for CLF27, Nov 23–27, returned:

| Session | Close | Volume | Open interest | Provider status |
|---|---:|---:|---:|---|
| Nov 23 | 80.17 | 252638 | 269838 | final |
| Nov 24 | 82.05 | 228554 | 272346 | final |
| Nov 25 | 83.68 | 264729 | 267791 | preliminary |
| Nov 27 | 83.08 | 254754 | absent | preliminary |

Response metadata: snapshot v2026-11-27, cached=false. This tests the connected
provider account, not the app's private REST credential. It confirms a provider
finality issue, but does not establish why Nov 25 remains preliminary or whether
all contracts have the same issue. Nov 25 already has open interest: missing OI
alone cannot explain both flags. OI is not a feature in the approved model; volume
is used for both selection and features, so a whole-bar finality flag still matters.

FinzData's official client describes preliminary newest-session volume/OI pending
exchange publication. CME's current Daily Bulletin page describes final publication
around 10:00 CT on the following business day (11:00 New York in November).
The existing next-day 08:00 New York check is only an earliest attempt; it does not
certify finality. Provider flags remain authoritative in the current pipeline.
Weekends and exchange holidays are not ordinary publication days. Timing may
explain some delay, but a precise vendor delay or SLA is not verified.

Immediate path: keep the overlapping update (already re-fetches 14 days), retry
after exchange final publication plus vendor ingestion, then Generate forecast.
New waiting diagnostics show required session, latest raw/feature date, provider
status counts and recorded selection/warm-up exclusion reasons. Missing recent
bars may also interrupt the existing 60-session feature warm-up. Do not invent
bars or change flags to fix this. No model retraining is involved.

If still preliminary, ask FinzData support (message prepared, not sent):
"CLF27 Nov 25 and Nov 27 remain preliminary in a fresh Nov 30 query (snapshot
v2026-11-27). Nov 25 has OI 267791; Nov 27 OI is absent. When are historical bars
finalised/revised, does status certify OHLC and volume or only OI, what exchange
session and close definition are used, and does my Futures Complete purchase
include ongoing daily updates? Please also confirm companion CL contracts."

## Backup-source decision

Do not splice a Yahoo CL=F front-contract quote or EIA spot price into the
same-contract model. The primary needs contract-specific OHLCV, matching sessions
and multiple nearby contracts for curve features, not just a latest close.

Barchart getHistory is a plausible contract-level OHLCV backup and documents a
contract-volume option. Databento provides futures instruments and OHLCV, but its
daily bars use UTC boundaries; session-aligned bars require finer aggregation.
Neither has been authenticated or overlap-validated in this project. No paid
service was purchased or fallback enabled. Before integrating either, compare
overlapping contracts/dates, close semantics, OHLCV differences, holiday sessions,
roll decisions and model output stability. If materially different, use a coherent
provider dataset and re-evaluate rather than silently patching recent closes.
CME public reports are a reference for checking dates/status/settlements, not proof
that their settlement or Last field equals FinzData's supplied close.

## UI correction

Preview preference now persists independently of the temporary widget key when
navigating pages. With ATLAS_RESEARCH_SNAPSHOT=0 the unnecessary toggle is hidden
and the UI states that saved cloud data is already enabled.

## Sources

- https://www.eia.gov/TodayinEnergy/detail.php?id=63184 — products supplied definition.
- https://docs.rs/finzdata/latest/finzdata/ — official client FuturesDay status.
- https://finzdata.com/docs — provider REST interfaces.
- https://www.cmegroup.com/market-data/daily-bulletin.html — publication schedule.
- https://www.cmegroup.com/trading/about-settlements.html — field distinctions.
- https://www.barchart.com/ondemand/api/getHistory — contract volume and history API.
- https://databento.com/docs/schemas/ohlcv — UTC daily aggregation.
