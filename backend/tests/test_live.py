import uuid
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select, update
from starlette.websockets import WebSocketDisconnect

from app.models import Booking, User
from app.routers import ws
from app.websocket import manager as manager_module
from app.websocket import tickets as tickets_module
from app.websocket.events import EventType, push
from app.websocket.manager import manager


class Live:
    """A page that is open in someone's browser."""

    def __init__(self, socket):
        self.socket = socket

    def events(self, *, about=None):
        """Everything sent so far. The answer to a ping comes after it, so this
        never waits for an event that is not coming."""
        self.socket.send_json({"type": "ping"})
        seen = []
        while (event := self.socket.receive_json())["type"] != "pong":
            if about is None or event["type"] == about:
                seen.append(event)
        return seen


@pytest.fixture
def connect(make_client):
    @contextmanager
    def connect(headers):
        client = make_client()
        ticket = client.post("/auth/ws-ticket", headers=headers).json()["ticket"]
        with client.websocket_connect(f"/api/v1/ws?ticket={ticket}") as socket:
            live = Live(socket)
            live.events()
            yield live

    return connect


def _refused(client, ticket):
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect(f"/api/v1/ws?ticket={ticket}"):
            pass
    return True


def test_a_ticket_works_once(client, customer_headers):
    ticket = client.post("/auth/ws-ticket", headers=customer_headers).json()["ticket"]
    with client.websocket_connect(f"/api/v1/ws?ticket={ticket}"):
        pass
    assert _refused(client, ticket)


def test_bad_tickets_are_refused(client, customer_headers, admin_headers, monkeypatch):
    assert client.post("/auth/ws-ticket").status_code == 401
    assert _refused(client, "")
    assert _refused(client, "made-up")
    # Nothing is sent live to administrators.
    assert _refused(client, client.post("/auth/ws-ticket", headers=admin_headers).json()["ticket"])
    monkeypatch.setattr(tickets_module, "LIFETIME_SECONDS", 0)
    late = client.post("/auth/ws-ticket", headers=customer_headers).json()["ticket"]
    assert _refused(client, late)


def test_a_ticket_does_not_outlive_its_session(make_client, customer_data):
    client = make_client()
    token = client.post("/auth/register/customer", json=customer_data).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    ticket = client.post("/auth/ws-ticket", headers=headers).json()["ticket"]
    client.post("/auth/logout")
    assert _refused(client, ticket)


def test_logging_out_ends_the_connection(make_client, customer_data, connect):
    client = make_client()
    token = client.post("/auth/register/customer", json=customer_data).json()["access_token"]
    with connect({"Authorization": f"Bearer {token}"}) as live:
        client.post("/auth/logout")
        with pytest.raises(WebSocketDisconnect):
            live.socket.receive_json()


def test_suspension_ends_the_connection(connect, customer_headers, db, monkeypatch):
    monkeypatch.setattr(ws, "SESSION_CHECK_SECONDS", 0.05)
    with connect(customer_headers) as live:
        db.execute(update(User).values(is_active=False))
        db.commit()
        with pytest.raises(WebSocketDisconnect):
            live.socket.receive_json()


@pytest.mark.parametrize("text", ["not json", "[]", "null", "{}", '{"type": "typing"}'])
def test_nonsense_ends_the_connection(connect, customer_headers, text):
    with connect(customer_headers) as live:
        live.socket.send_text(text)
        with pytest.raises(WebSocketDisconnect):
            live.socket.receive_json()


def test_connections_per_person_are_limited(client, connect, customer_headers, monkeypatch):
    monkeypatch.setattr(manager_module, "MAX_PER_USER", 1)
    with connect(customer_headers):
        ticket = client.post("/auth/ws-ticket", headers=customer_headers).json()["ticket"]
        assert _refused(client, ticket)
    with connect(customer_headers):
        pass


def test_booking_changes_reach_both_sides(client, connect, customer_headers, worker, booking_data):
    with connect(customer_headers) as customer, connect(worker["headers"]) as provider:
        booking = client.post("/bookings", headers=customer_headers, json=booking_data).json()
        note, created = provider.events()
        assert created == {"type": "booking.created", "booking_id": booking["id"]}
        assert note["notification"]["type"] == "booking_requested"
        assert note["notification"]["payload"] == {
            "booking_id": booking["id"],
            "service": "Cooking",
            "start": booking["start"].replace("Z", "+00:00"),
            "other_name": "Asha Tamang",
            "by": "customer",
        }
        assert customer.events() == []

        client.post(f"/bookings/{booking['id']}/accept", headers=worker["headers"])
        change = {
            "type": "booking.status_changed",
            "booking_id": booking["id"],
            "status": "accepted",
        }
        note, *rest = customer.events()
        assert note["notification"]["type"] == "booking_accepted"
        assert rest == [change]
        # The worker made the change, so they need no notification of it.
        assert provider.events() == [change]


