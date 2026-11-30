# V3 data readiness audit — 30 November 2026

**Training has not started. Status: archive downloaded; historical reference reconciliation blocked.**

## Download and checks

CL individual-contract, unadjusted daily bars were retrieved through the authenticated FinzData connection in 114 non-overlapping two-month requests. Every response was checked for truncation and pagination. The initial full-range request was truncated and was not used to assemble the archive.

| Check | Result |
|---|---|
| Coverage | 2 January 2008–27 November 2026 |
| Rows / contracts | 317,689 / 263 |
| Duplicate contract/date pairs | 0 |
| Provider final / preliminary | 317,617 / 72 |
| Preliminary dates | 25 and 27 November 2026; 36 contracts each |
| Missing open interest | 66,266 rows; not a model feature |
| Zero volume | 170,269 rows, including distant contracts; not automatically an error |
| Negative close | One; retained rather than treated as impossible |
| Invalid numeric/OHLC bounds/negative volume | None in this snapshot |
| Rows outside official 2026 trade dates | 0 |

Raw responses, hashes, per-contract coverage, provisional gaps and rollover simulation are in the private data package. Paid price records are not committed to public GitHub. Latest-vintage history is not a point-in-time archive. Revisions/finality across successive days are not yet validated.

## Reference files

- `eia_releases.csv`: nine archived reports, observation weeks 25 September–20 November 2026, release timestamps including daylight-saving changes and October/November holiday delays. Next scheduled release is 2 December 2026, 10:30 Eastern. Future schedule is not proof that publication occurred. Added current-window gating so an old report cannot stay current indefinitely.
- `sessions.verified-current.csv`: 502 trade dates from official CME 2026–2027 event responses. Final close is the latest closed event for the exchange **tradingDate**, not its calendar event date. Original events are retained. This daily register is not a complete intraday open/halt schedule.
- `expiries.verified-current.csv`: 135 contract last-trade dates returned by CME. CLF27 last trades 21 December 2026; CLG27 on 20 January 2027. Use `lastTrade`, not the separate `expirationDate` field (which can denote the delivery month).
- `sessions.candidate.csv`: Python calendar reconstruction from 2008; **not verified**. Thanksgiving exposes a trade-date mismatch. Do not rename to the production register.
- `expiries.candidate.csv`: 228 provider entries, **not exchange verified**. CLF27 absent provider expiry is resolved by the separate current official register; historical entries still require reconciliation.

Official historical session requests for 2008 and 2015 returned dates with zero events. Historical expiry event requests for 22 January 2008 and 20 January 2015 returned empty results. Current expiry requests worked. Empty historical results are an access/coverage limitation, not evidence that those sessions/contracts did not exist.

## Diagnostic rollover and gaps

Using candidate references only, the forward volume/safeguard simulation produced 4,731 decisions, 226 switches and 30 failed dates. This is a provisional engineering diagnostic, not approved model input or a performance result. The 7,808 within-contract missing dates are counted against the candidate calendar: they mix holiday mapping differences, missing observations and potentially sparse contract history. They must not be presented as 7,808 confirmed data defects. Production verification remains closed.

## Remaining blockers and concrete resolution

1. Obtain archived CME trade-date/holiday evidence for 2008–2025, reconcile candidate sessions, and resolve historical expiry records with exchange evidence. Current public endpoints did not supply the tested older records. An official historical export or equivalent dated exchange notices are needed; do not certify a library-generated calendar merely by citing CME's homepage.
2. Re-run the data audit and rollover simulation on that reconciled calendar, investigate active-contract gaps and test reset/warm-up behaviour on the real archive.
3. Repeat recent-bar retrieval after provider finalisation to compare vintages. Keep preliminary bars excluded; no guessed finalisation time or Yahoo replacement of contract prices.
4. Only after those gates pass, build training inputs and start the already-approved development evaluation. Do not silently shorten the agreed history to 2026.

## Reproduction

Run `python scripts/audit_v3_archive.py` with the private connector response package, then `python scripts/build_v3_current_registers.py`. The EIA script is explicitly a reviewed November snapshot builder, not a perpetual scheduler. The paid archive and source snapshots are supplied privately. Production `sessions.csv` and `expiries.csv` remain absent intentionally.

Sources inspected: [CME trading events](https://www.cmegroup.com/trading-hours.html), [CME CL calendar](https://www.cmegroup.com/markets/energy/crude-oil/light-sweet-crude.calendar.html), [CME rulebook chapter 200](https://www.cmegroup.com/rulebook/NYMEX/2/200.pdf), [EIA WPSR schedule](https://www.eia.gov/petroleum/supply/weekly/schedule.php), [EIA 25 November archive](https://www.eia.gov/petroleum/supply/weekly/archive/2026/2026_11_25/wpsr_2026_11_25.php).
