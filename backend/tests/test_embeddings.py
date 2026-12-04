import asyncio
import math

import numpy as np
import pytest

from app.services import embeddings


def test_vector_normalization():
    vector = np.zeros(768)

    vector[0] = 3.0
    vector[1] = 4.0

    result = embeddings._validate_vector(vector)

    assert len(result) == 768

    assert result[0] == pytest.approx(0.6)
    assert result[1] == pytest.approx(0.8)

    norm = math.sqrt(sum(value * value for value in result))

    assert norm == pytest.approx(1.0)


def test_invalid_embedding_dimension():
    with pytest.raises(
        ValueError,
        match="Embedding dimension mismatch",
    ):
        embeddings._validate_vector(np.ones(100))


def test_zero_embedding_vector():
    with pytest.raises(
        ValueError,
        match="Invalid embedding vector",
    ):
        embeddings._validate_vector(np.zeros(768))


@pytest.mark.parametrize(
    "invalid_value",
    [
        float("nan"),
        float("inf"),
        float("-inf"),
    ],
)
def test_non_finite_embedding_vector(
    invalid_value,
):
    vector = np.ones(768)
    vector[0] = invalid_value

    with pytest.raises(
        ValueError,
        match="Invalid embedding vector",
    ):
        embeddings._validate_vector(vector)


def test_empty_document_embeddings():
    result = asyncio.run(embeddings.embed_documents([]))

    assert result == []


def test_embedding_count_mismatch(monkeypatch):
    class FakeModel:
        def passage_embed(
            self,
            texts,
            batch_size,
        ):
            yield np.ones(768)

    monkeypatch.setattr(
        embeddings,
        "_load_model",
        lambda: FakeModel(),
    )

    with pytest.raises(
        ValueError,
        match="Embedding count mismatch",
    ):
        embeddings._embed_document_batch(["First", "Second"])


def test_query_embedding_normalization(
    monkeypatch,
):
    class FakeModel:
        def query_embed(self, question):
            vector = np.zeros(768)
            vector[0] = 5.0

            yield vector

    monkeypatch.setattr(
        embeddings,
        "_load_model",
        lambda: FakeModel(),
    )

    result = embeddings._embed_query_sync("PostgreSQL")

    assert result[0] == pytest.approx(1.0)
    assert sum(result) == pytest.approx(1.0)
