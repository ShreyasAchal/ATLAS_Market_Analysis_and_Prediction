# ATLAS V2.2

A local WTI crude-oil research dashboard: market-model estimate, source-linked fundamentals and macro/news assessments, plus AI synthesis over five scheduled sessions.

**Start with [START_HERE.md](START_HERE.md)** for Windows/VS Code migration, setup and an `ai-status` command to check the methods actually used.

## Changes

- Fixed EIA/FRED/Federal Reserve/OilPrice RSS source pool, with optional CNBC energy RSS. Explicit summary/full-article labels and source-failure diagnostics.
- Passage-based AI selection: Python supplies source quotes; valid signals survive partial response failures, with one bounded repair per role.
- Rough directional probabilities, conservative quality adjustment and separate quality labels. Percentages are not calibrated confidence.
- AI synthesis uses every usable component and its accepted evidence. Equal-vote and quality-weighted comparisons are saved alongside it.
- Clear unavailable states, actual market-model contributions, popup explanations and separate user/developer views.
- Immutable V2.2 history, version/configuration records, forward probability error and baseline comparison.

| Module | Purpose |
|---|---|
| `app.py` | Streamlit dashboard, dialogs and local developer controls |
| `evidence22.py` | Fixed-source collection, recency and duplicate checks |
| `reasoner22.py` | AI calls, passage validation, repair and rough estimates |
| `hybrid22.py` | Components, synthesis, baselines, saved runs and scoring |
| `model.py`, `market.py` | Existing chronological statistical modelling |
| `finz.py`, `crosscheck21.py` | Separate contract feed and matching-price comparison |
| `scripts/` | Windows setup/launch and non-overwriting migration |
| `docs/V22_IMPLEMENTATION.md` | Decisions, observations, limitations and submission notes |
| `reports/validation22/` | Release validation evidence |

Source modules are under `src/atlas/`. Earlier research modules and documentation remain for reproducibility; they do not drive the current dashboard.

Free public data and free-provider AI access remain the scope. No paid integration was added. The statistical model has not established a convincing edge, and correct source links do not guarantee correct AI interpretation. No predictive improvement or calibrated surety is claimed. Feeds with different contract definitions are not stitched together. Local authentication is a demonstration control, not public multiuser security.

API keys, working datasets, binary models and SQLite history are excluded from the release ZIP. Setup builds models locally. The included historical demo uses numerical/rule outputs and does not redistribute news article bodies.
