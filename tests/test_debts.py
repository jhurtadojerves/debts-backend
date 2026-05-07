import pytest
from httpx import AsyncClient

from tests.conftest import create_debt, create_user


@pytest.fixture
async def alice(client: AsyncClient) -> dict:
    return await create_user(client, "alice@example.com", "Alice")


@pytest.fixture
async def bob(client: AsyncClient) -> dict:
    return await create_user(client, "bob@example.com", "Bob")


async def test_create_debt_i_owe(client: AsyncClient, alice: dict, bob: dict):
    debt = await create_debt(client, alice["headers"], bob["email"], "i_owe", "500.00")
    assert debt["direction"] == "i_owe"
    assert debt["status"] == "pending"
    assert debt["can_confirm"] is False
    assert debt["counterparty"]["email"] == bob["email"]


async def test_create_debt_they_owe_me(client: AsyncClient, alice: dict, bob: dict):
    debt = await create_debt(client, alice["headers"], bob["email"], "they_owe_me", "300.00")
    assert debt["direction"] == "they_owe_me"
    assert debt["counterparty"]["email"] == bob["email"]


async def test_create_debt_unknown_counterparty(client: AsyncClient, alice: dict):
    debt = await create_debt(client, alice["headers"], "ghost@example.com", "i_owe")
    assert debt["counterparty"] is None


async def test_create_debt_negative_amount(client: AsyncClient, alice: dict):
    resp = await client.post("/api/v1/debts", json={
        "counterparty_email": "bob@example.com",
        "direction": "i_owe",
        "amount": "-100",
        "currency": "MXN",
        "description": "Invalid",
    }, headers=alice["headers"])
    assert resp.status_code == 422


async def test_create_debt_zero_amount(client: AsyncClient, alice: dict):
    resp = await client.post("/api/v1/debts", json={
        "counterparty_email": "bob@example.com",
        "direction": "i_owe",
        "amount": "0",
        "currency": "MXN",
        "description": "Invalid",
    }, headers=alice["headers"])
    assert resp.status_code == 422


async def test_list_debts_privacy(client: AsyncClient, alice: dict, bob: dict):
    # Bob's debt with someone else — Alice should not see it
    await create_debt(client, bob["headers"], "other@example.com", "i_owe")
    resp = await client.get("/api/v1/debts", headers=alice["headers"])
    assert resp.json()["total"] == 0


async def test_list_debts_as_counterparty(client: AsyncClient, alice: dict, bob: dict):
    # Alice owes Bob — Bob should see it
    await create_debt(client, alice["headers"], bob["email"], "i_owe")
    resp = await client.get("/api/v1/debts", headers=bob["headers"])
    assert resp.json()["total"] == 1


async def test_list_debts_filter_direction(client: AsyncClient, alice: dict, bob: dict):
    await create_debt(client, alice["headers"], bob["email"], "i_owe")
    await create_debt(client, alice["headers"], bob["email"], "they_owe_me")

    resp = await client.get("/api/v1/debts?direction=i_owe", headers=alice["headers"])
    assert resp.json()["total"] == 1

    resp = await client.get("/api/v1/debts?direction=they_owe_me", headers=alice["headers"])
    assert resp.json()["total"] == 1


async def test_list_debts_filter_status(client: AsyncClient, alice: dict, bob: dict):
    debt = await create_debt(client, alice["headers"], bob["email"], "i_owe")
    await client.post(f"/api/v1/debts/{debt['id']}/confirm", headers=bob["headers"])

    resp = await client.get("/api/v1/debts?status=confirmed", headers=alice["headers"])
    assert resp.json()["total"] == 1

    resp = await client.get("/api/v1/debts?status=pending", headers=alice["headers"])
    assert resp.json()["total"] == 0


async def test_get_debt_by_id(client: AsyncClient, alice: dict, bob: dict):
    debt = await create_debt(client, alice["headers"], bob["email"], "i_owe")
    resp = await client.get(f"/api/v1/debts/{debt['id']}", headers=alice["headers"])
    assert resp.status_code == 200
    assert resp.json()["id"] == debt["id"]


async def test_get_debt_not_found(client: AsyncClient, alice: dict):
    resp = await client.get("/api/v1/debts/00000000-0000-0000-0000-000000000000", headers=alice["headers"])
    assert resp.status_code == 404


async def test_get_debt_forbidden_for_third_party(client: AsyncClient, alice: dict, bob: dict):
    carol = await create_user(client, "carol@example.com", "Carol")
    debt = await create_debt(client, alice["headers"], bob["email"], "i_owe")
    resp = await client.get(f"/api/v1/debts/{debt['id']}", headers=carol["headers"])
    assert resp.status_code == 404


