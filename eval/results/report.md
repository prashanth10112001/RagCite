# RagCite Evaluation Report

## Retrieval comparison

| Mode | Completed | Hit@1 | Hit@3 | Hit@5 | MRR@5 | Evidence coverage@5 | P50 ms | P95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| semantic | 35/35 | 0.6571 | 0.8 | 0.8286 | 0.7295 | 0.8143 | 40.87 | 45.97 |
| keyword | 35/35 | 0.1429 | 0.2857 | 0.2857 | 0.2048 | 0.2857 | 7.76 | 9.9 |
| hybrid | 35/35 | 0.6571 | 0.8 | 0.8286 | 0.7248 | 0.8143 | 43.96 | 53.4 |

## End-to-end RAG metrics

| Metric | Value |
|---|---:|
| attempted | 50 |
| completed | 49 |
| failed | 1 |
| completion_rate | 0.98 |
| answerable_count | 39 |
| unanswerable_count | 5 |
| false_refusal_rate | 0.1282 |
| unanswerable_refusal_rate | 1 |
| refusal_decision_accuracy | 0.8864 |
| citation_resolution_rate | 1 |
| raw_citation_validity_rate | 1 |
| fallback_rate | 0 |
| p50_latency_ms | 2035.07 |
| p95_latency_ms | 7381.54 |
| p50_ttft_ms | 1806.49 |
| p95_ttft_ms | 7253.15 |
| mean_reported_tokens | 1516.0408 |
| token_usage_samples | 49 |
| http_429_count | 0 |
| http_503_count | 0 |

## Manual review

| Metric | Reviewed | Mean score |
|---|---:|---:|
| correctness_score | 49 | 0.8367 |
| faithfulness_score | 35 | 0.9429 |
| citation_relevance_score | 35 | 0.9429 |

## Limitations

- Retrieval relevance is estimated using annotated evidence phrases.
- Evidence coverage is not exhaustive chunk recall.
- Retrieval quality metrics exclude failed requests.
- Citation resolution does not establish factual correctness.
- Token accounting covers reported answer-generation usage.
- Follow-up setup requests are excluded from final-question latency.
- Latency reflects this corpus, hardware and provider configuration.
- Qualitative review scores are assistant-assisted and have not undergone independent human validation.