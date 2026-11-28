"""Compare the two fixed Groq pilots and export a human evidence-review worksheet."""

import csv
from .pipeline import run_ai
from .storage import utc_now, write_json
from .v2store import records


def export_review(root):
    path = root / "reports" / "ai_review.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    columns = [
        "extraction_id",
        "document_id",
        "model",
        "source_url",
        "event_number",
        "fact",
        "evidence_quote",
        "implication",
        "explanation",
        "uncertainty",
        "quote_supports_fact",
        "oil_relevance_correct",
        "implication_reasonable",
        "reviewer_notes",
    ]
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=columns)
        writer.writeheader()
        for extraction in records(root, "extractions"):
            for i, event in enumerate(extraction["events"], 1):
                row = dict(
                    extraction_id=extraction["id"],
                    document_id=extraction["document_id"],
                    model=extraction["returned_model"],
                    source_url=extraction["source_url"],
                    event_number=i,
                    **{k: event[k] for k in columns if k in event}
                )
                # A review export must not turn untrusted source text into spreadsheet formulas.
                writer.writerow(
                    {
                        k: (
                            "'" + v
                            if isinstance(v, str) and v.startswith(("=", "+", "-", "@"))
                            else v
                        )
                        for k, v in row.items()
                    }
                )
    return str(path)


def benchmark(root):
    pilots = []
    for model in ["openai/gpt-oss-20b", "openai/gpt-oss-120b"]:
        report = run_ai(root, "groq", model)
        pilots.append({"model": model, **report})
    report = {
        "executed_at": utc_now().isoformat(),
        "pilots": pilots,
        "manual_review_file": "reports/ai_review.csv",
        "quality_winner": None,
        "notice": "Same cached source pool; successful schema/quote checks do not establish factual or forecasting quality. Review the worksheet before choosing a model. Local daily budget applies to both models together.",
    }
    export_review(root)
    write_json(root / "reports" / "ai_benchmark.json", report)
    return report
