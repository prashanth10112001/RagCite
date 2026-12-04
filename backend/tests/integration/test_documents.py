from uuid import UUID

import pytest

from tests.fixtures import make_docx, make_pdf

pytestmark = pytest.mark.integration


@pytest.mark.parametrize(
    ("filename", "content", "file_type"),
    [
        (
            "sample.txt",
            b"PostgreSQL is a database.",
            "txt",
        ),
        (
            "sample.md",
            b"# PostgreSQL\nDatabase documentation.",
            "md",
        ),
        (
            "sample.csv",
            b"name,type\nPostgreSQL,database",
            "csv",
        ),
        (
            "sample.pdf",
            make_pdf("PostgreSQL database."),
            "pdf",
        ),
        (
            "sample.docx",
            make_docx("PostgreSQL database."),
            "docx",
        ),
    ],
)
def test_upload_supported_format(
    client,
    create_user,
    create_workspace,
    upload_document,
    filename,
    content,
    file_type,
):
    user = create_user()
    workspace = create_workspace(user)

    upload = upload_document(
        user,
        workspace,
        filename,
        content,
    )

    assert upload["duplicate"] is False

    response = client.get(
        f"/api/documents/{upload['document_id']}/status",
        headers=user["headers"],
    )

    assert response.status_code == 200

    document = response.json()

    assert document["filename"] == filename
    assert document["file_type"] == file_type
    assert document["file_size"] == len(content)
    assert document["workspace_id"] == workspace["id"]
    assert document["status"] == "ready"
    assert document["chunk_count"] >= 1
    assert document["error_reason"] is None


def test_duplicate_upload(
    create_user,
    create_workspace,
    upload_document,
):
    user = create_user()
    workspace = create_workspace(user)

    first = upload_document(
        user,
        workspace,
        "first.txt",
        b"PostgreSQL database",
    )

    second = upload_document(
        user,
        workspace,
        "renamed.txt",
        b"PostgreSQL database",
    )

    assert first["duplicate"] is False
    assert second["duplicate"] is True

    assert first["document_id"] == second["document_id"]


def test_same_content_different_workspaces(
    create_user,
    create_workspace,
    upload_document,
):
    user = create_user()

    first_workspace = create_workspace(
        user,
        "First workspace",
    )

    second_workspace = create_workspace(
        user,
        "Second workspace",
    )

    first = upload_document(
        user,
        first_workspace,
    )

    second = upload_document(
        user,
        second_workspace,
    )

    assert first["duplicate"] is False
    assert second["duplicate"] is False

    assert first["document_id"] != second["document_id"]


def test_same_filename_different_content(
    create_user,
    create_workspace,
    upload_document,
):
    user = create_user()
    workspace = create_workspace(user)

    first = upload_document(
        user,
        workspace,
        "sample.txt",
        b"PostgreSQL database",
    )

    second = upload_document(
        user,
        workspace,
        "sample.txt",
        b"Python programming",
    )

    assert first["duplicate"] is False
    assert second["duplicate"] is False

    assert first["document_id"] != second["document_id"]


def test_list_workspace_documents(
    client,
    create_user,
    create_workspace,
    upload_document,
):
    user = create_user()
    workspace = create_workspace(user)

    first = upload_document(
        user,
        workspace,
        "first.txt",
        b"PostgreSQL database",
    )

    second = upload_document(
        user,
        workspace,
        "second.txt",
        b"Python programming",
    )

    response = client.get(
        f"/api/workspaces/{workspace['id']}/documents",
        headers=user["headers"],
    )

    assert response.status_code == 200

    assert {document["id"] for document in response.json()} == {
        first["document_id"],
        second["document_id"],
    }


def test_delete_document(
    client,
    create_user,
    create_workspace,
    upload_document,
):
    user = create_user()
    workspace = create_workspace(user)

    document = upload_document(
        user,
        workspace,
    )

    document_id = document["document_id"]

    response = client.delete(
        f"/api/documents/{document_id}",
        headers=user["headers"],
    )

    assert response.status_code == 204

    response = client.get(
        f"/api/documents/{document_id}/status",
        headers=user["headers"],
    )

    assert response.status_code == 404


