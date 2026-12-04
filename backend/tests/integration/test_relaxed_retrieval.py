import pytest

pytestmark = pytest.mark.integration


@pytest.fixture
def keyword_corpus(
    create_user,
    create_workspace,
    upload_document,
    monkeypatch,
):
    from app.core.config import settings

    monkeypatch.setattr(
        settings,
        "keyword_relaxed_search_enabled",
        True,
    )

    monkeypatch.setattr(
        settings,
        "keyword_rank_normalization",
        0,
    )

    user = create_user()
    workspace = create_workspace(user)

    documents = {
        "database.txt": (b"PostgreSQL is a relational database."),
        "indexes.txt": (b"PostgreSQL supports indexes."),
        "python.txt": (b"Python is a programming language."),
    }

    for filename, content in documents.items():
        upload_document(
            user,
            workspace,
            filename=filename,
            content=content,
        )

    return {
        "user": user,
        "workspace": workspace,
    }


def search(client, corpus, query, top_k=5):
    response = client.post(
        f"/api/workspaces/{corpus['workspace']['id']}/search",
        headers=corpus["user"]["headers"],
        json={
            "query": query,
            "mode": "keyword",
            "top_k": top_k,
        },
    )

    assert response.status_code == 200

    return response.json()["results"]


def test_strict_search_remains_default(
    client,
    keyword_corpus,
    monkeypatch,
):
    from app.core.config import settings

    monkeypatch.setattr(
        settings,
        "keyword_relaxed_search_enabled",
        False,
    )

    results = search(
        client,
        keyword_corpus,
        "PostgreSQL nonexistenttermxyz",
    )

    assert results == []


def test_relaxed_search_recovers_matches(
    client,
    keyword_corpus,
):
    results = search(
        client,
        keyword_corpus,
        "PostgreSQL nonexistenttermxyz",
    )

    assert len(results) == 2

    assert {item["filename"] for item in results} == {
        "database.txt",
        "indexes.txt",
    }

    assert [item["keyword_rank"] for item in results] == [1, 2]


def test_strict_results_retain_priority(
    client,
    keyword_corpus,
):
    results = search(
        client,
        keyword_corpus,
        "PostgreSQL database",
    )

    assert len(results) == 2

    assert results[0]["filename"] == ("database.txt")

    assert results[1]["filename"] == ("indexes.txt")

    assert len({result["chunk_id"] for result in results}) == len(results)


@pytest.mark.parametrize(
    "query",
    [
        '"PostgreSQL Python"',
        "PostgreSQL -PostgreSQL",
        "PostgreSQL OR nonexistenttermxyz",
    ],
)
def test_explicit_query_syntax_not_broadened(
    client,
    keyword_corpus,
    monkeypatch,
    query,
):
    from app.repositories import retrieval

    original = retrieval.execute_keyword_search

    queries = []

    async def track_search(*args, **kwargs):
        queries.append(kwargs["query"])

        return await original(
            *args,
            **kwargs,
        )

    monkeypatch.setattr(
        retrieval,
        "execute_keyword_search",
        track_search,
    )

    search(
        client,
        keyword_corpus,
        query,
    )

    assert queries == [query]


def test_filler_only_query(
    client,
    keyword_corpus,
):
    results = search(
        client,
        keyword_corpus,
        "what is the",
    )

    assert results == []


def test_relaxed_search_respects_top_k(
    client,
    keyword_corpus,
):
    results = search(
        client,
        keyword_corpus,
        "PostgreSQL nonexistenttermxyz",
        top_k=1,
    )

    assert len(results) == 1
    assert results[0]["keyword_rank"] == 1
