from httpx import AsyncClient

from tests.conftest import create_user


async def test_get_me(client: AsyncClient):
    user = await create_user(client, "me@example.com", "Me User")
    resp = await client.get("/api/v1/users/me", headers=user["headers"])
    assert resp.status_code == 200
    data = resp.json()
    assert data["email"] == "me@example.com"
    assert data["full_name"] == "Me User"
    assert data["is_active"] is True
    assert "hashed_password" not in data


async def test_get_me_unauthenticated(client: AsyncClient):
    resp = await client.get("/api/v1/users/me")
    assert resp.status_code == 401


async def test_update_full_name(client: AsyncClient):
    user = await create_user(client, "update@example.com", "Original Name")
    resp = await client.patch("/api/v1/users/me", json={"full_name": "Updated Name"}, headers=user["headers"])
    assert resp.status_code == 200
    assert resp.json()["full_name"] == "Updated Name"


async def test_update_partial_no_body(client: AsyncClient):
    user = await create_user(client, "partial@example.com", "Keep Name")
    resp = await client.patch("/api/v1/users/me", json={}, headers=user["headers"])
    assert resp.status_code == 200
    assert resp.json()["full_name"] == "Keep Name"
