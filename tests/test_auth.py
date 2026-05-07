import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import create_access_token, create_refresh_token
from tests.conftest import create_user


@pytest.fixture
async def registered(client: AsyncClient) -> dict:
    return await create_user(client, "test@example.com", "Test User")


async def test_register_returns_tokens(client: AsyncClient):
    resp = await client.post("/api/v1/auth/register", json={
        "email": "new@example.com",
        "full_name": "New User",
        "password": "password123",
    })
    assert resp.status_code == 201
    data = resp.json()
    assert "access_token" in data
    assert "refresh_token" in data
    assert data["token_type"] == "bearer"


async def test_register_duplicate_email(client: AsyncClient, registered: dict):
    resp = await client.post("/api/v1/auth/register", json={
        "email": "test@example.com",
        "full_name": "Other",
        "password": "password123",
    })
    assert resp.status_code == 409


async def test_register_backfills_existing_debts(client: AsyncClient):
    alice = await create_user(client, "alice@example.com", "Alice")
    # Alice creates a debt against an email that does not exist yet
    resp = await client.post("/api/v1/debts", json={
        "counterparty_email": "future@example.com",
        "direction": "i_owe",
        "amount": "50.00",
        "currency": "MXN",
        "description": "Before registering",
    }, headers=alice["headers"])
    debt = resp.json()
    assert debt["counterparty"] is None

    # future registers → should backfill counterparty_id
    future = await create_user(client, "future@example.com", "Future")
    resp = await client.get(f"/api/v1/debts/{debt['id']}", headers=future["headers"])
    assert resp.status_code == 200
    assert resp.json()["counterparty"] is not None


async def test_login(client: AsyncClient, registered: dict):
    resp = await client.post("/api/v1/auth/login", json={
        "email": "test@example.com",
        "password": "password123",
    })
    assert resp.status_code == 200
    assert "access_token" in resp.json()


async def test_login_wrong_password(client: AsyncClient, registered: dict):
    resp = await client.post("/api/v1/auth/login", json={
        "email": "test@example.com",
        "password": "wrong",
    })
    assert resp.status_code == 401


async def test_login_unknown_email(client: AsyncClient):
    resp = await client.post("/api/v1/auth/login", json={
        "email": "nobody@example.com",
        "password": "password123",
    })
    assert resp.status_code == 401


async def test_refresh(client: AsyncClient, registered: dict):
    resp = await client.post("/api/v1/auth/refresh", json={
        "refresh_token": registered["refresh_token"],
    })
    assert resp.status_code == 200
    assert "access_token" in resp.json()


async def test_refresh_invalid_token(client: AsyncClient):
    resp = await client.post("/api/v1/auth/refresh", json={
        "refresh_token": "not.a.valid.token",
    })
    assert resp.status_code == 401


async def test_refresh_with_access_token_rejected(client: AsyncClient, registered: dict):
    resp = await client.post("/api/v1/auth/refresh", json={
        "refresh_token": registered["access_token"],
    })
    assert resp.status_code == 401


async def test_unauthenticated_request_rejected(client: AsyncClient):
    resp = await client.get("/api/v1/debts")
    assert resp.status_code == 401


async def test_login_inactive_user(client: AsyncClient, db: AsyncSession, registered: dict):
    from sqlalchemy import select
    from app.models.user import User
    user = await db.scalar(select(User).where(User.email == "test@example.com"))
    user.is_active = False
    await db.commit()
    resp = await client.post("/api/v1/auth/login", json={"email": "test@example.com", "password": "password123"})
    assert resp.status_code == 403


async def test_refresh_nonexistent_user(client: AsyncClient):
    token = create_refresh_token(uuid.uuid4())
    resp = await client.post("/api/v1/auth/refresh", json={"refresh_token": token})
    assert resp.status_code == 401


async def test_access_with_refresh_token(client: AsyncClient, registered: dict):
    resp = await client.get("/api/v1/debts", headers={"Authorization": f"Bearer {registered['refresh_token']}"})
    assert resp.status_code == 401


async def test_access_with_malformed_token(client: AsyncClient):
    resp = await client.get("/api/v1/debts", headers={"Authorization": "Bearer not.valid.jwt"})
    assert resp.status_code == 401


async def test_access_with_nonexistent_user_token(client: AsyncClient):
    token = create_access_token(uuid.uuid4())
    resp = await client.get("/api/v1/debts", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 401
