from uuid import uuid4

import pytest

pytestmark = pytest.mark.integration


def test_create_workspace(
    create_user,
    create_workspace,
):
    user = create_user()

    workspace = create_workspace(
        user,
        "Engineering documents",
    )

    assert workspace["id"]
    assert workspace["user_id"] == user["id"]

    assert workspace["name"] == "Engineering documents"


def test_list_own_workspaces(
    client,
    create_user,
    create_workspace,
):
    user = create_user()

    first = create_workspace(user, "First")
    second = create_workspace(user, "Second")

    response = client.get(
        "/api/workspaces",
        headers=user["headers"],
    )

    assert response.status_code == 200

    workspace_ids = {workspace["id"] for workspace in response.json()}

    assert workspace_ids == {
        first["id"],
        second["id"],
    }


def test_get_owned_workspace(
    client,
    create_user,
    create_workspace,
):
    user = create_user()

    workspace = create_workspace(user)

    response = client.get(
        f"/api/workspaces/{workspace['id']}",
        headers=user["headers"],
    )

    assert response.status_code == 200

    assert response.json()["id"] == workspace["id"]


def test_delete_owned_workspace(
    client,
    create_user,
    create_workspace,
):
    user = create_user()

    workspace = create_workspace(user)

    path = f"/api/workspaces/{workspace['id']}"

    response = client.delete(
        path,
        headers=user["headers"],
    )

    assert response.status_code == 204

    response = client.get(
        path,
        headers=user["headers"],
    )

    assert response.status_code == 404


def test_workspace_not_found(
    client,
    create_user,
):
    user = create_user()

    response = client.get(
        f"/api/workspaces/{uuid4()}",
        headers=user["headers"],
    )

    assert response.status_code == 404


def test_empty_workspace_name(
    client,
    create_user,
):
    user = create_user()

    response = client.post(
        "/api/workspaces",
        json={
            "name": "",
        },
        headers=user["headers"],
    )

    assert response.status_code == 422


def test_workspace_name_too_long(
    client,
    create_user,
):
    user = create_user()

    response = client.post(
        "/api/workspaces",
        json={
            "name": "x" * 101,
        },
        headers=user["headers"],
    )

    assert response.status_code == 422


@pytest.mark.security
def test_unauthenticated_workspace_access(
    client,
):
    response = client.get("/api/workspaces")

    assert response.status_code == 401


@pytest.mark.security
def test_workspace_list_isolation(
    client,
    create_user,
    create_workspace,
):
    owner = create_user()
    other = create_user()

    create_workspace(
        owner,
        "Private workspace",
    )

    response = client.get(
        "/api/workspaces",
        headers=other["headers"],
    )

    assert response.status_code == 200
    assert response.json() == []


@pytest.mark.security
def test_cross_user_workspace_read(
    client,
    create_user,
    create_workspace,
):
    owner = create_user()
    other = create_user()

    workspace = create_workspace(owner)

    response = client.get(
        f"/api/workspaces/{workspace['id']}",
        headers=other["headers"],
    )

    assert response.status_code == 404


@pytest.mark.security
def test_cross_user_workspace_delete(
    client,
    create_user,
    create_workspace,
):
    owner = create_user()
    other = create_user()

    workspace = create_workspace(owner)

    path = f"/api/workspaces/{workspace['id']}"

    response = client.delete(
        path,
        headers=other["headers"],
    )

    assert response.status_code == 404

    response = client.get(
        path,
        headers=owner["headers"],
    )

    assert response.status_code == 200
