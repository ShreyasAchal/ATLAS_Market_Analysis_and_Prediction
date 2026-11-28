# Verified contextual history

| Component | Inputs | Units |
|---|---|---|
| Fundamentals | `inventory_change`, `production_change` | Week-on-week million barrels; week-on-week thousand barrels/day |
| Macro & News Context | `DTWEXBGS`, `DGS2` | Broad dollar index (Jan 2006=100); two-year Treasury yield (%) |

These are numerical baseline models. Text is an evidence-assessment pilot, not yet a trained forecasting feature. The broad dollar index is not DXY. Week-on-week change is not a surprise relative to consensus.

Current EIA/FRED values receive a conservative **first-retrieved availability** timestamp. Repeated values are deduplicated. A new value cannot enter an earlier forecast cutoff. Values expire after 14 days without a new eligible observation. This avoids backdating today's revisions.

## Import audited archives

CSV header:

```csv
series,value,unit,observed_at,available_at,availability_basis,source_url,evidence_url,source_hash
```

- `series`: one of the four names above; `value`: finite number in its documented units.
- `observed_at`: observation period/date. `available_at`: verified original release timestamp with timezone. Do not assume release day from a weekly observation date.
- `availability_basis`: exactly `verified_original_release`.
- `source_url`: HTTPS archived values. `evidence_url`: HTTPS evidence for release timing.
- `source_hash`: SHA-256 of original source bytes; retain those bytes as research evidence.

The importer checks the entire file before writing: names, finite values, aware timestamps, date order and hash format. **It does not independently verify your cited timing or hash**. Audit the archive first; current-vintage downloads must not be labelled original releases.

```powershell
.\.venv\Scripts\python.exe -m atlas.cli import-releases --file .\verified_releases.csv
.\.venv\Scripts\python.exe -m atlas.cli train-factors
.\.venv\Scripts\python.exe -m atlas.cli refresh
```

Each model requires at least 250 training rows plus 30 validation and 30 test rows after alignment, missing-window exclusions and target purging. A 30-day API window is insufficient. Backward joins exclude future releases; unknown history is not invented.

Training preserves separate model IDs, feature sets, split dates, metrics and baseline comparisons. All models use the same five-session outcome. Available numerical models receive equal weights, with reduced configurations clearly labelled. This does not establish optimal weights or calibrated probabilities.

Full EIA archive reconstruction, macro vintage verification, validated text features and fresh final three-factor evaluation remain unfinished research tasks.
