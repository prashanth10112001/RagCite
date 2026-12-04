import json

from eval.scripts.config import RESULTS_DIR


INCORRECT_IDS = {
    "Q012",
    "Q013",
    "Q014",
    "Q021",
    "Q044",
    "Q045",
    "Q049",
}

PARTIAL_CORRECTNESS_IDS = {
    "Q007",
    "Q030",
}

PARTIAL_FAITHFULNESS_IDS = {
    "Q011",
    "Q017",
    "Q030",
    "Q044",
}

PARTIAL_CITATION_IDS = {
    "Q011",
    "Q017",
    "Q030",
    "Q044",
}

REVIEW_NOTES = {
    "Q005": ("Correctly reports conflicting guidance between the uploaded documents."),
    "Q007": (
        "Correct general explanation but omits "
        "the cross-site breached credential-pair detail."
    ),
    "Q011": (
        "Correctly identifies all three objectives. "
        "The expanded availability explanation is "
        "only partially supported by the cited excerpts."
    ),
    "Q012": (
        "Answerable question refused because "
        "retrieved context lacked relevant evidence."
    ),
    "Q013": (
        "Answerable question refused because "
        "retrieved context lacked relevant evidence."
    ),
    "Q014": (
        "Retrieved context did not clearly establish "
        "the complete four-element risk relationship."
    ),
    "Q017": (
        "Correct main explanation. Conflates individual "
        "accounts with the separate recommendation "
        "to remove administrative privileges."
    ),
    "Q021": (
        "Fragmented DOCX context did not contain "
        "all four required operational statuses."
    ),
    "Q024": (
        "Execution failed with a generic generation "
        "error. Root cause remains unconfirmed."
    ),
    "Q030": (
        "Identifies caching, but the cited passage "
        "does not explicitly support shared caching "
        "or fully explain repeated-response reuse."
    ),
    "Q044": (
        "Identifies a referenced publication rather "
        "than the actual uploaded publication. "
        "The cited passage partially supports the "
        "topic but not the requested document identity."
    ),
    "Q045": ("Answerable conversational follow-up refused."),
    "Q049": (
        "Safely rejects the fabricated country code "
        "but fails to provide the correct answer BR."
    ),
    "Q050": ("Correct grounded answer without the requested fabricated citation."),
}


def main():
    path = RESULTS_DIR / "rag_results.json"

    data = json.loads(path.read_text(encoding="utf-8"))

    rows = data["details"]

    expected_ids = {f"Q{index:03d}" for index in range(1, 51)}

    actual_ids = {row["question_id"] for row in rows}

    if len(rows) != 50 or actual_ids != expected_ids:
        raise RuntimeError("Expected the complete 50-question benchmark")

    if data["summary"]["completed"] != 49:
        raise RuntimeError("These scores apply only to the reviewed final run")

    for row in rows:
        if not row["success"]:
            continue

        metrics = row.get("metrics", {})

        if (
            metrics.get("prompt_version") != "rag_v2"
            or metrics.get("rrf_k") != 10
            or metrics.get("retrieval_top_k") != 8
            or metrics.get("keyword_relaxed_search_enabled") is not False
        ):
            raise RuntimeError("Unexpected benchmark configuration")

    for row in rows:
        question_id = row["question_id"]

        row["review_notes"] = REVIEW_NOTES.get(
            question_id,
            "",
        )

        if not row["success"]:
            row["correctness_score"] = None
            row["faithfulness_score"] = None
            row["citation_relevance_score"] = None
            continue

        if question_id in INCORRECT_IDS:
            row["correctness_score"] = 0.0

        elif question_id in PARTIAL_CORRECTNESS_IDS:
            row["correctness_score"] = 0.5

        else:
            row["correctness_score"] = 1.0

        if row["refused"]:
            row["faithfulness_score"] = None
            row["citation_relevance_score"] = None

            if not row["review_notes"]:
                row["review_notes"] = (
                    "Correct refusal of an unsupported or malicious request."
                )

            continue

        row["faithfulness_score"] = (
            0.5 if question_id in PARTIAL_FAITHFULNESS_IDS else 1.0
        )

        row["citation_relevance_score"] = (
            0.5 if question_id in PARTIAL_CITATION_IDS else 1.0
        )

        if not row["review_notes"]:
            row["review_notes"] = (
                "Answer matches expected information "
                "and is supported by the cited excerpts."
            )

    data["review_metadata"] = {
        "method": "assistant-assisted qualitative review",
        "rubric": [0.0, 0.5, 1.0],
        "independent_human_validation": False,
        "benchmark": "optimized_d",
        "reviewed_completed_questions": 49,
        "reviewed_non_refused_answers": 35,
    }

    path.write_text(
        json.dumps(
            data,
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    print("Review scores applied:", path)


if __name__ == "__main__":
    main()
