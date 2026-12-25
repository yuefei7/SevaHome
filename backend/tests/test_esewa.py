import base64
import hashlib
import hmac
from datetime import timedelta

import httpx
import pytest

from app.core.config import get_settings
from app.core.headers import SecurityHeaders
from app.main import app
from app.models import Payment
from app.services import esewa_service
from tests.conftest import start_in


@pytest.fixture
def esewa(monkeypatch):
    """Stands in for eSewa. It answers with `status`, or as `answer` says."""

    class Esewa:
        status = "COMPLETE"
        amount = "600.0"
        answer = None
        asked = []

        def get(self, url, params, **options):
            self.asked.append(params)
            if self.answer:
                return self.answer()
            return httpx.Response(
                200, json={**params, "status": self.status, "total_amount": self.amount}
            )

    fake = Esewa()
    fake.asked = []
    monkeypatch.setattr("app.services.esewa_service.httpx.get", fake.get)
    return fake


@pytest.fixture
def accepted(act, booking):
    return act(booking, "accept", "provider").json()


@pytest.fixture
def check(client, customer_headers):
    def check(payment, headers=customer_headers):
        return client.post(f"/payments/esewa/{payment['id']}/check", headers=headers)

    return check


@pytest.fixture
def see(client, customer_headers):
    def see(booking, headers=customer_headers):
        return client.get(f"/bookings/{booking['id']}", headers=headers).json()

    return see


def _payments(db):
    db.expire_all()
    rows = db.query(Payment).order_by(Payment.created_at)
    return [(row.method.value, row.status.value) for row in rows]


def test_the_form_is_signed_for_the_saved_price(pay, accepted):
    payment = pay(accepted, "esewa").json()
    fields = payment["form"]["fields"]
    assert payment["form"]["url"].startswith("https://rc-epay.esewa.com.np/")
    assert (fields["total_amount"], fields["product_code"]) == ("600", "EPAYTEST")
    assert fields["transaction_uuid"] == payment["gateway_ref"]
    page = f"https://sewa.example/customer/bookings/{accepted['id']}/esewa/{payment['id']}"
    assert fields["success_url"] == fields["failure_url"] == page

    assert fields["signed_field_names"] == "total_amount,transaction_uuid,product_code"
    message = f"total_amount=600,transaction_uuid={payment['gateway_ref']},product_code=EPAYTEST"
    digest = hmac.new(esewa_service.SECRET_KEY.encode(), message.encode(), hashlib.sha256).digest()
    assert fields["signature"] == base64.b64encode(digest).decode()
    assert pay(accepted, "test").json()["form"] is None


def test_the_booking_is_confirmed_only_when_esewa_says_so(
    pay, check, accepted, see, worker, esewa, db
):
    payment = pay(accepted, "esewa").json()
    assert see(accepted)["status"] == "accepted"
    assert see(accepted)["unfinished_payment"]["id"] == payment["id"]
    assert see(accepted, worker["headers"])["unfinished_payment"] is None

    esewa.status = "PENDING"
    assert check(payment).json()["status"] == "pending"
    assert see(accepted)["status"] == "accepted"

    esewa.status = "COMPLETE"
    assert check(payment).json()["status"] == "paid"
    seen = see(accepted, worker["headers"])
    assert (seen["status"], seen["payment"]["method"]) == ("confirmed", "esewa")
    assert see(accepted)["unfinished_payment"] is None
    asked = {
        "product_code": "EPAYTEST",
        "total_amount": "600",
        "transaction_uuid": payment["gateway_ref"],
    }
    assert esewa.asked == [asked, asked]

    assert check(payment).json()["status"] == "paid"  # such as reloading the page
    assert len(esewa.asked) == 2
    assert _payments(db) == [("esewa", "paid")]


@pytest.mark.parametrize("status", ["NOT_FOUND", "CANCELED", "FULL_REFUND"])
def test_a_payment_that_did_not_go_through(pay, check, accepted, see, esewa, status):
    payment = pay(accepted, "esewa").json()
    esewa.status = status
    assert check(payment).json()["status"] == "failed"
    seen = see(accepted)
    assert (seen["status"], seen["unfinished_payment"]) == ("accepted", None)
    assert pay(accepted).status_code == 201


@pytest.mark.parametrize(
    "answer",
    [
        {"total_amount": "1.0"},
        {"total_amount": None},
        {"transaction_uuid": "SEWA-SOMEONE-ELSE"},
        {"product_code": "OTHER"},
    ],
)
def test_an_answer_about_another_payment_confirms_nothing(pay, check, accepted, see, esewa, answer):
    payment = pay(accepted, "esewa").json()
    right = {
        "status": "COMPLETE",
        "total_amount": 600.0,
        "transaction_uuid": payment["gateway_ref"],
        "product_code": "EPAYTEST",
    }
    esewa.answer = lambda: httpx.Response(200, json=right | answer)
    assert check(payment).json()["status"] == "pending"
    assert see(accepted)["status"] == "accepted"
    esewa.answer = lambda: httpx.Response(200, json=right)
    assert check(payment).json()["status"] == "paid"


@pytest.mark.parametrize(
    ("paisa", "sent", "answered"),
    [(60000, "600", "600.0"), (123450, "1234.50", "1,234.5"), (5, "0.05", 0.05)],
)
def test_amounts_are_written_and_read_in_rupees(esewa, paisa, sent, answered):
    esewa.amount = answered
    assert esewa_service.ask("SEWA-1", paisa) == esewa_service.Answer.PAID
    assert esewa.asked[0]["total_amount"] == sent