async def test_can_confirm_true_for_counterparty(client: AsyncClient, alice: dict, bob: dict):
    debt = await create_debt(client, alice["headers"], bob["email"], "i_owe")
    resp = await client.get(f"/api/v1/debts/{debt['id']}", headers=bob["headers"])
    assert resp.json()["can_confirm"] is True


async def test_confirm_debt(client: AsyncClient, alice: dict, bob: dict):
    debt = await create_debt(client, alice["headers"], bob["email"], "i_owe")
    resp = await client.post(f"/api/v1/debts/{debt['id']}/confirm", headers=bob["headers"])
    assert resp.status_code == 200
    assert resp.json()["status"] == "confirmed"
    assert resp.json()["confirmed_at"] is not None


async def test_confirm_debt_wrong_user(client: AsyncClient, alice: dict, bob: dict):
    debt = await create_debt(client, alice["headers"], bob["email"], "i_owe")
    # Alice tries to confirm her own debt
    resp = await client.post(f"/api/v1/debts/{debt['id']}/confirm", headers=alice["headers"])
    assert resp.status_code == 403


async def test_confirm_debt_already_confirmed(client: AsyncClient, alice: dict, bob: dict):
    debt = await create_debt(client, alice["headers"], bob["email"], "i_owe")
    await client.post(f"/api/v1/debts/{debt['id']}/confirm", headers=bob["headers"])
    resp = await client.post(f"/api/v1/debts/{debt['id']}/confirm", headers=bob["headers"])
    assert resp.status_code == 409


async def test_settle_debt(client: AsyncClient, alice: dict, bob: dict):
    debt = await create_debt(client, alice["headers"], bob["email"], "i_owe")
    await client.post(f"/api/v1/debts/{debt['id']}/confirm", headers=bob["headers"])
    resp = await client.patch(f"/api/v1/debts/{debt['id']}/settle", headers=alice["headers"])
    assert resp.status_code == 200
    assert resp.json()["status"] == "settled"


async def test_settle_debt_by_counterparty(client: AsyncClient, alice: dict, bob: dict):
    debt = await create_debt(client, alice["headers"], bob["email"], "i_owe")
    resp = await client.patch(f"/api/v1/debts/{debt['id']}/settle", headers=bob["headers"])
    assert resp.status_code == 200
    assert resp.json()["status"] == "settled"


async def test_settle_debt_already_settled(client: AsyncClient, alice: dict, bob: dict):
    debt = await create_debt(client, alice["headers"], bob["email"], "i_owe")
    await client.patch(f"/api/v1/debts/{debt['id']}/settle", headers=alice["headers"])
    resp = await client.patch(f"/api/v1/debts/{debt['id']}/settle", headers=alice["headers"])
    assert resp.status_code == 409


async def test_settle_debt_forbidden_third_party(client: AsyncClient, alice: dict, bob: dict):
    carol = await create_user(client, "carol@example.com", "Carol")
    debt = await create_debt(client, alice["headers"], bob["email"], "i_owe")
    resp = await client.patch(f"/api/v1/debts/{debt['id']}/settle", headers=carol["headers"])
    assert resp.status_code == 403


async def test_debt_sends_notification_to_counterparty(client: AsyncClient, alice: dict, bob: dict):
    await create_debt(client, alice["headers"], bob["email"], "i_owe")
    resp = await client.get("/api/v1/notifications", headers=bob["headers"])
    assert resp.json()["total"] == 1
    assert resp.json()["items"][0]["notification_type"] == "debt_created"


async def test_confirm_sends_notification_to_creator(client: AsyncClient, alice: dict, bob: dict):
    debt = await create_debt(client, alice["headers"], bob["email"], "i_owe")
    await client.post(f"/api/v1/debts/{debt['id']}/confirm", headers=bob["headers"])
    resp = await client.get("/api/v1/notifications", headers=alice["headers"])
    assert resp.json()["total"] == 1
    assert resp.json()["items"][0]["notification_type"] == "debt_confirmed"


async def test_confirm_debt_not_found(client: AsyncClient, alice: dict):
    resp = await client.post("/api/v1/debts/00000000-0000-0000-0000-000000000000/confirm", headers=alice["headers"])
    assert resp.status_code == 404


async def test_settle_debt_not_found(client: AsyncClient, alice: dict):
    resp = await client.patch("/api/v1/debts/00000000-0000-0000-0000-000000000000/settle", headers=alice["headers"])
    assert resp.status_code == 404

