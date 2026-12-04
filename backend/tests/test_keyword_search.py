from app.repositories.retrieval import (
    build_relaxed_query,
)


def test_remove_question_fillers():

    result = build_relaxed_query("What is the country code for Brazil?")

    assert result == "country OR code OR brazil"


def test_deduplicate_terms():

    result = build_relaxed_query("password password security")

    assert result == "password OR security"


def test_empty_query():

    assert build_relaxed_query("") == ""


def test_only_filler_words():

    assert build_relaxed_query("What is the") == ""


def test_preserve_numeric_terms():

    result = build_relaxed_query("What is HTTP 443?")

    assert result == "http OR 443"


def test_limit_terms():

    query = " ".join(f"term{i}" for i in range(30))

    result = build_relaxed_query(query)

    assert len(result.split(" OR ")) == 20
