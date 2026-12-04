# RagCite Evaluation Report

## Retrieval comparison

| Mode | Completed | Hit@1 | Hit@3 | Hit@5 | MRR@5 | Evidence coverage@5 | P50 ms | P95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| semantic | 35/35 | 0.6571 | 0.8 | 0.8286 | 0.7295 | 0.8143 | 39.69 | 48.94 |
| keyword | 35/35 | 0.1429 | 0.2857 | 0.2857 | 0.2048 | 0.2857 | 8.04 | 9.48 |
| hybrid | 35/35 | 0.6571 | 0.7714 | 0.8286 | 0.7176 | 0.8143 | 45.97 | 51.34 |

## End-to-end RAG metrics

| Metric | Value |
|---|---:|
| attempted | 50 |
| completed | 38 |
| failed | 12 |
| completion_rate | 0.76 |
| answerable_count | 28 |
| unanswerable_count | 5 |
| false_refusal_rate | 0.1429 |
| unanswerable_refusal_rate | 1 |
| refusal_decision_accuracy | 0.8788 |
| citation_resolution_rate | 1 |
| raw_citation_validity_rate | 1 |
| fallback_rate | 0 |
| p50_latency_ms | 4226.0 |
| p95_latency_ms | 6418.45 |
| p50_ttft_ms | 3917.32 |
| p95_ttft_ms | 5965.66 |
| mean_reported_tokens | 894.3947 |
| token_usage_samples | 38 |

## Manual review

| Metric | Reviewed | Mean score |
|---|---:|---:|
| correctness_score | 0 | N/A |
| faithfulness_score | 0 | N/A |
| citation_relevance_score | 0 | N/A |

## Limitations

- Retrieval relevance is estimated using annotated evidence phrases.
- Evidence coverage is not exhaustive chunk recall.
- Retrieval quality metrics exclude failed requests.
- Citation resolution does not establish factual correctness.
- Token accounting covers reported answer-generation usage.
- Follow-up setup requests are excluded from final-question latency.
- Latency reflects this corpus, hardware and provider configuration.
- Manual review metrics remain unavailable until scored.