from uuid import uuid4

import pytest

pytestmark = [
    pytest.mark.integration,
    pytest.mark.security,
]


def test_register_user(client):
    email = f"{uuid4().hex}@example.com"

    response = client.post(
        "/api/auth/register",
        json={
            "email": email,
            "password": "SecurePassword123!",
        },
    )

    assert response.status_code == 201

    data = response.json()

    assert data["email"] == email
    assert data["id"]
    assert data["created_at"]

    assert "password" not in data
    assert "password_hash" not in data


def test_duplicate_registration(
    client,
    create_user,
):
    user = create_user()

    response = client.post(
        "/api/auth/register",
        json={
            "email": user["email"],
            "password": user["password"],
        },
    )

    assert response.status_code == 409


def test_invalid_email(client):
    response = client.post(
        "/api/auth/register",
        json={
            "email": "invalid-email",
            "password": "SecurePassword123!",
        },
    )

    assert response.status_code == 422


def test_short_password(client):
    response = client.post(
        "/api/auth/register",
        json={
            "email": "short@example.com",
            "password": "abc",
        },
    )

    assert response.status_code == 422


def test_login_success(
    client,
    create_user,
):
    user = create_user()

    response = client.post(
        "/api/auth/login",
        data={
            "username": user["email"],
            "password": user["password"],
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["access_token"]
    assert data["token_type"].lower() == "bearer"


def test_wrong_password(
    client,
    create_user,
):
    user = create_user()

    response = client.post(
        "/api/auth/login",
        data={
            "username": user["email"],
            "password": "WrongPassword123!",
        },
    )

    assert response.status_code == 401


def test_unknown_user(client):
    response = client.post(
        "/api/auth/login",
        data={
            "username": f"{uuid4().hex}@example.com",
            "password": "UnknownPassword123!",
        },
    )

    assert response.status_code == 401


def test_current_user(
    client,
    create_user,
):
    user = create_user()

    response = client.get(
        "/api/auth/me",
        headers=user["headers"],
    )

    assert response.status_code == 200

    data = response.json()

    assert data["id"] == user["id"]
    assert data["email"] == user["email"]


def test_missing_access_token(client):
    response = client.get("/api/auth/me")

    assert response.status_code == 401


def test_invalid_access_token(client):
    response = client.get(
        "/api/auth/me",
        headers={
            "Authorization": "Bearer invalid-token",
        },
    )

    assert response.status_code == 401


def test_expired_access_token(
    client,
    create_user,
):
    from datetime import UTC, datetime, timedelta

    import jwt

    from app.core.config import settings

    user = create_user()

    now = datetime.now(UTC)

    expired_token = jwt.encode(
        {
            "sub": user["id"],
            "iat": now - timedelta(hours=2),
            "exp": now - timedelta(hours=1),
        },
        settings.jwt_secret,
        algorithm=settings.jwt_algorithm,
    )

    response = client.get(
        "/api/auth/me",
        headers={
            "Authorization": (f"Bearer {expired_token}"),
        },
    )

    assert response.status_code == 401


def test_login_error_does_not_enumerate_users(
    client,
    create_user,
):
    user = create_user()

    wrong_password = client.post(
        "/api/auth/login",
        data={
            "username": user["email"],
            "password": "IncorrectPassword123!",
        },
    )

    unknown_user = client.post(
        "/api/auth/login",
        data={
            "username": f"{uuid4().hex}@example.com",
            "password": "IncorrectPassword123!",
        },
    )

    assert wrong_password.status_code == 401
    assert unknown_user.status_code == 401

    assert wrong_password.json()["detail"] == unknown_user.json()["detail"]
