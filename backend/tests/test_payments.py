import threading
from datetime import timedelta

import pytest
from sqlalchemy.exc import IntegrityError

from app.core.config import get_settings
from app.models import Payment
from tests.conftest import start_in


@pytest.fixture
def accepted(act, booking):
    return act(booking, "accept", "provider").json()


@pytest.fixture
def finish(client, customer_headers):
    def finish(payment, succeed=True, headers=customer_headers):
        url = f"/payments/test/{payment['id']}/finish"
        return client.post(url, headers=headers, json={"succeed": succeed})

    return finish


@pytest.fixture
def see(client, customer_headers):
    def see(booking, headers=customer_headers):
        return client.get(f"/bookings/{booking['id']}", headers=headers).json()

    return see


def _statuses(db):
    db.expire_all()
    return [p.status for p in db.query(Payment).order_by(Payment.created_at)]


def test_cash_is_paid_when_the_worker_says_so(act, pay, accepted, see, client, worker, db):
    assert accepted["payment"] is None
    paid = pay(accepted).json()
    assert (paid["method"], paid["status"], paid["amount_paisa"]) == ("cash", "pending", 60000)
    assert see(accepted)["status"] == "confirmed"
    assert act(accepted, "cash-received", "provider").status_code == 409

    start_in(db, accepted, timedelta(minutes=5))
    started = act(accepted, "start", "provider").json()
    assert set(started["actions"]) == {"complete", "cash-received"}
    assert act(accepted, "cash-received", "customer").status_code == 409
    received = act(accepted, "cash-received", "provider").json()
    assert received["status"] == "in_progress"
    assert received["payment"]["status"] == "paid"
    assert received["payment"]["verified_at"]
    assert received["actions"] == ["complete"]
    assert act(accepted, "cash-received", "provider").status_code == 409


def test_a_test_payment_confirms_the_booking_only_when_it_goes_through(
    pay, finish, accepted, see, worker, db
):
    assert see(accepted)["payment_methods"] == ["cash", "esewa", "test"]
    assert see(accepted, worker["headers"])["payment_methods"] == []
    first = pay(accepted, "test").json()
    assert first["gateway_ref"].startswith("TEST-")
    assert see(accepted)["status"] == "accepted"
    assert see(accepted, worker["headers"])["payment"] is None

    assert finish(first, succeed=False).json()["status"] == "failed"
    assert see(accepted)["status"] == "accepted"
    assert finish(first).status_code == 409

    second = pay(accepted, "test").json()
    assert finish(second).json()["status"] == "paid"
    seen = see(accepted, worker["headers"])
    assert (seen["status"], seen["payment"]["status"]) == ("confirmed", "paid")
    assert see(accepted)["payment_methods"] == []
    assert pay(accepted).status_code == 409
    assert _statuses(db) == ["failed", "paid"]


def test_choosing_again_replaces_an_unfinished_payment(pay, finish, accepted, db):
    old = pay(accepted, "test").json()
    assert pay(accepted).status_code == 201
    assert finish(old).status_code == 409
    assert _statuses(db) == ["cancelled", "pending"]


def test_a_finished_payment_after_the_booking_was_cancelled(act, pay, finish, accepted, db):
    payment = pay(accepted, "test").json()
    act(accepted, "cancel", "provider", "I am ill today")
    assert finish(payment).status_code == 409
    assert _statuses(db) == ["cancelled"]


@pytest.mark.parametrize(("method", "expected"), [("cash", "cancelled"), ("test", "refunded")])
def test_cancelling_ends_the_payment(act, pay, finish, accepted, db, method, expected):
    payment = pay(accepted, method).json()
    if method == "test":
        finish(payment)
    cancelled = act(accepted, "cancel", "customer").json()
    assert _statuses(db) == [expected]
    assert (cancelled["payment"] and cancelled["payment"]["status"]) == (
        "refunded" if method == "test" else None
    )


def test_a_payment_too_late(pay, finish, accepted, see, db):
    payment = pay(accepted, "test").json()
    start_in(db, accepted, timedelta(minutes=-1))
    assert finish(payment).status_code == 409
    assert see(accepted)["status"] == "cancelled"


def test_paying_twice_at_the_same_moment(make_client, customer_headers, accepted, db):
    barrier = threading.Barrier(2)
    codes = []

    def choose():
        client = make_client()
        barrier.wait()
        url = f"/payments/{accepted['id']}/initiate"
        codes.append(
            client.post(url, headers=customer_headers, json={"method": "cash"}).status_code
        )

    threads = [threading.Thread(target=choose) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert sorted(codes) == [201, 409]
    assert _statuses(db) == ["pending"]


def test_the_database_itself_refuses_a_second_payment(pay, accepted, db):
    pay(accepted)
    db.add(Payment(booking_id=accepted["id"], method="cash", amount_paisa=1))
    with pytest.raises(IntegrityError, match="uq_payments_one_live"):
        db.commit()


def test_test_payments_can_be_turned_off(pay, finish, accepted, see, monkeypatch):
    payment = pay(accepted, "test").json()
    monkeypatch.setattr(get_settings(), "test_payments", False)
    assert see(accepted)["payment_methods"] == ["cash"]
    assert finish(payment).status_code == 409
    assert pay(accepted, "test").status_code == 409
    assert pay(accepted).status_code == 201


def test_only_the_customer_of_the_booking_pays(
    client, make_client, pay, finish, booking, customer_data, worker, act
):
    assert pay(booking).status_code == 409  # not accepted yet
    act(booking, "accept", "provider")
    data = customer_data | {"email": "other@example.com", "phone": "9841000000"}
    token = make_client().post("/auth/register/customer", json=data).json()["access_token"]
    other = {"Authorization": f"Bearer {token}"}
    url = f"/payments/{booking['id']}/initiate"
    payment = pay(booking, "test").json()
    for headers, code in ((other, 404), (worker["headers"], 403)):
        assert client.post(url, headers=headers, json={"method": "cash"}).status_code == code
        assert finish(payment, headers=headers).status_code == code


def test_the_admin_sees_every_payment(client, pay, finish, accepted, admin_headers, worker):
    finish(pay(accepted, "test").json(), succeed=False)
    pay(accepted)
    page = client.get("/admin/payments", headers=admin_headers).json()
    assert [(p["method"], p["status"]) for p in page["items"]] == [
        ("cash", "pending"),
        ("test", "failed"),
    ]
    assert page["items"][0]["customer_name"] == "Asha Tamang"
    failed = client.get("/admin/payments?status=failed", headers=admin_headers).json()
    assert failed["total"] == 1
    assert client.get("/admin/payments", headers=worker["headers"]).status_code == 403
