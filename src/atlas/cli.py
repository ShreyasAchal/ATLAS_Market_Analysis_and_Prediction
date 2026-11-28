from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .storage import stamp, utc_now, write_json


def main():
    parser = argparse.ArgumentParser(
        description="ATLAS — five-session CL research prototype"
    )
    parser.add_argument(
        "command",
        choices=[
            "update",
            "outlook",
            "ai-status",
            "train-short",
            "doctor",
            "collect",
            "train",
            "forecast",
            "score",
            "verify",
            "run",
            "setup",
            "refresh",
            "analyze",
            "train-factors",
            "import-releases",
            "experiment",
            "benchmark-ai",
            "export-review",
        ],
    )
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument(
        "--offline", action="store_true", help="Read saved responses; never download"
    )
    parser.add_argument(
        "--force", action="store_true", help="Bypass the six-hour HTTP cache"
    )
    parser.add_argument(
        "--market-only", action="store_true", help="Collect only CL prices"
    )
    parser.add_argument("--file", type=Path)
    args = parser.parse_args()
    root = args.root.resolve()
    try:
        from .settings import settings

        settings(root)
        if args.command == "ai-status":
            from .settings import credential_status
            from .storage import read_json
            from .v2store import records

            path = root / "reports/latest22.json"
            run = read_json(path) if path.exists() else {}
            checks = {
                k: {
                    field: v.get(field)
                    for field in [
                        "method",
                        "status",
                        "direction",
                        "probability_higher",
                        "repair_used",
                        "partial_retention",
                        "ai_issue",
                    ]
                }
                for k, v in {
                    **run.get("components", {}),
                    "combined": run.get("combined", {}),
                }.items()
            }
            today = utc_now().date().isoformat()
            from .v2store import db

            with db(root) as con:
                used = con.execute(
                    "SELECT count(*) FROM records WHERE kind='ai_attempt' AND created LIKE ?",
                    (today + "%",),
                ).fetchone()[0]
            print(
                json.dumps(
                    {
                        "credentials_present": credential_status(),
                        "provider": settings(root)["ai_provider"],
                        "daily_requests_used": used,
                        "daily_request_limit": settings(root)["max_ai_calls_per_day"],
                        "latest_outlook": checks,
                        "notice": "Key presence is not an API success check. Inspect saved methods after update; secret values are never printed.",
                    },
                    indent=2,
                )
            )
            return 0
        if args.command == "train-short":
            from .fallback21 import train_fallback

            print(json.dumps(train_fallback(root), indent=2))
            return 0
        if args.command in ("update", "outlook"):
            from .hybrid22 import update, generate

            result = (
                update(root, args.offline, force=args.force)
                if args.command == "update"
                else generate(root, use_ai=not args.offline)
            )
            print(
                json.dumps(
                    {
                        "forecast_id": result["forecast_id"],
                        "combined": {
                            field: result["combined"].get(field)
                            for field in [
                                "direction",
                                "method",
                                "status",
                                "coverage",
                                "probability_higher",
                                "ai_issue",
                            ]
                        },
                        "components": {
                            k: {
                                field: v.get(field)
                                for field in [
                                    "direction",
                                    "method",
                                    "status",
                                    "ai_issue",
                                    "probability_higher",
                                ]
                            }
                            for k, v in result["components"].items()
                        },
                    },
                    indent=2,
                )
            )
            return 0
        if args.command == "setup":
            from .settings import setup

            setup(root)
            return 0
        if args.command == "refresh":
            from .pipeline import refresh

            print(json.dumps(refresh(root, args.offline), indent=2))
            return 0
        if args.command == "analyze":
            from .pipeline import run_ai

            print(json.dumps(run_ai(root), indent=2))
            return 0
        if args.command == "train-factors":
            from .factors import capture, train_factor

            capture(root)
            for factor in ["fundamentals", "macro_news"]:
                print(json.dumps(train_factor(root, factor), indent=2))
            return 0
        if args.command == "import-releases":
            from .factors import import_releases

            if not args.file:
                raise ValueError("--file is required")
            print("Imported releases:", import_releases(root, args.file))
            return 0
        if args.command == "experiment":
            from .experiment import experiment

            print(json.dumps(experiment(root), indent=2))
            return 0
        if args.command == "benchmark-ai":
            from .audit import benchmark

            print(json.dumps(benchmark(root), indent=2))
            return 0
        if args.command == "export-review":
            from .audit import export_review

            print(export_review(root))
            return 0
        if args.command == "verify":
            from .verify import verify

            print(json.dumps(verify(root), indent=2))
        if args.command == "doctor":
            from .storage import environment, config

            print(
                json.dumps(
                    {"environment": environment(), "configuration": config(root)},
                    indent=2,
                )
            )
        if args.command in ("collect", "run"):
            from .collect import collect

            report = collect(root, args.offline, args.force, args.market_only)
            for s in report["sources"]:
                print(
                    f"{s['source']}: {s['status']} ({s.get('fetch_mode', s.get('error', 'unknown'))})"
                )
            if not report["market_updated"]:
                raise ValueError(
                    "Market collection failed. See reports/latest_collection.json; earlier data preserved."
                )
        if args.command in ("train", "run"):
            from .model import train

            report = train(root)
            print(
                "Model:",
                report["model_id"],
                "| EXPLORATORY — contract mapping unresolved",
            )
            for m in report["metrics"]:
                if m["split"] == "test":
                    print(
                        f"{m['model']}: n={m['n']}, accuracy={m['accuracy']:.3f}, balanced={m['balanced_accuracy']:.3f}, Brier={m['brier_score']:.3f}"
                    )
        if args.command in ("forecast", "run"):
            from .forecast import forecast

            report = forecast(root)
            print(report["explanation"])
            print("Forecast saved:", report["forecast_id"])
        if args.command in ("score", "run"):
            from .hybrid22 import score

            print("V2.2 forward outcome records:", len(score(root)))
    except Exception as exc:
        issue = {
            "time": utc_now().isoformat(),
            "command": args.command,
            "error_type": type(exc).__name__,
            "message": str(exc),
        }
        write_json(root / "reports" / "errors" / (stamp() + ".json"), issue)
        print(f"ATLAS stopped: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
