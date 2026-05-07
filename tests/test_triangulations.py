import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.debt import Debt
from tests.conftest import create_debt, create_user


@pytest.fixture
async def three_users(client: AsyncClient) -> tuple[dict, dict, dict]:
    alice = await create_user(client, "alice@example.com", "Alice")
    bob = await create_user(client, "bob@example.com", "Bob")
    carol = await create_user(client, "carol@example.com", "Carol")
    return alice, bob, carol


@pytest.fixture
async def confirmed_cycle(client: AsyncClient, three_users: tuple) -> tuple[dict, dict, dict, list[str]]:
    """Create and confirm an A→B→C→A cycle. Returns (alice, bob, carol, ordered_debt_ids)."""
    alice, bob, carol = three_users

    # A owes B, B owes C, C owes A
    debt_ab = await create_debt(client, alice["headers"], bob["email"], "i_owe", "100.00")
    debt_bc = await create_debt(client, bob["headers"], carol["email"], "i_owe", "150.00")
    debt_ca = await create_debt(client, carol["headers"], alice["email"], "i_owe", "80.00")

    await client.post(f"/api/v1/debts/{debt_ab['id']}/confirm", headers=bob["headers"])
    await client.post(f"/api/v1/debts/{debt_bc['id']}/confirm", headers=carol["headers"])
    await client.post(f"/api/v1/debts/{debt_ca['id']}/confirm", headers=alice["headers"])

    return alice, bob, carol, [debt_ab["id"], debt_bc["id"], debt_ca["id"]]


async def test_propose_triangulation(client: AsyncClient, confirmed_cycle: tuple):
    alice, bob, carol, debt_ids = confirmed_cycle
    resp = await client.post("/api/v1/triangulations", json={"debt_ids": debt_ids}, headers=alice["headers"])
    assert resp.status_code == 201
    data = resp.json()
    assert data["status"] == "pending"
    assert len(data["debts"]) == 3
    assert data["net_settlement"] is None


async def test_propose_sends_notifications(client: AsyncClient, confirmed_cycle: tuple):
    alice, bob, carol, debt_ids = confirmed_cycle
    await client.post("/api/v1/triangulations", json={"debt_ids": debt_ids}, headers=alice["headers"])

    # Bob and Carol should receive a notification; Alice should not (she is the proposer)
    resp_bob = await client.get("/api/v1/notifications?is_read=false", headers=bob["headers"])
    resp_carol = await client.get("/api/v1/notifications?is_read=false", headers=carol["headers"])
    resp_alice = await client.get("/api/v1/notifications?is_read=false", headers=alice["headers"])

    assert any(n["notification_type"] == "triangulation_proposed" for n in resp_bob.json()["items"])
    assert any(n["notification_type"] == "triangulation_proposed" for n in resp_carol.json()["items"])
    assert not any(n["notification_type"] == "triangulation_proposed" for n in resp_alice.json()["items"])


async def test_propose_wrong_number_of_debts(client: AsyncClient, confirmed_cycle: tuple):
    alice, bob, carol, debt_ids = confirmed_cycle
    resp = await client.post("/api/v1/triangulations", json={"debt_ids": debt_ids[:2]}, headers=alice["headers"])
    assert resp.status_code == 422


async def test_propose_debts_not_confirmed(client: AsyncClient, three_users: tuple):
    alice, bob, carol = three_users
    # Unconfirmed debts
    debt_ab = await create_debt(client, alice["headers"], bob["email"], "i_owe")
    debt_bc = await create_debt(client, bob["headers"], carol["email"], "i_owe")
    debt_ca = await create_debt(client, carol["headers"], alice["email"], "i_owe")

    resp = await client.post("/api/v1/triangulations", json={
        "debt_ids": [debt_ab["id"], debt_bc["id"], debt_ca["id"]]
    }, headers=alice["headers"])
    assert resp.status_code == 400


async def test_propose_no_cycle(client: AsyncClient, three_users: tuple):
    alice, bob, carol = three_users
    # A→B, A→C, B→C — does not form a cycle
    debt_ab = await create_debt(client, alice["headers"], bob["email"], "i_owe")
    debt_ac = await create_debt(client, alice["headers"], carol["email"], "i_owe")
    debt_bc = await create_debt(client, bob["headers"], carol["email"], "i_owe")

    await client.post(f"/api/v1/debts/{debt_ab['id']}/confirm", headers=bob["headers"])
    await client.post(f"/api/v1/debts/{debt_ac['id']}/confirm", headers=carol["headers"])
    await client.post(f"/api/v1/debts/{debt_bc['id']}/confirm", headers=carol["headers"])

    resp = await client.post("/api/v1/triangulations", json={
        "debt_ids": [debt_ab["id"], debt_ac["id"], debt_bc["id"]]
    }, headers=alice["headers"])
    assert resp.status_code == 400


async def test_propose_not_participant(client: AsyncClient, confirmed_cycle: tuple):
    alice, bob, carol, debt_ids = confirmed_cycle
    outsider = await create_user(client, "outsider@example.com", "Outsider")
    resp = await client.post("/api/v1/triangulations", json={"debt_ids": debt_ids}, headers=outsider["headers"])
    assert resp.status_code == 403


