import csv
import json

from eval.scripts.config import RESULTS_DIR
from eval.scripts.metrics import mean


def load_json(filename):
    path = RESULTS_DIR / filename

    return json.loads(path.read_text(encoding="utf-8"))


def display(value):
    if value is None:
        return "N/A"

    return str(value)


def main():
    retrieval = load_json("retrieval_results.json")

    rag = load_json("rag_results.json")

    summary = retrieval["summary"]

    rows = [{"mode": mode, **metrics} for mode, metrics in summary.items()]

    csv_path = RESULTS_DIR / "retrieval_comparison.csv"

    with csv_path.open(
        "w",
        newline="",
        encoding="utf-8",
    ) as file:
        writer = csv.DictWriter(
            file,
            fieldnames=list(rows[0]),
        )

        writer.writeheader()
        writer.writerows(rows)

    reviewed = [row for row in rag["details"] if row["success"]]

    manual = {}

    for field in [
        "correctness_score",
        "faithfulness_score",
        "citation_relevance_score",
    ]:
        scores = [row[field] for row in reviewed if row.get(field) is not None]

        manual[field] = {
            "reviewed": len(scores),
            "mean": mean(scores),
        }

    combined = {
        "retrieval": summary,
        "rag": rag["summary"],
        "manual_review": manual,
    }

    (RESULTS_DIR / "summary.json").write_text(
        json.dumps(combined, indent=2),
        encoding="utf-8",
    )

    report = [
        "# RagCite Evaluation Report",
        "",
        "## Retrieval comparison",
        "",
        "| Mode | Completed | Hit@1 | Hit@3 | Hit@5 | MRR@5 | Evidence coverage@5 | P50 ms | P95 ms |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]

    for mode, item in summary.items():
        report.append(
            f"| {mode} | "
            f"{item['successful']}/{item['attempted']} | "
            f"{display(item['hit_rate_at_1'])} | "
            f"{display(item['hit_rate_at_3'])} | "
            f"{display(item['hit_rate_at_5'])} | "
            f"{display(item['mrr_at_5'])} | "
            f"{display(item['evidence_coverage_at_5'])} | "
            f"{display(item['p50_ms'])} | "
            f"{display(item['p95_ms'])} |"
        )

    report.extend(
        [
            "",
            "## End-to-end RAG metrics",
            "",
            "| Metric | Value |",
            "|---|---:|",
        ]
    )

    for key, value in rag["summary"].items():
        report.append(f"| {key} | {display(value)} |")

    report.extend(
        [
            "",
            "## Manual review",
            "",
            "| Metric | Reviewed | Mean score |",
            "|---|---:|---:|",
        ]
    )

    for key, item in manual.items():
        report.append(f"| {key} | {item['reviewed']} | {display(item['mean'])} |")

    report.extend(
        [
            "",
            "## Limitations",
            "",
            "- Retrieval relevance is estimated using annotated evidence phrases.",
            "- Evidence coverage is not exhaustive chunk recall.",
            "- Retrieval quality metrics exclude failed requests.",
            "- Citation resolution does not establish factual correctness.",
            "- Token accounting covers reported answer-generation usage.",
            "- Follow-up setup requests are excluded from final-question latency.",
            "- Latency reflects this corpus, hardware and provider configuration.",
            "- Qualitative review scores are assistant-assisted and have not undergone independent human validation.",
        ]
    )

    report_path = RESULTS_DIR / "report.md"

    report_path.write_text(
        "\n".join(report),
        encoding="utf-8",
    )

    print("Saved:", csv_path)
    print("Saved:", report_path)
    print("Saved:", RESULTS_DIR / "summary.json")


if __name__ == "__main__":
    main()
