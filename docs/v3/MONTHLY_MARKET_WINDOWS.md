# Monthly forecast windows and preliminary inference

User-approved change, December 2026: allow FinzData preliminary daily OHLCV in
inference, including volume rolls and nearby-contract features. Raw status stays
preliminary, with a visible revision notice. Unknown status, malformed OHLCV,
missing volume, unfinished sessions and unverified expiry/session gates still
block an estimate. Open interest is not a required feature.

Training datasets, research evaluation and final outcome scoring keep their
existing final-bar policy. Generate forecast builds a separate temporary inference
view; it does not replace the training parquet or retrain the cloud model.

## Latest available forecast

Generate forecast evaluates completed sessions only. If the newest session cannot
be evaluated, use the latest eligible older origin and preserve its three-session
target dates. If even that is unavailable, retain the existing forecast unchanged.
Show reference and target dates, expiry/historical state and preliminary usage.

Reconstructed historical estimates use the existing approved model only for dates
after its training and calibration cutoffs. Earlier months without saved forecasts
are explicitly unavailable. Replays use the latest stored data vintages; this is
not an exact recreation of what the provider published on the historical date,
and is not a prospective performance record. Reconstructed estimates are excluded
from live outcome scoring. Model-selection bias remains a research limitation.

Previously saved forecasts remain immutable. New input fingerprints preserve
separate latest-origin revisions. The monthly display prefers original saved
forecasts over retrospective replays, and shows their provenance.

## Monthly chart

The market page uses a month selector, candles/close-line buttons and clickable
closing-price dots. A session picker supplies an accessible alternative. Selecting
an origin draws two vertical boundaries, a translucent three-exchange-session band,
a heavier observed close line and a symbolic green/up, red/down or yellow/neutral
arrow above the prices. Missing forecasts remain grey/unavailable, never neutral.

The whole chart follows the selected forecast's contract, avoiding artificial
rollover jumps in its outcome comparison. The contract is prominently labelled.
The view extends into the next month when needed for a selected target. Missing
session prices remain gaps. Arrow height/slope is decorative and does not estimate
price magnitude. Forecast dates beyond observed prices remain visible.

Generate forecast saves a bounded one-year replay index in monthly_forecasts.json,
which is included in the private Supabase release. Page views only read this cache
and never fit models or use paid APIs. The existing cloud artifact only supports
replay after its own cutoff; no earlier model is invented or silently retrained.

## Validation

Tests cover preliminary acceptance without status mutation, unchanged strict
training filters, invalid/unknown bars, model cutoffs, future-price independence,
dated fallback/idempotence, gap preservation, cross-month windows and Streamlit
rendering. A private archive smoke test produced a Nov 27 origin / Dec 2 target
using preliminary CLF27 input and the approved November model, rather than waiting
indefinitely for finality. No private archive or model is committed to GitHub.

After merging: Update market data, then Generate forecast. This prepares both the
latest dated assessment and the monthly chart index. No new secret is required.