async def test_get_triangulation(client: AsyncClient, confirmed_cycle: tuple):
    alice, bob, carol, debt_ids = confirmed_cycle
    create_resp = await client.post("/api/v1/triangulations", json={"debt_ids": debt_ids}, headers=alice["headers"])
    tri_id = create_resp.json()["id"]

    resp = await client.get(f"/api/v1/triangulations/{tri_id}", headers=bob["headers"])
    assert resp.status_code == 200
    assert resp.json()["id"] == tri_id


async def test_get_triangulation_not_found(client: AsyncClient, confirmed_cycle: tuple):
    alice, *_ = confirmed_cycle
    resp = await client.get("/api/v1/triangulations/00000000-0000-0000-0000-000000000000", headers=alice["headers"])
    assert resp.status_code == 404


async def test_get_triangulation_forbidden_outsider(client: AsyncClient, confirmed_cycle: tuple):
    alice, bob, carol, debt_ids = confirmed_cycle
    create_resp = await client.post("/api/v1/triangulations", json={"debt_ids": debt_ids}, headers=alice["headers"])
    tri_id = create_resp.json()["id"]

    outsider = await create_user(client, "outsider@example.com", "Outsider")
    resp = await client.get(f"/api/v1/triangulations/{tri_id}", headers=outsider["headers"])
    assert resp.status_code == 403


async def test_list_triangulations(client: AsyncClient, confirmed_cycle: tuple):
    alice, bob, carol, debt_ids = confirmed_cycle
    await client.post("/api/v1/triangulations", json={"debt_ids": debt_ids}, headers=alice["headers"])

    resp = await client.get("/api/v1/triangulations", headers=bob["headers"])
    assert resp.status_code == 200
    assert resp.json()["total"] == 1


async def test_vote_all_agree_settles(client: AsyncClient, confirmed_cycle: tuple):
    alice, bob, carol, debt_ids = confirmed_cycle
    create_resp = await client.post("/api/v1/triangulations", json={"debt_ids": debt_ids}, headers=alice["headers"])
    tri_id = create_resp.json()["id"]

    await client.post(f"/api/v1/triangulations/{tri_id}/vote", json={"vote": "agree"}, headers=alice["headers"])
    await client.post(f"/api/v1/triangulations/{tri_id}/vote", json={"vote": "agree"}, headers=bob["headers"])
    resp = await client.post(f"/api/v1/triangulations/{tri_id}/vote", json={"vote": "agree"}, headers=carol["headers"])

    data = resp.json()
    assert data["status"] == "agreed"
    assert data["net_settlement"] is not None
    assert data["settled_at"] is not None
    # All debts should be settled
    for debt in data["debts"]:
        assert debt["status"] == "settled"


async def test_vote_agree_sends_notifications(client: AsyncClient, confirmed_cycle: tuple):
    alice, bob, carol, debt_ids = confirmed_cycle
    create_resp = await client.post("/api/v1/triangulations", json={"debt_ids": debt_ids}, headers=alice["headers"])
    tri_id = create_resp.json()["id"]

    await client.post(f"/api/v1/triangulations/{tri_id}/vote", json={"vote": "agree"}, headers=alice["headers"])
    await client.post(f"/api/v1/triangulations/{tri_id}/vote", json={"vote": "agree"}, headers=bob["headers"])
    await client.post(f"/api/v1/triangulations/{tri_id}/vote", json={"vote": "agree"}, headers=carol["headers"])

    # All participants should have a settled notification
    for headers in [alice["headers"], bob["headers"], carol["headers"]]:
        resp = await client.get("/api/v1/notifications", headers=headers)
        types = [n["notification_type"] for n in resp.json()["items"]]
        assert "triangulation_settled" in types


async def test_vote_any_reject_rejects(client: AsyncClient, confirmed_cycle: tuple):
    alice, bob, carol, debt_ids = confirmed_cycle
    create_resp = await client.post("/api/v1/triangulations", json={"debt_ids": debt_ids}, headers=alice["headers"])
    tri_id = create_resp.json()["id"]

    await client.post(f"/api/v1/triangulations/{tri_id}/vote", json={"vote": "agree"}, headers=alice["headers"])
    resp = await client.post(f"/api/v1/triangulations/{tri_id}/vote", json={"vote": "reject"}, headers=bob["headers"])

    assert resp.json()["status"] == "rejected"
    # Debts should not be modified
    for debt in resp.json()["debts"]:
        assert debt["status"] == "confirmed"


async def test_vote_intermediate_notifies_pending(client: AsyncClient, confirmed_cycle: tuple):
    alice, bob, carol, debt_ids = confirmed_cycle
    create_resp = await client.post("/api/v1/triangulations", json={"debt_ids": debt_ids}, headers=alice["headers"])
    tri_id = create_resp.json()["id"]

    await client.post(f"/api/v1/triangulations/{tri_id}/vote", json={"vote": "agree"}, headers=alice["headers"])

    # Bob and Carol should have a pending-vote notification
    resp_bob = await client.get("/api/v1/notifications", headers=bob["headers"])
    types = [n["notification_type"] for n in resp_bob.json()["items"]]
    assert "triangulation_vote" in types


