import threading

import pytest
from starlette.websockets import WebSocketDisconnect

from app.core.database import SessionLocal
from app.models import AdminActivityLog, User
from app.services import suspension_service
from tests.conftest import PASSWORD, nepal_day, nepal_time

REASON = "Did not come to three jobs"


@pytest.fixture
def user_id(client, admin_headers):
    def find(text):
        params = {"q": text}
        (user,) = client.get("/admin/users", headers=admin_headers, params=params).json()["items"]
        return user["id"]

    return find


@pytest.fixture
def suspend(client, admin_headers, user_id):
    def suspend(email, is_suspended=True, reason=REASON):
        return client.patch(
            f"/admin/users/{user_id(email)}/suspend",
            headers=admin_headers,
            json={"is_suspended": is_suspended, "reason": reason},
        )

    return suspend


def test_a_suspended_worker_is_signed_out_and_hidden(client, worker, suspend, make_client, db):
    assert suspend("worker1@example.com").json()["is_active"] is False
    assert client.get("/providers/me", headers=worker["headers"]).status_code == 401
    assert client.get("/providers").json()["total"] == 0
    login = {"email": "worker1@example.com", "password": PASSWORD}
    assert make_client().post("/auth/login", json=login).status_code == 403

    assert suspend("worker1@example.com", False).json()["is_active"]
    assert client.get("/providers").json()["total"] == 1
    # The old session stays closed.
    assert client.get("/providers/me", headers=worker["headers"]).status_code == 401
    assert make_client().post("/auth/login", json=login).status_code == 200

    logged = db.query(AdminActivityLog).filter(AdminActivityLog.action.like("user.%"))
    first, second = logged.order_by(AdminActivityLog.created_at)
    assert first.details == {"reason": REASON, "cancelled_bookings": 0}
    assert second.action == "user.reactivate"


def test_suspending_closes_the_live_connection(client, customer_headers, suspend):
    ticket = client.post("/auth/ws-ticket", headers=customer_headers).json()["ticket"]
    with client.websocket_connect(f"/api/v1/ws?ticket={ticket}") as socket:
        suspend("asha@example.com")
        with pytest.raises(WebSocketDisconnect):
            while True:
                socket.receive_text()


@pytest.mark.parametrize("who", ["customer", "provider"])
def test_bookings_that_have_not_started_are_cancelled(
    client, act, pay, booking, worker, customer_headers, suspend, who
):
    act(booking, "accept", "provider")
    pay(booking, "cash")
    email, other = {
        "customer": ("asha@example.com", worker["headers"]),
        "provider": ("worker1@example.com", customer_headers),
    }[who]
    assert suspend(email).is_success

    seen = client.get(f"/bookings/{booking['id']}", headers=other).json()
    assert seen["status"] == "cancelled"
    assert seen["history"][-1]["by"] == "admin"
    assert "suspen" not in str(seen).lower()
    note = client.get("/notifications", headers=other).json()["items"][0]
    assert (note["type"], note["payload"]["by"]) == ("booking_cancelled", "admin")


def test_finished_work_stays(client, finished, customer_headers, suspend):
    suspend("worker1@example.com")
    seen = client.get(f"/bookings/{finished['id']}", headers=customer_headers).json()
    assert seen["status"] == "completed"
    assert "confirm" in seen["actions"]


def test_what_cannot_be_suspended(client, admin_headers, customer_headers, suspend, user_id):
    assert suspend("admin@example.com").status_code == 409
    assert suspend("asha@example.com", False).status_code == 409
    assert suspend("asha@example.com", reason=" no ").status_code == 422
    assert suspend("asha@example.com").is_success
    assert suspend("asha@example.com").status_code == 409
    url = "/admin/users/00000000-0000-0000-0000-000000000000/suspend"
    body = {"is_suspended": True, "reason": REASON}
    assert client.patch(url, headers=admin_headers, json=body).status_code == 404


def test_only_admins_can_suspend(client, customer_headers, provider_headers, user_id):
    url = f"/admin/users/{user_id('bikash')}/suspend"
    body = {"is_suspended": True, "reason": REASON}
    assert client.patch(url, headers=customer_headers, json=body).status_code == 403


def test_finding_users(client, admin_headers, customer_headers, provider_headers, suspend):
    suspend("asha@example.com")

    def names(**params):
        items = client.get("/admin/users", headers=admin_headers, params=params).json()["items"]
        return {item["full_name"] for item in items}

    assert names(active=False) == {"Asha Tamang"}
    assert names(q="BIKASH r") == {"Bikash Rai"}
    assert names(q="+977 9801112223") == {"Bikash Rai"}
    assert names(q="asha@") == {"Asha Tamang"}
    assert names(q="%") == set()
    assert names(q="\x00") == {"Asha Tamang", "Bikash Rai", None}


def test_no_booking_slips_past_a_suspension(
    client, make_client, booking_data, worker, customer_headers, db
):
    """The booking and the suspension arrive together. Whichever is first, the worker ends
    up without an open booking."""
    ids = {user.email: user.id for user in db.query(User)}
    db.rollback()
    for hour in (9, 12, 15):
        data = booking_data | {"start": nepal_time(nepal_day(4), hour)}
        barrier = threading.Barrier(2)
        answers = []

        def book(data=data, barrier=barrier, answers=answers):
            other = make_client()
            barrier.wait()
            answers.append(other.post("/bookings", headers=customer_headers, json=data))

        def suspend(barrier=barrier):
            with SessionLocal() as session:
                admin = session.get(User, ids["admin@example.com"])
                barrier.wait()
                suspension_service.suspend(session, admin, ids["worker1@example.com"], REASON)

        threads = [threading.Thread(target=book), threading.Thread(target=suspend)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()

        assert answers[0].status_code in (201, 404, 409)
        opened = client.get("/bookings?open=true", headers=customer_headers).json()
        assert opened["total"] == 0
        with SessionLocal() as session:
            admin = session.get(User, ids["admin@example.com"])
            suspension_service.reactivate(session, admin, ids["worker1@example.com"])
