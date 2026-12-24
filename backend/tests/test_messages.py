import uuid

import pytest
from sqlalchemy import update

from app.models import Booking


@pytest.fixture
def chat(booking):
    return f"/conversations/{booking['conversation_id']}"


@pytest.fixture
def write(client, chat):
    def write(headers, body):
        return client.post(f"{chat}/messages", headers=headers, json={"body": body})

    return write


def test_a_chat(client, chat, write, customer_headers, worker, booking):
    provider_headers = worker["headers"]
    assert client.get("/conversations", headers=customer_headers).json()["items"] == []

    assert write(customer_headers, "  Is parking free?\nI have a car  ").status_code == 201
    assert write(provider_headers, "Yes").status_code == 201
    assert write(provider_headers, "Behind the house").status_code == 201

    page = client.get(f"{chat}/messages", headers=provider_headers).json()
    assert [m["body"] for m in page["items"]] == [
        "Is parking free?\nI have a car",
        "Yes",
        "Behind the house",
    ]
    assert page["has_earlier"] is False

    (row,) = client.get("/conversations", headers=customer_headers).json()["items"]
    assert row["other_name"] == "Bikash Rai"
    assert row["booking_id"] == booking["id"]
    assert row["last_message"]["body"] == "Behind the house"
    assert row["unread"] == 2
    assert row["can_send"] is True

    def unread(headers):
        return client.get("/notifications/unread", headers=headers).json()["messages"]

    assert (unread(customer_headers), unread(provider_headers)) == (2, 1)
    assert client.post(f"{chat}/read", headers=customer_headers).status_code == 204
    assert (unread(customer_headers), unread(provider_headers)) == (0, 1)
    items = client.get(f"{chat}/messages", headers=customer_headers).json()["items"]
    assert [m["read_at"] is not None for m in items] == [False, True, True]


def test_earlier_messages_load_in_pages(client, chat, write, customer_headers):
    for n in range(5):
        write(customer_headers, str(n))
    seen, before = [], None
    while True:
        params = {"limit": 2} | ({"before": before} if before else {})
        page = client.get(f"{chat}/messages", headers=customer_headers, params=params).json()
        seen = [m["body"] for m in page["items"]] + seen
        if not page["has_earlier"]:
            break
        before = page["items"][0]["id"]
    assert seen == ["0", "1", "2", "3", "4"]
    missing = client.get(
        f"{chat}/messages", headers=customer_headers, params={"before": str(uuid.uuid4())}
    )
    assert missing.status_code == 404


def test_only_the_two_sides_can_open_a_chat(
    client, chat, write, make_provider, categories, admin_headers, customer_headers
):
    write(customer_headers, "Private")
    stranger = make_provider({categories["cooking"]: 1000})
    for headers, code in ((stranger, 404), (admin_headers, 403), (None, 401)):
        assert client.get(chat, headers=headers).status_code == code
        assert client.get(f"{chat}/messages", headers=headers).status_code == code
        assert write(headers, "Hi").status_code == code
        assert client.post(f"{chat}/read", headers=headers).status_code == code
    assert client.get("/conversations", headers=stranger).json()["total"] == 0


@pytest.mark.parametrize(
    ("status", "confirmed", "open"),
    [
        ("pending", False, True),
        ("accepted", False, True),
        ("confirmed", False, True),
        ("in_progress", False, True),
        ("completed", False, True),
        ("completed", True, False),
        ("rejected", False, False),
        ("cancelled", False, False),
    ],
)
def test_chat_closes_with_the_booking(
    client, chat, write, customer_headers, worker, db, status, confirmed, open
):
    write(customer_headers, "Before")
    values = {"status": status} | (
        {"customer_confirmed_at": Booking.created_at} if confirmed else {}
    )
    db.execute(update(Booking).values(values))
    db.commit()
    assert client.get(chat, headers=customer_headers).json()["can_send"] is open
    for headers in (customer_headers, worker["headers"]):
        assert write(headers, "After").status_code == (201 if open else 409)
        # What was said stays readable.
        items = client.get(f"{chat}/messages", headers=headers).json()["items"]
        assert items[0]["body"] == "Before"


@pytest.mark.parametrize("body", ["", "   \n ", "x" * 1001, "a\x00b"])
def test_bad_messages(write, customer_headers, body):
    assert write(customer_headers, body).status_code == 422


def test_sending_is_limited_per_person(write, customer_headers, worker):
    codes = [write(customer_headers, "Hi").status_code for _ in range(41)]
    assert codes == [201] * 40 + [429]
    assert write(worker["headers"], "Hi").status_code == 201