@pytest.mark.parametrize(
    ("filename", "content", "expected_status"),
    [
        ("sample.exe", b"Invalid", 415),
        ("sample.txt", b"", 400),
        ("sample.pdf", b"Not a PDF", 415),
        ("sample.docx", b"Not a DOCX", 415),
        ("sample.txt", b"\xff\xfe", 415),
    ],
)
def test_invalid_upload(
    client,
    create_user,
    create_workspace,
    filename,
    content,
    expected_status,
):
    user = create_user()
    workspace = create_workspace(user)

    response = client.post(
        f"/api/workspaces/{workspace['id']}/documents",
        headers=user["headers"],
        files={
            "file": (filename, content),
        },
    )

    assert response.status_code == expected_status

    response = client.get(
        f"/api/workspaces/{workspace['id']}/documents",
        headers=user["headers"],
    )

    assert response.status_code == 200
    assert response.json() == []


def test_ingestion_without_extractable_text(
    client,
    create_user,
    create_workspace,
    upload_document,
):
    user = create_user()
    workspace = create_workspace(user)

    upload = upload_document(
        user,
        workspace,
        filename="blank.txt",
        content=b"   \n\n",
        expect_ready=False,
    )

    response = client.get(
        f"/api/documents/{upload['document_id']}/status",
        headers=user["headers"],
    )

    assert response.status_code == 200

    document = response.json()

    assert document["status"] == "failed"
    assert document["error_reason"]
    assert document["chunk_count"] == 0


def test_embedding_failure(
    client,
    create_user,
    create_workspace,
    upload_document,
    monkeypatch,
):
    from app.services import ingestion

    async def fail_embeddings(texts):
        raise RuntimeError("Simulated embedding failure")

    monkeypatch.setattr(
        ingestion,
        "embed_documents",
        fail_embeddings,
    )

    user = create_user()
    workspace = create_workspace(user)

    upload = upload_document(
        user,
        workspace,
        expect_ready=False,
    )

    response = client.get(
        f"/api/documents/{upload['document_id']}/status",
        headers=user["headers"],
    )

    assert response.status_code == 200

    document = response.json()

    assert document["status"] == "failed"
    assert document["chunk_count"] == 0
    assert document["error_reason"]


@pytest.mark.security
def test_cross_user_document_status(
    client,
    create_user,
    create_workspace,
    upload_document,
):
    owner = create_user()
    other = create_user()

    workspace = create_workspace(owner)

    upload = upload_document(
        owner,
        workspace,
    )

    response = client.get(
        f"/api/documents/{upload['document_id']}/status",
        headers=other["headers"],
    )

    assert response.status_code == 404


@pytest.mark.security
def test_cross_user_document_delete(
    client,
    create_user,
    create_workspace,
    upload_document,
):
    owner = create_user()
    other = create_user()

    workspace = create_workspace(owner)

    upload = upload_document(
        owner,
        workspace,
    )

    response = client.delete(
        f"/api/documents/{upload['document_id']}",
        headers=other["headers"],
    )

    assert response.status_code == 404

    response = client.get(
        f"/api/documents/{upload['document_id']}/status",
        headers=owner["headers"],
    )

    assert response.status_code == 200


@pytest.mark.security
def test_cross_user_document_upload(
    client,
    create_user,
    create_workspace,
):
    owner = create_user()
    other = create_user()

    workspace = create_workspace(owner)

    response = client.post(
        f"/api/workspaces/{workspace['id']}/documents",
        headers=other["headers"],
        files={
            "file": (
                "sample.txt",
                b"Unauthorized upload",
            ),
        },
    )

    assert response.status_code == 404


@pytest.mark.security
def test_cross_user_document_list(
    client,
    create_user,
    create_workspace,
):
    owner = create_user()
    other = create_user()

    workspace = create_workspace(owner)

    response = client.get(
        f"/api/workspaces/{workspace['id']}/documents",
        headers=other["headers"],
    )

    assert response.status_code == 404


@pytest.mark.security
def test_unauthenticated_upload(
    client,
    create_user,
    create_workspace,
):
    owner = create_user()
    workspace = create_workspace(owner)

    response = client.post(
        f"/api/workspaces/{workspace['id']}/documents",
        files={
            "file": (
                "sample.txt",
                b"Unauthorized upload",
            ),
        },
    )

    assert response.status_code == 401


@pytest.mark.parametrize(
    "status_name",
    ["QUEUED", "PROCESSING"],
)
def test_delete_active_document(
    client,
    create_user,
    create_workspace,
    upload_document,
    database_session,
    status_name,
):
    from app.models import Document
    from app.models.enums import DocumentStatus

    user = create_user()
    workspace = create_workspace(user)

    upload = upload_document(user, workspace)

    document = database_session.get(
        Document,
        UUID(upload["document_id"]),
    )

    document.status = getattr(
        DocumentStatus,
        status_name,
    )

    database_session.commit()

    response = client.delete(
        f"/api/documents/{upload['document_id']}",
        headers=user["headers"],
    )

    assert response.status_code == 409
