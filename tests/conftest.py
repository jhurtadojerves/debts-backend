import asyncio
import os

import asyncpg
import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import settings
from app.core.database import get_db
from app.main import app
from app.models.base import Base


def _test_db_name() -> str:
    worker_id = os.environ.get("PYTEST_XDIST_WORKER", "master")
    return "debts_test" if worker_id == "master" else f"debts_test_{worker_id}"


TEST_DB_NAME = _test_db_name()
TEST_DATABASE_URL = settings.DATABASE_URL.rsplit("/", 1)[0] + f"/{TEST_DB_NAME}"

engine = create_async_engine(TEST_DATABASE_URL, poolclass=NullPool)
TestSessionLocal = async_sessionmaker(engine, expire_on_commit=False)


async def _create_test_db() -> None:
    base_dsn = settings.DATABASE_URL.rsplit("/", 1)[0].replace("postgresql+asyncpg", "postgresql")
    conn = await asyncpg.connect(base_dsn + "/postgres")
    try:
        exists = await conn.fetchval("SELECT 1 FROM pg_database WHERE datname = $1", TEST_DB_NAME)
        if not exists:
            await conn.execute(f'CREATE DATABASE "{TEST_DB_NAME}"')
    finally:
        await conn.close()


@pytest.fixture(scope="session", autouse=True)
def create_test_database():
    asyncio.run(_create_test_db())


@pytest.fixture(autouse=True)
async def setup_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest.fixture
async def db() -> AsyncSession:
    async with TestSessionLocal() as session:
        yield session


@pytest.fixture
async def client(db: AsyncSession) -> AsyncClient:
    app.dependency_overrides[get_db] = lambda: db
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c
    app.dependency_overrides.clear()


async def create_user(client: AsyncClient, email: str, full_name: str) -> dict:
    """Register a user and return tokens + headers."""
    resp = await client.post("/api/v1/auth/register", json={
        "email": email,
        "full_name": full_name,
        "password": "password123",
    })
    assert resp.status_code == 201
    data = resp.json()
    data["headers"] = {"Authorization": f"Bearer {data['access_token']}"}
    data["email"] = email
    data["full_name"] = full_name
    return data


async def create_debt(
    client: AsyncClient,
    headers: dict,
    counterparty_email: str,
    direction: str,
    amount: str = "100.00",
    description: str = "Test debt",
    currency: str = "MXN",
) -> dict:
    resp = await client.post("/api/v1/debts", json={
        "counterparty_email": counterparty_email,
        "direction": direction,
        "amount": amount,
        "currency": currency,
        "description": description,
    }, headers=headers)
    assert resp.status_code == 201
    return resp.json()
