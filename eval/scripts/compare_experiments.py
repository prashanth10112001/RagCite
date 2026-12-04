import json

from eval.scripts.config import RESULTS_DIR

EXPERIMENTS = {
    "baseline": "baseline",
    "keyword_improved": "experiment_a",
    "semantic_weighted": "experiment_b",
    "rank_sensitive": "experiment_c",
    "strict_rank_sensitive": "experiment_d",
}


def main():

    comparisons = []

    for name, directory in EXPERIMENTS.items():
        path = RESULTS_DIR / directory / "retrieval_results.json"

        if not path.exists():
            print("Skipping missing file:", path)
            continue

        data = json.loads(path.read_text(encoding="utf-8"))

        hybrid = data["summary"]["hybrid"]

        keyword_rows = [
            row
            for row in data["details"]
            if row["mode"] == "keyword" and row["success"]
        ]

        empty_keyword_rate = (
            sum(not row["results"] for row in keyword_rows) / len(keyword_rows)
            if keyword_rows
            else None
        )

        row = {
            "experiment": name,
            "completed": hybrid["successful"],
            "hit_at_1": hybrid["hit_rate_at_1"],
            "hit_at_3": hybrid["hit_rate_at_3"],
            "hit_at_5": hybrid["hit_rate_at_5"],
            "mrr_at_5": hybrid["mrr_at_5"],
            "coverage_at_5": hybrid["evidence_coverage_at_5"],
            "p50_ms": hybrid["p50_ms"],
            "p95_ms": hybrid["p95_ms"],
            "empty_keyword_rate": empty_keyword_rate,
        }

        comparisons.append(row)

    print(
        json.dumps(
            comparisons,
            indent=2,
        )
    )

    output = RESULTS_DIR / "experiment_comparison.json"

    output.write_text(
        json.dumps(comparisons, indent=2),
        encoding="utf-8",
    )

    print("Saved:", output)


if __name__ == "__main__":
    main()
