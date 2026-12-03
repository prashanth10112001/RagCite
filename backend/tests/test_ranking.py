from uuid import uuid4

import pytest

from app.core.config import settings
from app.schemas.retrieval import SearchResult
from app.services.ranking import reciprocal_rank_fusion


def make_result(**kwargs) -> SearchResult:
    return SearchResult(
        chunk_id=uuid4(),
        document_id=uuid4(),
        filename="test.txt",
        chunk_index=0,
        content="Sample document content",
        source_metadata={"line_start": 1},
        score=0.8,
        **kwargs,
    )


def test_rrf_empty_results():
    assert reciprocal_rank_fusion([], [], 5) == []


def test_rrf_deduplicates_chunks():
    semantic = make_result(vector_score=0.9)

    keyword = semantic.model_copy(update={"keyword_score": 0.7})

    results = reciprocal_rank_fusion(
        [semantic],
        [keyword],
        5,
    )

    assert len(results) == 1
    assert results[0].vector_rank == 1
    assert results[0].keyword_rank == 1

    expected_score = (
        settings.vector_search_weight + settings.keyword_search_weight
    ) / (settings.rrf_k + 1)

    assert results[0].score == pytest.approx(expected_score)


def test_rrf_rewards_matching_results():
    common = make_result()
    semantic_only = make_result()
    keyword_only = make_result()

    results = reciprocal_rank_fusion(
        [semantic_only, common],
        [keyword_only, common],
        3,
    )

    assert results[0].chunk_id == common.chunk_id


def test_rrf_respects_top_k():
    candidates = [make_result() for _ in range(10)]

    results = reciprocal_rank_fusion(
        candidates,
        [],
        3,
    )

    assert len(results) == 3


def test_rrf_preserves_original_scores():
    original = make_result(vector_score=0.9)

    reciprocal_rank_fusion(
        [original],
        [],
        5,
    )

    assert original.score == 0.8
