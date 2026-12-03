from uuid import uuid4

from app.schemas.chat import Citation
from app.services.citations import validate_citations
from app.services.prompts import REFUSAL_MESSAGE


def make_source(index=1):

    return Citation(
        index=index,
        chunk_id=uuid4(),
        document_id=uuid4(),
        filename="test.txt",
        content=("PostgreSQL is a relational database."),
        source_metadata={
            "line_start": 1,
        },
        score=0.03,
        vector_score=0.8,
    )


def test_valid_citation():

    result = validate_citations(
        "PostgreSQL is a database [1].",
        [make_source()],
    )

    assert result.citation_valid
    assert not result.refused
    assert len(result.sources) == 1


def test_invalid_citation():

    result = validate_citations(
        "Unsupported answer [99].",
        [make_source()],
    )

    assert result.refused
    assert not result.citation_valid
    assert result.answer == REFUSAL_MESSAGE
    assert result.invalid_citations == {99}


def test_missing_citations():

    result = validate_citations(
        "Answer without citations.",
        [make_source()],
    )

    assert result.refused
    assert result.sources == []
    assert not result.citation_valid


def test_mixed_citations():

    result = validate_citations(
        "PostgreSQL is a database [1][99].",
        [make_source()],
    )

    assert not result.refused
    assert not result.citation_valid
    assert "[99]" not in result.answer
    assert "[1]" in result.answer


def test_refusal_message():

    result = validate_citations(
        REFUSAL_MESSAGE,
        [],
    )

    assert result.refused
    assert result.citation_valid
    assert result.sources == []


def test_unused_sources_removed():

    result = validate_citations(
        "Answer [2].",
        [
            make_source(1),
            make_source(2),
        ],
    )

    assert len(result.sources) == 1
    assert result.sources[0].index == 2


def test_duplicate_citations():

    result = validate_citations(
        "Database [1]. Relational database [1].",
        [make_source()],
    )

    assert result.citation_valid
    assert len(result.sources) == 1
    assert result.valid_citations == {1}


def test_empty_answer():

    result = validate_citations(
        "",
        [make_source()],
    )

    assert result.refused
    assert result.answer == REFUSAL_MESSAGE
