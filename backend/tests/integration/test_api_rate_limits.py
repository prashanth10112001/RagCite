import pytest

from tests.fake_llm import successful_answer

pytestmark = [
    pytest.mark.integration,
    pytest.mark.security,
]


def enable_limit(
    monkeypatch,
    setting_name,
    limit=1,
):
    from app.core.config import settings

    monkeypatch.setattr(
        settings,
        "rate_limit_enabled",
        True,
    )

    monkeypatch.setattr(
        settings,
        setting_name,
        limit,
    )


def assert_rate_limited(response):
    assert response.status_code == 429

    assert int(response.headers["retry-after"]) >= 1

    data = response.json()

    assert data["detail"] == ("Too many requests. Please try again later.")

    assert data["request_id"] == (response.headers["x-request-id"])


def test_auth_rate_limit(
    client,
    create_user,
    monkeypatch,
):
    user = create_user()

    enable_limit(
        monkeypatch,
        "rate_limit_auth_per_minute",
    )

    payload = {
        "username": user["email"],
        "password": user["password"],
    }

    first = client.post(
        "/api/auth/login",
        data=payload,
    )

    second = client.post(
        "/api/auth/login",
        data=payload,
    )

    assert first.status_code == 200

    assert_rate_limited(second)


def test_search_rate_limit(
    client,
    chat_corpus,
    monkeypatch,
):
    enable_limit(
        monkeypatch,
        "rate_limit_search_per_minute",
    )

    path = f"/api/workspaces/{chat_corpus['workspace']['id']}/search"

    payload = {
        "query": "PostgreSQL",
        "mode": "hybrid",
    }

    first = client.post(
        path,
        json=payload,
        headers=chat_corpus["user"]["headers"],
    )

    second = client.post(
        path,
        json=payload,
        headers=chat_corpus["user"]["headers"],
    )

    assert first.status_code == 200

    assert_rate_limited(second)


def test_upload_rate_limit(
    client,
    create_user,
    create_workspace,
    monkeypatch,
):
    user = create_user()
    workspace = create_workspace(user)

    enable_limit(
        monkeypatch,
        "rate_limit_upload_per_minute",
    )

    path = f"/api/workspaces/{workspace['id']}/documents"

    first = client.post(
        path,
        headers=user["headers"],
        files={
            "file": (
                "first.txt",
                b"PostgreSQL database",
            ),
        },
    )

    second = client.post(
        path,
        headers=user["headers"],
        files={
            "file": (
                "second.txt",
                b"Python programming",
            ),
        },
    )

    assert first.status_code == 202

    assert_rate_limited(second)


def test_chat_rate_limit(
    client,
    chat_corpus,
    llm_providers,
    send_chat,
    monkeypatch,
):
    enable_limit(
        monkeypatch,
        "rate_limit_chat_per_minute",
    )

    primary, fallback = llm_providers

    primary.enqueue(*successful_answer("PostgreSQL is a database [1]."))

    first = send_chat(chat_corpus)

    assert first["terminal"]["status"] == "completed"

    second = client.post(
        f"/api/workspaces/{chat_corpus['workspace']['id']}/chat",
        headers=chat_corpus["user"]["headers"],
        json={
            "question": "What is PostgreSQL?",
        },
    )

    assert_rate_limited(second)

    assert primary.calls == 1
    assert fallback.calls == 0


def test_rate_limit_user_isolation(
    client,
    create_user,
    create_workspace,
    monkeypatch,
):
    first_user = create_user()
    second_user = create_user()

    first_workspace = create_workspace(first_user)
    second_workspace = create_workspace(second_user)

    enable_limit(
        monkeypatch,
        "rate_limit_search_per_minute",
    )

    def search(user, workspace):
        return client.post(
            f"/api/workspaces/{workspace['id']}/search",
            headers=user["headers"],
            json={
                "query": "PostgreSQL",
                "mode": "keyword",
            },
        )

    assert (
        search(
            first_user,
            first_workspace,
        ).status_code
        == 200
    )

    assert_rate_limited(
        search(
            first_user,
            first_workspace,
        )
    )

    assert (
        search(
            second_user,
            second_workspace,
        ).status_code
        == 200
    )


def test_disabled_rate_limiter(
    client,
    create_user,
    create_workspace,
    monkeypatch,
):
    from app.core.config import settings

    user = create_user()
    workspace = create_workspace(user)

    monkeypatch.setattr(
        settings,
        "rate_limit_enabled",
        False,
    )

    monkeypatch.setattr(
        settings,
        "rate_limit_search_per_minute",
        1,
    )

    for _ in range(3):
        response = client.post(
            f"/api/workspaces/{workspace['id']}/search",
            headers=user["headers"],
            json={
                "query": "PostgreSQL",
                "mode": "keyword",
            },
        )

        assert response.status_code == 200
