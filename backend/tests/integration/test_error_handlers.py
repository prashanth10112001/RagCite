import json

import pytest
from sqlalchemy.exc import SQLAlchemyError
from starlette.requests import Request

pytestmark = [
    pytest.mark.integration,
    pytest.mark.security,
]


def test_api_security_headers(client):
    response = client.get("/api/auth/me")

    assert response.status_code == 401

    headers = response.headers

    assert headers["x-content-type-options"] == "nosniff"
    assert headers["x-frame-options"] == "DENY"
    assert headers["referrer-policy"] == "no-referrer"

    assert headers["cache-control"] == "no-store"
    assert headers["x-request-id"]


def test_request_ids_are_unique(client):
    first = client.get("/health")
    second = client.get("/health")

    assert first.headers["x-request-id"] != (second.headers["x-request-id"])


def test_validation_errors_hide_submitted_input(
    client,
):
    password = "xZ!9q"

    response = client.post(
        "/api/auth/register",
        json={
            "email": "test@example.com",
            "password": password,
        },
    )

    assert response.status_code == 422

    data = response.json()

    assert data["request_id"] == (response.headers["x-request-id"])

    assert data["detail"]

    for error in data["detail"]:
        assert set(error) == {
            "loc",
            "msg",
            "type",
        }

        assert "input" not in error
        assert "ctx" not in error

    assert password not in response.text


def test_database_errors_are_sanitized(
    client,
    create_user,
    monkeypatch,
):
    from app.api import dependencies

    user = create_user()

    async def fail_database(*args, **kwargs):
        raise SQLAlchemyError("SENSITIVE_DATABASE_ERROR_TEST_MARKER")

    monkeypatch.setattr(
        dependencies.users,
        "get_user_by_id",
        fail_database,
    )

    response = client.get(
        "/api/auth/me",
        headers=user["headers"],
    )

    assert response.status_code == 503

    assert response.json()["detail"] == ("Database operation unavailable")

    assert "SENSITIVE_DATABASE_ERROR_TEST_MARKER" not in response.text


def test_unexpected_error_handler_is_sanitized(
    client,
):
    from app.core.error_handlers import (
        unexpected_exception_handler,
    )

    request = Request(
        {
            "type": "http",
            "method": "GET",
            "path": "/api/example",
            "headers": [],
            "state": {
                "request_id": "test-request-id",
            },
        }
    )

    response = client.portal.call(
        unexpected_exception_handler,
        request,
        RuntimeError("SENSITIVE_INTERNAL_ERROR_TEST_MARKER"),
    )

    assert response.status_code == 500

    assert json.loads(response.body) == {
        "detail": "An unexpected error occurred",
        "request_id": "test-request-id",
    }


def test_http_error_request_id_matches_header(
    client,
    create_user,
):
    from uuid import uuid4

    user = create_user()

    response = client.get(
        f"/api/workspaces/{uuid4()}",
        headers=user["headers"],
    )

    assert response.status_code == 404

    assert response.json()["request_id"] == (response.headers["x-request-id"])
