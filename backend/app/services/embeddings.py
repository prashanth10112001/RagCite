import asyncio
import logging
import math
from time import perf_counter

from fastembed import TextEmbedding
from starlette.concurrency import run_in_threadpool

from app.core.config import settings


logger = logging.getLogger(__name__)

_model: TextEmbedding | None = None
_embedding_lock = asyncio.Lock()


def _load_model() -> TextEmbedding:
    global _model

    if _model is None:
        started = perf_counter()

        settings.embedding_cache_path.mkdir(
            parents=True,
            exist_ok=True,
        )

        _model = TextEmbedding(
            model_name=settings.embedding_model,
            cache_dir=str(settings.embedding_cache_path),
            threads=settings.embedding_threads,
            providers=["CPUExecutionProvider"],
        )

        logger.info(
            "embedding_model_loaded model=%s duration_ms=%s",
            settings.embedding_model,
            round((perf_counter() - started) * 1000),
        )

    return _model


def _validate_vector(vector) -> list[float]:
    values = vector.tolist()

    if len(values) != settings.embedding_dimension:
        raise ValueError("Embedding dimension mismatch")

    norm = math.sqrt(sum(value * value for value in values))

    if not math.isfinite(norm) or norm == 0:
        raise ValueError("Invalid embedding vector")

    return [value / norm for value in values]


async def initialize_embedding_model() -> None:
    async with _embedding_lock:
        await run_in_threadpool(_load_model)


def _embed_document_batch(
    texts: list[str],
) -> list[list[float]]:

    model = _load_model()

    vectors = [
        _validate_vector(vector)
        for vector in model.passage_embed(
            texts,
            batch_size=settings.embedding_batch_size,
        )
    ]

    if len(vectors) != len(texts):
        raise ValueError("Embedding count mismatch")

    return vectors


def _embed_query_sync(question: str) -> list[float]:
    model = _load_model()

    vector = next(model.query_embed(question))

    return _validate_vector(vector)


async def embed_documents(
    texts: list[str],
) -> list[list[float]]:

    if not texts:
        return []

    started = perf_counter()
    vectors = []
    batch_size = settings.embedding_batch_size

    for start in range(0, len(texts), batch_size):
        batch = texts[start : start + batch_size]

        async with _embedding_lock:
            result = await run_in_threadpool(
                _embed_document_batch,
                batch,
            )

        vectors.extend(result)

        logger.info(
            "embedding_progress chunks=%s/%s",
            len(vectors),
            len(texts),
        )

    logger.info(
        "document_embeddings_completed chunks=%s duration_ms=%s",
        len(vectors),
        round((perf_counter() - started) * 1000),
    )

    return vectors


async def embed_query(question: str) -> list[float]:
    async with _embedding_lock:
        return await run_in_threadpool(
            _embed_query_sync,
            question,
        )
