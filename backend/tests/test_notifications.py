import pytest

from tests.conftest import submit_id


@pytest.fixture
def notes(client):
    def notes(headers):
        return client.get("/notifications", headers=headers).json()["items"]

    return notes


def _unread(client, headers):
    return client.get("/notifications/unread", headers=headers).json()["notifications"]


def test_each_step_tells_the_other_side(client, booking, customer_headers, worker, notes, db):
    def act(action, headers):
        response = client.post(f"/bookings/{booking['id']}/{action}", headers=headers)
        assert response.is_success, response.text

    act("accept", worker["headers"])
    act("choose-cash", customer_headers)
    act("cancel", customer_headers)
    assert [n["type"] for n in notes(customer_headers)] == ["booking_accepted"]
    assert [n["type"] for n in notes(worker["headers"])] == [
        "booking_cancelled",
        "booking_confirmed",
        "booking_requested",
        "id_approved",
    ]
    assert notes(customer_headers)[0]["payload"]["other_name"] == "Bikash Rai"


def test_reading(client, booking, worker, customer_headers, notes):
    headers = worker["headers"]
    requested, approved = notes(headers)
    assert _unread(client, headers) == 2

    # Someone else's notification does not exist for this person.
    url = f"/notifications/{requested['id']}/read"
    assert client.post(url, headers=customer_headers).status_code == 404
    assert _unread(client, headers) == 2

    assert client.post(url, headers=headers).status_code == 204
    assert client.post(url, headers=headers).status_code == 204
    assert [n["read_at"] is None for n in notes(headers)] == [False, True]
    assert client.post("/notifications/read-all", headers=headers).status_code == 204
    assert _unread(client, headers) == 0


def test_reading_everything_about_one_booking(client, booking, worker, notes):
    headers = worker["headers"]
    params = {"booking_id": booking["id"]}
    client.post("/notifications/read-all", headers=headers, params=params)
    assert [(n["type"], n["read_at"] is None) for n in notes(headers)] == [
        ("booking_requested", False),
        ("id_approved", True),
    ]


def test_a_rejected_id_does_not_repeat_the_reason(client, provider_headers, admin_headers, notes):
    submit_id(client, provider_headers)
    (row,) = client.get("/admin/verifications", headers=admin_headers).json()["items"]
    client.post(
        f"/admin/verifications/{row['id']}/reject",
        headers=admin_headers,
        json={"reason": "The photo is blurred"},
    )
    (note,) = notes(provider_headers)
    assert (note["type"], note["payload"]) == ("id_rejected", {})


def test_only_customers_and_workers_have_notifications(client, admin_headers):
    assert client.get("/notifications", headers=admin_headers).status_code == 403
    assert client.get("/notifications").status_code == 401
