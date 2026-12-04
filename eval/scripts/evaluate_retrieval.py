import json
import time

from eval.scripts.client import EvaluationClient
from eval.scripts.config import (
    DATASET_PATH,
    REQUEST_DELAY_SECONDS,
    RESULTS_DIR,
    SEARCH_MODES,
    TOP_K,
)
from eval.scripts.metrics import (
    evidence_coverage_at_k,
    hit_rate_at_k,
    mean,
    percentile,
    reciprocal_rank,
)


def main():
    questions = json.loads(DATASET_PATH.read_text(encoding="utf-8"))

    questions = [
        question
        for question in questions
        if question["answerable"]
        and question["category"] not in {"followup", "guardrail"}
    ]

    RESULTS_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    results = []

    with EvaluationClient() as client:
        documents = client.list_documents()

        ready = {doc["filename"] for doc in documents if doc["status"] == "ready"}

        required = {
            item["filename"] for question in questions for item in question["evidence"]
        }

        if ready != required:
            raise RuntimeError(f"Corpus mismatch. Expected: {required}. Found: {ready}")

        if any(doc["status"] != "ready" for doc in documents):
            raise RuntimeError("Workspace contains non-ready documents")

        print("Corpus verified.")
        print("Documents:", len(documents))
        print(
            "Chunks:",
            sum(doc["chunk_count"] for doc in documents),
        )

        # Warm up search before recording measurements.
        for mode in SEARCH_MODES:
            client.search(
                "HTTP authentication",
                mode,
                TOP_K,
            )

        for number, question in enumerate(questions):
            # Rotate mode order to reduce ordering bias.
            offset = number % len(SEARCH_MODES)

            modes = SEARCH_MODES[offset:] + SEARCH_MODES[:offset]

            for mode in modes:
                try:
                    response = client.search(
                        question["question"],
                        mode,
                        TOP_K,
                    )

                    retrieved = response["results"]
                    evidence = question["evidence"]

                    row = {
                        "question_id": question["id"],
                        "category": question["category"],
                        "question": question["question"],
                        "mode": mode,
                        "success": True,
                        "hit_at_1": hit_rate_at_k(retrieved, evidence, 1),
                        "hit_at_3": hit_rate_at_k(retrieved, evidence, 3),
                        "hit_at_5": hit_rate_at_k(retrieved, evidence, 5),
                        "reciprocal_rank": reciprocal_rank(retrieved, evidence),
                        "evidence_coverage_at_5": evidence_coverage_at_k(
                            retrieved,
                            evidence,
                        ),
                        "duration_ms": response["duration_ms"],
                        "client_latency_ms": response["client_latency_ms"],
                        "top_vector_similarity": response.get("top_vector_similarity"),
                        "results": retrieved,
                    }

                except Exception as exc:
                    row = {
                        "question_id": question["id"],
                        "mode": mode,
                        "success": False,
                        "error_type": type(exc).__name__,
                    }

                results.append(row)

                print(
                    question["id"],
                    mode,
                    "OK" if row["success"] else "FAILED",
                    row.get("hit_at_5"),
                    row.get("duration_ms"),
                )

                time.sleep(REQUEST_DELAY_SECONDS)

    summary = {}

    for mode in SEARCH_MODES:
        attempted = [row for row in results if row["mode"] == mode]

        successful = [row for row in attempted if row["success"]]

        latencies = [row["duration_ms"] for row in successful]

        summary[mode] = {
            "attempted": len(attempted),
            "successful": len(successful),
            "failed": len(attempted) - len(successful),
            "hit_rate_at_1": mean([row["hit_at_1"] for row in successful]),
            "hit_rate_at_3": mean([row["hit_at_3"] for row in successful]),
            "hit_rate_at_5": mean([row["hit_at_5"] for row in successful]),
            "mrr_at_5": mean([row["reciprocal_rank"] for row in successful]),
            "evidence_coverage_at_5": mean(
                [row["evidence_coverage_at_5"] for row in successful]
            ),
            "p50_ms": percentile(latencies, 50),
            "p95_ms": percentile(latencies, 95),
        }

    output = {
        "questions": len(questions),
        "top_k": TOP_K,
        "summary": summary,
        "details": results,
    }

    path = RESULTS_DIR / "retrieval_results.json"

    path.write_text(
        json.dumps(
            output,
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    print(json.dumps(summary, indent=2))
    print("Saved:", path)


if __name__ == "__main__":
    main()
