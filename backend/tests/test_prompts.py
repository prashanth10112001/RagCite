import json
from uuid import uuid4

from app.core.config import settings
from app.schemas.retrieval import SearchResult
from app.services.prompts import (
    build_generation_request,
    build_sources,
    source_prompt_data,
)
from app.utils.sse import sse_event


def make_result(content="PostgreSQL is a database."):

    return SearchResult(
        chunk_id=uuid4(),
        document_id=uuid4(),
        filename="test.txt",
        chunk_index=0,
        content=content,
        source_metadata={"line_start": 1},
        score=0.03,
        vector_score=0.8,
    )


def test_build_sources():

    sources = build_sources(
        [
            make_result(),
            make_result(),
        ]
    )

    assert len(sources) == 2
    assert sources[0].index == 1
    assert sources[1].index == 2


def test_duplicate_chunks_removed():

    result = make_result()

    sources = build_sources([result, result])

    assert len(sources) == 1


def test_context_limit(monkeypatch):

    monkeypatch.setattr(
        settings,
        "rag_max_context_chars",
        1000,
    )

    results = [make_result("Database " * 30) for _ in range(20)]

    sources = build_sources(results)

    serialized = json.dumps(
        [source_prompt_data(source) for source in sources],
        ensure_ascii=False,
    )

    assert len(serialized) <= 1000


def test_generation_request():

    sources = build_sources([make_result()])

    request = build_generation_request(
        question="What is PostgreSQL?",
        history=[],
        sources=sources,
    )

    assert request.messages[-1].role == "user"
    assert "What is PostgreSQL?" in (request.messages[-1].content)

    assert "test.txt" in (request.messages[-1].content)


def test_sse_encoding():

    event = sse_event(
        "token",
        text="Hello\nWorld",
    )

    assert event.startswith("data: ")
    assert event.endswith("\n\n")

    payload = json.loads(event.removeprefix("data: ").strip())

    assert payload["type"] == "token"
    assert payload["text"] == "Hello\nWorld"
