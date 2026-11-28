"""Summarize a real local V2.2 run for course documentation; never fabricate AI success."""

from pathlib import Path
import json
from datetime import datetime, timezone

root = Path(__file__).resolve().parents[1]


def read(name, default):
    p = root / "reports" / name
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else default


run = read("latest22.json", {})
if not run:
    raise SystemExit(
        "Run python -m atlas.cli update first; no local V2.2 record exists."
    )
training, outcomes = read("latest_training.json", {}), read("outcomes22.json", [])
lines = [
    "# ATLAS V2.2 — local run record",
    "",
    "Generated " + datetime.now(timezone.utc).isoformat(),
    "",
    "This describes the saved local run, not validated forecasting accuracy.",
    "",
    f"Reference: {run['reference_session']}; target: {run['outcome_session']}; information cutoff: {run['information_cutoff']}.",
    "",
    "| Component | Actual method | Direction | Estimated P(higher) |",
    "|---|---|---|---:|",
]
for k, v in {**run["components"], "combined": run["combined"]}.items():
    p = v.get("probability_higher")
    lines.append(
        f"| {k.replace('_',' ')} | {v['method']} | {v['direction'].replace('_',' ')} | {p:.1%} |"
        if p is not None
        else f"| {k} | {v['method']} | Unavailable | Not assigned |"
    )
lines.extend(
    [
        "",
        "AI/rule percentages are subjective or heuristic; the statistical market probability is uncalibrated. None represents established surety.",
        "",
        "## Retained limitations",
        "",
    ]
)
for k, v in {**run["components"], "combined": run["combined"]}.items():
    if v.get("ai_issue"):
        lines.append(f"- {k}: {v['ai_issue']}")
    if v.get("validation_issues"):
        lines.append(
            f"- {k}: validation/repair issues retained in developer diagnostics."
        )
lines.extend(
    [
        "",
        "## Market-only development results",
        "",
        "| Split | Model | N | Accuracy | Balanced accuracy | Brier error |",
        "|---|---|---:|---:|---:|---:|",
    ]
)
for m in training.get("metrics", []):
    lines.append(
        f"| {m['split']} | {m['model']} | {m['n']} | {m['accuracy']:.4f} | {m['balanced_accuracy']:.4f} | {m['brier_score']:.4f} |"
    )
lines.extend(
    [
        "",
        "These development metrics are not a backtest of fundamentals, macro/news or synthesis. They do not establish a convincing baseline advantage.",
        "",
        f"Saved V2.2 outcome records: {len(outcomes)}. Records include pending and repeated versions; this count is not the number of independent test observations.",
        "",
        "Use the developer Evaluation page for primary forward outcomes and baseline comparison. Review source passages and actual methods before making submission claims.",
    ]
)
(root / "reports/IMPLEMENTATION_RESULTS_V22.md").write_text(
    "\n".join(lines) + "\n", encoding="utf-8"
)
print("Created reports/IMPLEMENTATION_RESULTS_V22.md")