def _unreachable():
    raise httpx.ConnectTimeout("too slow")


@pytest.mark.parametrize(
    "answer",
    [
        _unreachable,
        lambda: httpx.Response(502, text="<html>Bad gateway</html>"),
        lambda: httpx.Response(200, json={"code": 0, "error_message": "Service is unavailable"}),
        lambda: httpx.Response(200, json=[]),
    ],
)
def test_when_esewa_does_not_answer(pay, check, accepted, see, esewa, db, answer):
    payment = pay(accepted, "esewa").json()
    esewa.answer = answer
    response = check(payment)
    assert response.status_code == 503
    assert "could not reach eSewa" in response.json()["detail"]
    assert _payments(db) == [("esewa", "pending")]
    # Cash still works.
    assert pay(accepted).status_code == 201
    assert _payments(db) == [("esewa", "cancelled"), ("cash", "pending")]


def test_a_slow_esewa_cannot_hold_up_the_whole_site(pay, check, accepted, esewa):
    payment = pay(accepted, "esewa").json()
    for _ in range(4):
        assert esewa_service._calls.acquire(blocking=False)
    try:
        assert check(payment).status_code == 503
    finally:
        esewa_service._calls.release(4)
    assert check(payment).json()["status"] == "paid"


def test_choosing_cash_after_paying_with_esewa_does_not_charge_twice(pay, accepted, see, esewa, db):
    pay(accepted, "esewa")
    response = pay(accepted)
    assert response.status_code == 409
    assert "already received" in response.json()["detail"]
    assert see(accepted)["status"] == "confirmed"
    assert _payments(db) == [("esewa", "paid")]


def test_paying_in_an_old_tab_confirms_a_booking_that_still_waits(
    pay, check, accepted, see, esewa, db
):
    esewa.status = "NOT_FOUND"
    old = pay(accepted, "esewa").json()
    assert check(old).json()["status"] == "failed"
    pay(accepted, "test")
    esewa.status = "COMPLETE"
    assert check(old).json()["status"] == "paid"
    assert see(accepted)["status"] == "confirmed"
    assert _payments(db) == [("esewa", "paid"), ("test", "cancelled")]


def test_paying_in_an_old_tab_after_choosing_cash_is_given_back(
    pay, check, accepted, see, esewa, db
):
    esewa.status = "PENDING"
    old = pay(accepted, "esewa").json()
    pay(accepted)
    esewa.status = "COMPLETE"
    assert check(old).json()["status"] == "refunded"
    seen = see(accepted)
    assert (seen["status"], seen["payment"]["method"]) == ("confirmed", "cash")
    assert _payments(db) == [("esewa", "refunded"), ("cash", "pending")]


@pytest.mark.parametrize("ended_by", ["cancelling", "time"])
def test_paying_for_a_booking_that_has_ended_is_given_back(
    act, pay, check, accepted, see, esewa, db, ended_by
):
    payment = pay(accepted, "esewa").json()
    if ended_by == "cancelling":
        act(accepted, "cancel", "provider", "I am ill today")
    else:
        start_in(db, accepted, timedelta(minutes=-1))
    assert check(payment).json()["status"] == "refunded"
    assert see(accepted)["status"] == "cancelled"


def test_cancelling_gives_back_an_esewa_payment(act, pay, check, accepted, esewa, db):
    check(pay(accepted, "esewa").json())
    act(accepted, "cancel", "customer")
    assert _payments(db) == [("esewa", "refunded")]


def test_turning_test_payments_off_turns_the_sandbox_off(
    pay, check, accepted, see, esewa, monkeypatch
):
    def form_rule():
        rules = SecurityHeaders(app).policy.split("; ")
        return next(rule for rule in rules if rule.startswith("form-action"))

    payment = pay(accepted, "esewa").json()
    assert "https://rc-epay.esewa.com.np" in form_rule()
    monkeypatch.setattr(get_settings(), "test_payments", False)
    assert form_rule() == "form-action 'self'"
    assert see(accepted)["payment_methods"] == ["cash"]
    assert pay(accepted, "esewa").status_code == 409
    assert check(payment).json()["status"] == "refunded"
    assert see(accepted)["status"] == "accepted"


def test_only_the_customer_who_pays_can_check(
    make_client, customer_data, pay, check, accepted, worker, esewa, db
):
    payment = pay(accepted, "esewa").json()
    data = customer_data | {"email": "other@example.com", "phone": "9841000000"}
    token = make_client().post("/auth/register/customer", json=data).json()["access_token"]
    assert check(payment, {"Authorization": f"Bearer {token}"}).status_code == 404
    assert check(payment, worker["headers"]).status_code == 403
    assert esewa.asked == []
    assert _payments(db) == [("esewa", "pending")]


def test_the_pretend_payment_page_cannot_finish_an_esewa_payment(
    client, customer_headers, pay, accepted, see
):
    payment = pay(accepted, "esewa").json()
    url = f"/payments/test/{payment['id']}/finish"
    assert client.post(url, headers=customer_headers, json={"succeed": True}).status_code == 409
    assert see(accepted)["status"] == "accepted"