async def test_vote_already_voted(client: AsyncClient, confirmed_cycle: tuple):
    alice, bob, carol, debt_ids = confirmed_cycle
    create_resp = await client.post("/api/v1/triangulations", json={"debt_ids": debt_ids}, headers=alice["headers"])
    tri_id = create_resp.json()["id"]

    await client.post(f"/api/v1/triangulations/{tri_id}/vote", json={"vote": "agree"}, headers=alice["headers"])
    resp = await client.post(f"/api/v1/triangulations/{tri_id}/vote", json={"vote": "agree"}, headers=alice["headers"])
    assert resp.status_code == 409


async def test_vote_not_participant(client: AsyncClient, confirmed_cycle: tuple):
    alice, bob, carol, debt_ids = confirmed_cycle
    create_resp = await client.post("/api/v1/triangulations", json={"debt_ids": debt_ids}, headers=alice["headers"])
    tri_id = create_resp.json()["id"]

    outsider = await create_user(client, "outsider@example.com", "Outsider")
    resp = await client.post(f"/api/v1/triangulations/{tri_id}/vote", json={"vote": "agree"}, headers=outsider["headers"])
    assert resp.status_code == 403


async def test_vote_on_closed_triangulation(client: AsyncClient, confirmed_cycle: tuple):
    alice, bob, carol, debt_ids = confirmed_cycle
    create_resp = await client.post("/api/v1/triangulations", json={"debt_ids": debt_ids}, headers=alice["headers"])
    tri_id = create_resp.json()["id"]

    # Reject to close the triangulation
    await client.post(f"/api/v1/triangulations/{tri_id}/vote", json={"vote": "reject"}, headers=alice["headers"])
    resp = await client.post(f"/api/v1/triangulations/{tri_id}/vote", json={"vote": "agree"}, headers=bob["headers"])
    assert resp.status_code == 409


async def test_net_settlement_values(client: AsyncClient, confirmed_cycle: tuple):
    """A→B $100, B→C $150, C→A $80 → net: A→C $20, B→C $50."""
    alice, bob, carol, debt_ids = confirmed_cycle
    create_resp = await client.post("/api/v1/triangulations", json={"debt_ids": debt_ids}, headers=alice["headers"])
    tri_id = create_resp.json()["id"]

    await client.post(f"/api/v1/triangulations/{tri_id}/vote", json={"vote": "agree"}, headers=alice["headers"])
    await client.post(f"/api/v1/triangulations/{tri_id}/vote", json={"vote": "agree"}, headers=bob["headers"])
    resp = await client.post(f"/api/v1/triangulations/{tri_id}/vote", json={"vote": "agree"}, headers=carol["headers"])

    settlement = resp.json()["net_settlement"]
    total = sum(float(s["amount"]) for s in settlement)
    # Net transfers total must be less than gross (100+150+80=330)
    assert total < 330
    assert len(settlement) <= 2


async def test_propose_debt_ids_not_found(client: AsyncClient, confirmed_cycle: tuple):
    alice, *_ = confirmed_cycle
    fake_ids = [str(uuid.uuid4()) for _ in range(3)]
    resp = await client.post("/api/v1/triangulations", json={"debt_ids": fake_ids}, headers=alice["headers"])
    assert resp.status_code == 400


async def test_propose_debt_unregistered_counterparty(
    client: AsyncClient, db: AsyncSession, three_users: tuple
):
    alice, bob, carol = three_users
    # Create a debt against an unregistered email, then force-confirm it via DB
    resp = await client.post("/api/v1/debts", json={
        "counterparty_email": "ghost@example.com",
        "direction": "i_owe",
        "amount": "50.00",
        "currency": "MXN",
        "description": "Ghost",
    }, headers=alice["headers"])
    ghost_debt_id = resp.json()["id"]
    ghost_debt = await db.get(Debt, uuid.UUID(ghost_debt_id))
    ghost_debt.status = "confirmed"
    await db.commit()

    debt_ab = await create_debt(client, alice["headers"], bob["email"], "i_owe")
    await client.post(f"/api/v1/debts/{debt_ab['id']}/confirm", headers=bob["headers"])
    debt_bc = await create_debt(client, bob["headers"], carol["email"], "i_owe")
    await client.post(f"/api/v1/debts/{debt_bc['id']}/confirm", headers=carol["headers"])

    resp = await client.post("/api/v1/triangulations", json={
        "debt_ids": [ghost_debt_id, debt_ab["id"], debt_bc["id"]]
    }, headers=alice["headers"])
    assert resp.status_code == 400
    assert "counterparty is not a registered user" in resp.json()["detail"]


async def test_vote_triangulation_not_found(client: AsyncClient, confirmed_cycle: tuple):
    alice, *_ = confirmed_cycle
    resp = await client.post(
        "/api/v1/triangulations/00000000-0000-0000-0000-000000000000/vote",
        json={"vote": "agree"},
        headers=alice["headers"],
    )
    assert resp.status_code == 404
