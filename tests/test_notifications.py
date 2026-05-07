from httpx import AsyncClient

from tests.conftest import create_debt, create_user


async def _setup_notification(client: AsyncClient) -> tuple[dict, dict, str]:
    """Create alice, bob and a debt that generates a notification for bob."""
    alice = await create_user(client, "alice@example.com", "Alice")
    bob = await create_user(client, "bob@example.com", "Bob")
    await create_debt(client, alice["headers"], bob["email"], "i_owe")
    return alice, bob, bob["headers"]


async def test_list_notifications(client: AsyncClient):
    alice, bob, bob_headers = await _setup_notification(client)
    resp = await client.get("/api/v1/notifications", headers=bob_headers)
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 1
    assert data["items"][0]["is_read"] is False


async def test_list_notifications_filter_unread(client: AsyncClient):
    alice, bob, bob_headers = await _setup_notification(client)
    resp = await client.get("/api/v1/notifications?is_read=false", headers=bob_headers)
    assert resp.json()["total"] == 1

    resp = await client.get("/api/v1/notifications?is_read=true", headers=bob_headers)
    assert resp.json()["total"] == 0


async def test_unread_count(client: AsyncClient):
    alice, bob, bob_headers = await _setup_notification(client)
    resp = await client.get("/api/v1/notifications/unread-count", headers=bob_headers)
    assert resp.status_code == 200
    assert resp.json()["unread_count"] == 1


async def test_unread_count_empty(client: AsyncClient):
    alice = await create_user(client, "alice@example.com", "Alice")
    resp = await client.get("/api/v1/notifications/unread-count", headers=alice["headers"])
    assert resp.json()["unread_count"] == 0


async def test_mark_notification_read(client: AsyncClient):
    alice, bob, bob_headers = await _setup_notification(client)
    notifs = await client.get("/api/v1/notifications", headers=bob_headers)
    notif_id = notifs.json()["items"][0]["id"]

    resp = await client.post(f"/api/v1/notifications/{notif_id}/read", headers=bob_headers)
    assert resp.status_code == 200
    assert resp.json()["is_read"] is True
    assert resp.json()["read_at"] is not None


async def test_mark_notification_read_not_found(client: AsyncClient):
    alice = await create_user(client, "alice@example.com", "Alice")
    resp = await client.post(
        "/api/v1/notifications/00000000-0000-0000-0000-000000000000/read",
        headers=alice["headers"],
    )
    assert resp.status_code == 404


async def test_mark_notification_read_wrong_user(client: AsyncClient):
    alice, bob, bob_headers = await _setup_notification(client)
    notifs = await client.get("/api/v1/notifications", headers=bob_headers)
    notif_id = notifs.json()["items"][0]["id"]

    # Alice tries to mark Bob's notification
    resp = await client.post(f"/api/v1/notifications/{notif_id}/read", headers=alice["headers"])
    assert resp.status_code == 404


async def test_read_all(client: AsyncClient):
    alice, bob, bob_headers = await _setup_notification(client)
    # Create a second debt to generate another notification
    carol = await create_user(client, "carol@example.com", "Carol")
    await create_debt(client, carol["headers"], bob["email"], "they_owe_me")

    resp = await client.get("/api/v1/notifications/unread-count", headers=bob_headers)
    assert resp.json()["unread_count"] == 2

    resp = await client.post("/api/v1/notifications/read-all", headers=bob_headers)
    assert resp.status_code == 200
    assert resp.json()["updated"] == 2

    resp = await client.get("/api/v1/notifications/unread-count", headers=bob_headers)
    assert resp.json()["unread_count"] == 0


async def test_read_all_idempotent(client: AsyncClient):
    alice, bob, bob_headers = await _setup_notification(client)
    await client.post("/api/v1/notifications/read-all", headers=bob_headers)
    resp = await client.post("/api/v1/notifications/read-all", headers=bob_headers)
    assert resp.json()["updated"] == 0
