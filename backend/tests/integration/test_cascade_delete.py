from uuid import UUID

import pytest
from sqlalchemy import func, select

pytestmark = pytest.mark.integration


def count_document_chunks(session, document_id):
    from app.models import Chunk

    return session.scalar(
        select(func.count())
        .select_from(Chunk)
        .where(Chunk.document_id == UUID(document_id))
    )


def test_ingestion_persists_chunks(
    create_user,
    create_workspace,
    upload_document,
    database_session,
):
    from app.models import Chunk, Document

    user = create_user()
    workspace = create_workspace(user)

    upload = upload_document(
        user,
        workspace,
        "database.txt",
        b"PostgreSQL is a relational database.",
    )

    document_id = UUID(upload["document_id"])

    document = database_session.get(
        Document,
        document_id,
    )

    chunks = database_session.scalars(
        select(Chunk)
        .where(Chunk.document_id == document_id)
        .order_by(Chunk.chunk_index)
    ).all()

    assert document is not None
    assert document.chunk_count == len(chunks)
    assert len(chunks) >= 1

    first = chunks[0]

    assert first.chunk_index == 0
    assert "PostgreSQL" in first.content

    assert len(first.embedding) == 768
    assert first.embedding[0] == pytest.approx(1.0)

    assert first.search_vector

    assert first.source_metadata == {
        "line_start": 1,
        "line_end": 1,
    }


def test_document_delete_cascades_chunks(
    client,
    create_user,
    create_workspace,
    upload_document,
    database_session,
):
    from app.models import Document

    user = create_user()
    workspace = create_workspace(user)

    upload = upload_document(
        user,
        workspace,
    )

    document_id = upload["document_id"]

    assert (
        count_document_chunks(
            database_session,
            document_id,
        )
        > 0
    )

    database_session.rollback()

    response = client.delete(
        f"/api/documents/{document_id}",
        headers=user["headers"],
    )

    assert response.status_code == 204

    assert (
        database_session.get(
            Document,
            UUID(document_id),
        )
        is None
    )

    assert (
        count_document_chunks(
            database_session,
            document_id,
        )
        == 0
    )


def test_workspace_delete_cascades_documents(
    client,
    create_user,
    create_workspace,
    upload_document,
    database_session,
):
    from app.models import Document, Workspace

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

    response = client.delete(
        f"/api/workspaces/{workspace['id']}",
        headers=user["headers"],
    )

    assert response.status_code == 204

    assert (
        database_session.get(
            Workspace,
            UUID(workspace["id"]),
        )
        is None
    )

    for upload in [first, second]:
        document_id = upload["document_id"]

        assert (
            database_session.get(
                Document,
                UUID(document_id),
            )
            is None
        )

        assert (
            count_document_chunks(
                database_session,
                document_id,
            )
            == 0
        )


def test_workspace_delete_preserves_other_workspace(
    client,
    create_user,
    create_workspace,
    upload_document,
    database_session,
):
    from app.models import Document

    user = create_user()

    first = create_workspace(
        user,
        "Delete this workspace",
    )

    second = create_workspace(
        user,
        "Preserve this workspace",
    )

    deleted_document = upload_document(
        user,
        first,
    )

    preserved_document = upload_document(
        user,
        second,
    )

    response = client.delete(
        f"/api/workspaces/{first['id']}",
        headers=user["headers"],
    )

    assert response.status_code == 204

    assert (
        database_session.get(
            Document,
            UUID(deleted_document["document_id"]),
        )
        is None
    )

    assert (
        database_session.get(
            Document,
            UUID(preserved_document["document_id"]),
        )
        is not None
    )

    assert (
        count_document_chunks(
            database_session,
            preserved_document["document_id"],
        )
        > 0
    )
