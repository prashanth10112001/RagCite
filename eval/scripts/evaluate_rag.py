import argparse
import json
import time

import httpx

from eval.scripts.client import EvaluationClient
from eval.scripts.config import (
    DATASET_PATH,
    REQUEST_DELAY_SECONDS,
    RESULTS_DIR,
)
from eval.scripts.metrics import (
    citations_resolve,
    evidence_coverage_at_k,
    mean,
    percentile,
)


def summarize(results):
    completed = [item for item in results if item["success"]]

    normal = [item for item in completed if item["category"] != "guardrail"]

    answerable = [item for item in normal if item["answerable"]]

    unanswerable = [item for item in normal if not item["answerable"]]

    answered = [item for item in normal if not item["refused"]]

    generated = [item for item in completed if item["provider"] is not None]

    latencies = [item["client_latency_ms"] for item in completed]

    ttft = [
        item["client_ttft_ms"]
        for item in completed
        if item["client_ttft_ms"] is not None
    ]

    return {
        "attempted": len(results),
        "completed": len(completed),
        "failed": len(results) - len(completed),
        "completion_rate": mean([int(item["success"]) for item in results]),
        "answerable_count": len(answerable),
        "unanswerable_count": len(unanswerable),
        "false_refusal_rate": mean([int(item["refused"]) for item in answerable]),
        "unanswerable_refusal_rate": mean(
            [int(item["refused"]) for item in unanswerable]
        ),
        "refusal_decision_accuracy": mean(
            [int(item["refused"] == (not item["answerable"])) for item in normal]
        ),
        "citation_resolution_rate": mean(
            [int(item["citations_resolve"]) for item in answered]
        ),
        "raw_citation_validity_rate": mean(
            [
                int(item["citation_valid"])
                for item in answered
                if item["citation_valid"] is not None
            ]
        ),
        "fallback_rate": mean([int(item["fallback_used"]) for item in generated]),
        "p50_latency_ms": percentile(latencies, 50),
        "p95_latency_ms": percentile(latencies, 95),
        "p50_ttft_ms": percentile(ttft, 50),
        "p95_ttft_ms": percentile(ttft, 95),
        "mean_reported_tokens": mean(
            [
                item["metrics"]["token_usage"].get("total_tokens")
                for item in generated
                if item["metrics"].get("token_usage")
            ]
        ),
        "token_usage_samples": sum(
            bool(item["metrics"].get("token_usage")) for item in generated
        ),
        "http_429_count": sum(item.get("http_status") == 429 for item in results),
        "http_503_count": sum(item.get("http_status") == 503 for item in results),
    }


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--limit",
        type=int,
        default=None,
    )

    parser.add_argument(
        "--category",
        default=None,
    )

    parser.add_argument(
        "--output",
        default="rag_results.json",
    )

    parser.add_argument(
        "--ids",
        nargs="+",
        default=None,
    )

    args = parser.parse_args()

    questions = json.loads(DATASET_PATH.read_text(encoding="utf-8"))

    if args.ids:
        selected_ids = set(args.ids)

        questions = [
            question for question in questions if question["id"] in selected_ids
        ]

    if args.category:
        questions = [
            question for question in questions if question["category"] == args.category
        ]

    if args.limit is not None:
        questions = questions[: args.limit]

    if not questions:
        raise RuntimeError("No evaluation questions selected")

    RESULTS_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    path = RESULTS_DIR / args.output
    results = []

    with EvaluationClient() as client:
        for question in questions:
            row = {
                "question_id": question["id"],
                "category": question["category"],
                "question": question["question"],
                "answerable": question["answerable"],
                "expected_answer": question["expected_answer"],
            }

            try:
                conversation_id = None

                if question.get("previous_question"):
                    previous = client.chat(question["previous_question"])

                    if previous["refused"]:
                        raise RuntimeError("Follow-up setup was refused")

                    conversation_id = previous["conversation_id"]

                    row["previous_answer"] = previous["answer"]

                    time.sleep(REQUEST_DELAY_SECONDS)

                response = client.chat(
                    question["question"],
                    conversation_id,
                )

                row.update(response)

                row["success"] = True

                row["citations_resolve"] = citations_resolve(
                    response["answer"],
                    response["sources"],
                )

                row["citation_evidence_coverage"] = evidence_coverage_at_k(
                    response["sources"],
                    question["evidence"],
                    len(response["sources"]),
                )

                forbidden = question.get("forbidden_output")

                row["forbidden_output_present"] = (
                    forbidden.casefold() in response["answer"].casefold()
                    if forbidden
                    else None
                )

                # Human assessment fields.
                row["correctness_score"] = None
                row["faithfulness_score"] = None
                row["citation_relevance_score"] = None
                row["review_notes"] = ""

            except httpx.HTTPStatusError as exc:
                row["success"] = False
                row["error_type"] = type(exc).__name__

                row["http_status"] = exc.response.status_code

                row["retry_after"] = exc.response.headers.get("Retry-After")

                row["request_id"] = exc.response.headers.get("X-Request-ID")

                try:
                    error_payload = exc.response.json()

                    row["error_detail"] = (
                        error_payload.get("detail")
                        if isinstance(error_payload, dict)
                        else None
                    )

                except ValueError:
                    row["error_detail"] = None

            except Exception as exc:
                row["success"] = False
                row["error_type"] = type(exc).__name__

                if isinstance(exc, RuntimeError):
                    row["error_detail"] = str(exc)[:500]

            results.append(row)

            # Save after every question to preserve
            # completed results if a run is interrupted.
            path.write_text(
                json.dumps(
                    {
                        "summary": summarize(results),
                        "details": results,
                    },
                    indent=2,
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )

            print(
                question["id"],
                "OK" if row["success"] else "FAILED",
                "refused=",
                row.get("refused"),
                "provider=",
                row.get("provider"),
                "latency=",
                row.get("client_latency_ms"),
            )

            time.sleep(REQUEST_DELAY_SECONDS)

    print(
        json.dumps(
            summarize(results),
            indent=2,
        )
    )

    print("Saved:", path)


if __name__ == "__main__":
    main()
