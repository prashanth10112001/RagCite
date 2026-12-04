from uuid import UUID

import pytest

pytestmark = pytest.mark.integration


@pytest.fixture
def search_corpus(
    create_user,
    create_workspace,
    upload_document,
):
    user = create_user()
    workspace = create_workspace(user)

    documents = {}

    entries = {
        "postgresql.txt": (b"PostgreSQL is a relational database."),
        "authentication.txt": (b"Authentication verifies user identity."),
        "python.txt": (b"Python is a programming language."),
    }

    for filename, content in entries.items():
        documents[filename] = upload_document(
            user,
            workspace,
            filename,
            content,
        )

    return {
        "user": user,
        "workspace": workspace,
        "documents": documents,
    }


def search(client, corpus, query, mode, top_k=5):
    return client.post(
        f"/api/workspaces/{corpus['workspace']['id']}/search",
        headers=corpus["user"]["headers"],
        json={
            "query": query,
            "mode": mode,
            "top_k": top_k,
        },
    )


@pytest.mark.parametrize(
    "mode",
    ["semantic", "keyword", "hybrid"],
)
def test_search_modes(
    client,
    search_corpus,
    mode,
):
    response = search(
        client,
        search_corpus,
        "PostgreSQL",
        mode,
    )

    assert response.status_code == 200, response.text

    data = response.json()

    assert data["mode"] == mode
    assert data["result_count"] >= 1

    first = data["results"][0]

    assert first["filename"] == "postgresql.txt"

    assert "PostgreSQL" in first["content"]

    assert first["chunk_id"]
    assert first["document_id"]

    if mode in {"semantic", "hybrid"}:
        assert first["vector_score"] == (pytest.approx(1.0, abs=1e-5))

    if mode in {"keyword", "hybrid"}:
        assert first["keyword_rank"] == 1


def test_search_top_k(
    client,
    search_corpus,
):
    response = search(
        client,
        search_corpus,
        "PostgreSQL",
        "semantic",
        top_k=1,
    )

    assert response.status_code == 200

    data = response.json()

    assert data["result_count"] == 1
    assert len(data["results"]) == 1


def test_empty_keyword_results(
    client,
    search_corpus,
):
    response = search(
        client,
        search_corpus,
        "nonexistenttermxyz",
        "keyword",
    )

    assert response.status_code == 200

    data = response.json()

    assert data["result_count"] == 0
    assert data["results"] == []


def test_search_empty_workspace(
    client,
    create_user,
    create_workspace,
):
    user = create_user()
    workspace = create_workspace(user)

    corpus = {
        "user": user,
        "workspace": workspace,
    }

    response = search(
        client,
        corpus,
        "PostgreSQL",
        "hybrid",
    )

    assert response.status_code == 200

    assert response.json()["results"] == []


@pytest.mark.parametrize(
    "payload",
    [
        {"query": "", "mode": "semantic"},
        {"query": "PostgreSQL", "top_k": 0},
        {"query": "PostgreSQL", "top_k": 21},
        {"query": "PostgreSQL", "mode": "invalid"},
    ],
)
def test_search_validation(
    client,
    search_corpus,
    payload,
):
    response = client.post(
        f"/api/workspaces/{search_corpus['workspace']['id']}/search",
        headers=search_corpus["user"]["headers"],
        json=payload,
    )

    assert response.status_code == 422


@pytest.mark.security
def test_cross_user_search_denied(
    client,
    search_corpus,
    create_user,
):
    other_user = create_user()

    response = client.post(
        f"/api/workspaces/{search_corpus['workspace']['id']}/search",
        headers=other_user["headers"],
        json={
            "query": "PostgreSQL",
            "mode": "hybrid",
        },
    )

    assert response.status_code == 404


@pytest.mark.security
@pytest.mark.parametrize(
    "mode",
    ["semantic", "keyword", "hybrid"],
)
def test_retrieval_workspace_isolation(
    client,
    create_user,
    create_workspace,
    upload_document,
    mode,
):
    owner = create_user()

    first = create_workspace(
        owner,
        "First workspace",
    )

    second = create_workspace(
        owner,
        "Second workspace",
    )

    upload_document(
        owner,
        first,
        "private.txt",
        b"PostgreSQL private first workspace data.",
    )

    public = upload_document(
        owner,
        second,
        "allowed.txt",
        b"PostgreSQL allowed second workspace data.",
    )

    response = search(
        client,
        {
            "user": owner,
            "workspace": second,
        },
        "PostgreSQL",
        mode,
    )

    assert response.status_code == 200

    data = response.json()

    assert data["result_count"] == 1

    assert data["results"][0]["document_id"] == public["document_id"]

    assert "private first workspace" not in (data["results"][0]["content"])


def test_non_ready_documents_excluded(
    client,
    search_corpus,
    database_session,
):
    from app.models import Document
    from app.models.enums import DocumentStatus

    document_id = search_corpus["documents"]["postgresql.txt"]["document_id"]

    document = database_session.get(
        Document,
        UUID(document_id),
    )

    document.status = DocumentStatus.FAILED

    database_session.commit()

    response = search(
        client,
        search_corpus,
        "PostgreSQL",
        "hybrid",
    )

    assert response.status_code == 200

    assert all(
        item["document_id"] != document_id for item in response.json()["results"]
    )


def test_deleted_documents_excluded(
    client,
    search_corpus,
):
    document_id = search_corpus["documents"]["postgresql.txt"]["document_id"]

    response = client.delete(
        f"/api/documents/{document_id}",
        headers=search_corpus["user"]["headers"],
    )

    assert response.status_code == 204

    response = search(
        client,
        search_corpus,
        "PostgreSQL",
        "hybrid",
    )

    assert response.status_code == 200

    assert all(
        result["document_id"] != document_id for result in response.json()["results"]
    )


def test_search_preserves_source_metadata(
    client,
    create_user,
    create_workspace,
    upload_document,
):
    user = create_user()
    workspace = create_workspace(user)

    upload_document(
        user,
        workspace,
        "database.md",
        b"# PostgreSQL\nRelational database.",
    )

    response = search(
        client,
        {
            "user": user,
            "workspace": workspace,
        },
        "PostgreSQL",
        "hybrid",
    )

    assert response.status_code == 200

    result = response.json()["results"][0]

    assert result["source_metadata"] == {
        "heading": "PostgreSQL",
        "line_start": 1,
        "line_end": 2,
    }
