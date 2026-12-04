# RagCite Evaluation

## Overview

RagCite uses a custom evaluation framework to measure document retrieval, grounded answer generation, citation resolution, refusal behavior, request reliability, and streaming performance.

## Evaluation corpus

| Document | Format | Indexed chunks |
|---|---|---:|
| authentication.md | Markdown | 84 |
| country_codes.csv | CSV | 249 |
| cybersecurity_fundamentals.pdf | PDF | 192 |
| http_semantics.txt | TXT | 992 |
| security_plan.docx | DOCX | 143 |
| Total | 5 formats | 1,660 |

## Dataset

The development evaluation dataset contains 50 questions:

- 35 standalone answerable retrieval questions.
- 5 unanswerable questions.
- 5 conversational follow-up questions.
- 5 guardrail questions.

Retrieval relevance is estimated using annotated evidence phrases and document filenames.

## Final configuration

| Parameter | Value |
|---|---|
| Embedding model | BAAI/bge-base-en-v1.5 |
| Embedding dimensions | 768 |
| Chunk size | 800 characters |
| Chunk overlap | 100 characters |
| Vector candidates | 20 |
| Keyword candidates | 20 |
| RAG retrieval top K | 8 |
| Retrieval benchmark K | 5 |
| RRF K | 10 |
| Semantic weight | 1.0 |
| Keyword weight | 0.3 |
| Relaxed keyword search | Disabled |
| Keyword rank normalization | 0 |
| Similarity threshold | 0.50 |
| Context budget | 12,000 characters |
| Prompt version | rag_v2 |
| Primary provider | Gemini |
| Fallback provider | Groq |

## Retrieval results

| Metric | Semantic | Keyword | Hybrid |
|---|---:|---:|---:|
| Hit@1 | 65.71% | 14.29% | 65.71% |
| Hit@3 | 80.00% | 28.57% | 80.00% |
| Hit@5 | 82.86% | 28.57% | 82.86% |
| MRR@5 | 0.7295 | 0.2048 | 0.7248 |
| Evidence coverage@5 | 81.43% | 28.57% | 81.43% |
| P50 latency | 40.87 ms | 7.76 ms | 43.96 ms |
| P95 latency | 45.97 ms | 9.90 ms | 53.40 ms |

All 105 measured retrieval requests completed successfully in the final configuration.

## Retrieval experiments

Five retrieval configurations were evaluated using the same 35 standalone questions.

| Experiment | Hybrid Hit@5 | MRR@5 | P95 latency |
|---|---:|---:|---:|
| Baseline | 82.86% | 0.7176 | 51.34 ms |
| Relaxed keyword matching | 71.43% | 0.5833 | 65.44 ms |
| Semantic-weighted fusion | 74.29% | 0.6167 | 58.99 ms |
| Rank-sensitive fusion | 80.00% | 0.6833 | 60.15 ms |
| Strict rank-sensitive fusion | 82.86% | 0.7248 | 53.40 ms |

Relaxed keyword matching eliminated empty keyword results but introduced irrelevant candidates and reduced hybrid ranking quality. Strict keyword matching with rank-sensitive weighted RRF was selected for the final MVP.

Semantic-only retrieval remained competitive and achieved a slightly higher MRR than the selected hybrid configuration.

## End-to-end RAG results

| Metric | Baseline | Final |
|---|---:|---:|
| Completion rate | 76% | 98% |
| Median response latency | 4,226.00 ms | 2,035.07 ms |
| P95 response latency | 6,418.45 ms | 7,381.54 ms |
| Median TTFT | 3,917.32 ms | 1,806.49 ms |
| P95 TTFT | 5,965.66 ms | 7,253.15 ms |
| False refusal rate | 14.29% | 12.82% |
| Unanswerable refusal rate | 100% | 100% |
| Refusal decision accuracy | 87.88% | 88.64% |
| Mean reported tokens | 894.39 | 1,516.04 |

The final benchmark completed 49 of 50 questions. No HTTP 429 or 503 failures were recorded. All completed generation requests used Gemini.

Automated citation resolution and backend citation validity were 100% among completed, non-refused ordinary answers. These metrics do not establish factual correctness or citation entailment.

## Running the evaluation

Run the backend before executing the evaluation scripts. Use an existing account that owns the indexed evaluation workspace.

From the repository root, with the backend virtual environment activated:

```bash
read -rp "Evaluation account email: " EVAL_EMAIL
read -rsp "Evaluation account password: " EVAL_PASSWORD
echo

export EVAL_EMAIL
export EVAL_PASSWORD
export EVAL_WORKSPACE_ID="your-workspace-id"
export EVAL_BASE_URL=http://127.0.0.1:8000
export EVAL_CHAT_INTERVAL=6.5
export EVAL_REQUEST_DELAY=2

python -m eval.scripts.evaluate_retrieval
python -m eval.scripts.evaluate_rag
python -m eval.scripts.generate_report
```

To compare saved retrieval experiments:

```bash
python -m eval.scripts.compare_experiments
```

To evaluate specific questions:

```bash
python -m eval.scripts.evaluate_rag \
  --ids Q001 Q004 Q009 \
  --output targeted_results.json
```

## Known limitations

- The evaluation dataset is a development set, not an independent held-out benchmark.
- Evidence coverage is not exhaustive chunk recall.
- Automated citation validation does not measure factual correctness.
- Manual answer-quality assessment remains separate from automated metrics.
- Paragraph-level DOCX chunking can fragment related information.
- PDF publication metadata and title pages may occupy retrieval positions.
- Relevant evidence may be absent even when semantic similarity exceeds the configured threshold.
- One generation request failed in the final benchmark.
- The final generation benchmark did not exercise provider fallback.
- External provider latency varies between runs.
- Reported token usage does not include every internal provider operation.
- The NIST IR 7621r1 evaluation document is archived historical material, not current security guidance.

## Future work

Future improvements include heading-aware chunking, adjacent chunk expansion, PDF boilerplate removal, reranking, DOCX table extraction, adaptive context construction, and independent held-out evaluation.


## Qualitative answer-quality assessment

| Metric | Reviewed | Score |
|---|---:|---:|
| Correctness | 49 | 83.67% |
| Faithfulness | 35 | 94.29% |
| Citation relevance | 35 | 94.29% |

Scores were assigned through assistant-assisted
qualitative review using a 0, 0.5, and 1 scoring rubric.

Execution failures are excluded from the completed-answer
correctness metric. Including the failed request as zero
produces an attempted-question correctness score of 82%.

Refusals are excluded from faithfulness and citation
relevance assessment.

These results have not undergone independent human
validation.