def test_other_people_hear_nothing(client, connect, make_provider, categories, booking, worker):
    stranger = make_provider({categories["cooking"]: 1000})
    with connect(stranger) as live:
        client.post(f"/bookings/{booking['id']}/accept", headers=worker["headers"])
        url = f"/conversations/{booking['conversation_id']}/messages"
        client.post(url, headers=worker["headers"], json={"body": "Hello"})
        assert live.events() == []


def test_nothing_is_sent_when_the_change_is_not_saved(connect, customer_headers, db):
    user_id = db.scalar(select(User.id))
    with connect(customer_headers) as live:
        push(db, [user_id], EventType.BOOKING_CREATED)
        db.rollback()
        db.scalar(select(User.id))
        db.commit()
        assert live.events() == []
        push(db, [user_id], EventType.BOOKING_CREATED)
        assert live.events() == []
        db.scalar(select(User.id))
        db.commit()
        assert live.events() == [{"type": "booking.created"}]


def test_messages_and_receipts_arrive_live(client, connect, customer_headers, worker, booking):
    url = f"/conversations/{booking['conversation_id']}"
    with connect(customer_headers) as customer, connect(worker["headers"]) as provider:
        customer.events()
        sent = client.post(
            f"{url}/messages", headers=customer_headers, json={"body": "Is there parking?"}
        ).json()
        expected = [{"type": "message.new", "message": sent, "sender_name": "Asha Tamang"}]
        assert provider.events() == expected
        assert customer.events() == expected  # for the sender's other tabs

        client.post(f"{url}/read", headers=worker["headers"])
        (receipt,) = customer.events()
        assert receipt["type"] == "message.read"
        assert receipt["conversation_id"] == booking["conversation_id"]
        assert receipt["reader_id"] != sent["sender_id"]
        provider.events()
        client.post(f"{url}/read", headers=worker["headers"])
        assert customer.events() == []  # nothing new was read


def test_presence(client, connect, customer_headers, worker, booking):
    url = f"/conversations/{booking['conversation_id']}"

    def seen():
        chat = client.get(url, headers=customer_headers).json()
        return chat["other_online"], chat["other_last_seen_at"] is not None

    assert seen() == (False, False)
    with connect(customer_headers) as customer:
        with connect(worker["headers"]):
            (event,) = customer.events(about="presence.changed")
            assert event["online"] is True
            assert seen() == (True, False)
            with connect(worker["headers"]):
                pass
            # Closing one of two tabs does not make them offline.
            assert all(e["online"] for e in customer.events(about="presence.changed"))
        (event,) = customer.events(about="presence.changed")
        assert event["online"] is False
        assert event["last_seen_at"]
        assert seen() == (False, True)


def test_presence_is_hidden_after_the_booking(client, connect, customer_headers, worker, booking):
    client.post(f"/bookings/{booking['id']}/reject", headers=worker["headers"])
    with connect(customer_headers) as customer, connect(worker["headers"]):
        assert customer.events(about="presence.changed") == []
        url = f"/conversations/{booking['conversation_id']}"
        chat = client.get(url, headers=customer_headers).json()
        assert (chat["other_online"], chat["other_last_seen_at"]) == (False, None)


def test_typing(client, connect, customer_headers, worker, booking, monkeypatch):
    chat = booking["conversation_id"]
    typing = {"type": "typing", "conversation_id": chat}
    with connect(customer_headers) as customer, connect(worker["headers"]) as provider:
        customer.events()
        customer.socket.send_json(typing)
        customer.socket.send_json(typing)  # too soon after the first
        assert customer.events() == []
        assert provider.events() == [typing]

        monkeypatch.setattr(ws, "TYPING_EVERY_SECONDS", 0)
        customer.socket.send_json(typing | {"conversation_id": str(uuid.uuid4())})
        assert customer.events() == []
        client.post(f"/bookings/{booking['id']}/reject", headers=worker["headers"])
        customer.socket.send_json(typing)
        customer.events()
        assert provider.events(about="typing") == []


def test_overdue_requests_are_announced(client, connect, customer_headers, worker, booking, db):
    old = datetime.now(UTC) - timedelta(hours=25)
    db.execute(update(Booking).values(created_at=old))
    db.commit()
    with connect(customer_headers) as customer, connect(worker["headers"]) as provider:
        client.get("/notifications/unread", headers=customer_headers)
        for live in (customer, provider):
            (note,) = live.events(about="notification.new")
            assert note["notification"]["type"] == "booking_cancelled"
            assert note["notification"]["payload"]["by"] is None


def test_nobody_is_left_connected():
    assert not manager._connections
