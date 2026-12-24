from datetime import timedelta

import pytest

from app.models import AdminActivityLog, Booking
from tests.conftest import start_in


@pytest.fixture
def finish_job(client, act, pay, booking_data, customer_headers, db):
    """Book the worker and take the job to its end. Returns it as the worker sees it."""

    def finish_job(method="cash"):
        booking = client.post("/bookings", headers=customer_headers, json=booking_data).json()
        act(booking, "accept", "provider")
        payment = pay(booking, method).json()
        if method == "test":
            url = f"/payments/test/{payment['id']}/finish"
            client.post(url, headers=customer_headers, json={"succeed": True})
        start_in(db, booking, timedelta(minutes=5))
        act(booking, "start", "provider")
        done = act(booking, "complete", "provider")
        assert done.json()["status"] == "completed", done.text
        return done.json()

    return finish_job


def test_the_first_three_jobs_are_free(client, finish_job, worker, customer_headers):
    def mine():
        return client.get("/providers/me/commission", headers=worker["headers"]).json()

    assert mine() == {
        "free_jobs": 3, "free_jobs_left": 3, "rate_percent": 10, "owed_paisa": 0,
    }  # fmt: skip
    assert [finish_job()["commission_paisa"] for _ in range(3)] == [0, 0, 0]
    assert (mine()["free_jobs_left"], mine()["owed_paisa"]) == (0, 0)

    fourth = finish_job()
    assert (fourth["price_paisa"], fourth["commission_paisa"]) == (60000, 6000)
    assert mine()["owed_paisa"] == 6000
    # The customer pays the same price, and is not shown the worker's commission.
    seen = client.get(f"/bookings/{fourth['id']}", headers=customer_headers).json()
    assert (seen["price_paisa"], seen["commission_paisa"]) == (60000, None)


def test_cancelled_and_unfinished_jobs_do_not_count(client, act, booking, worker):
    act(booking, "accept", "provider")
    act(booking, "cancel", "customer")
    mine = client.get("/providers/me/commission", headers=worker["headers"]).json()
    assert mine["free_jobs_left"] == 3


def test_the_share_of_an_online_payment_is_not_owed(client, finish_job, admin_headers):
    for _ in range(3):
        finish_job()
    assert finish_job("test")["commission_paisa"] == 6000
    (row,) = client.get("/admin/commission", headers=admin_headers).json()["items"]
    assert (row["finished_jobs"], row["total_paisa"], row["owed_paisa"]) == (4, 6000, 0)


def test_the_admin_records_what_a_worker_paid(client, finish_job, worker, admin_headers, db):
    for _ in range(5):
        finish_job()
    (row,) = client.get("/admin/commission", headers=admin_headers).json()["items"]
    assert (row["provider_name"], row["owed_paisa"]) == ("Bikash Rai", 12000)

    url = f"/admin/commission/{row['provider_id']}/paid"
    # Not the amount that is owed now
    assert client.post(url, headers=admin_headers, json={"amount_paisa": 6000}).status_code == 409
    assert db.query(Booking).filter(Booking.commission_paid_at.is_not(None)).count() == 0

    paid = client.post(url, headers=admin_headers, json={"amount_paisa": 12000}).json()
    assert (paid["owed_paisa"], paid["total_paisa"]) == (0, 12000)
    assert client.post(url, headers=admin_headers, json={"amount_paisa": 12000}).status_code == 409
    log = db.query(AdminActivityLog).filter_by(action="commission.paid").one()
    assert log.details == {"amount_paisa": 12000}

    for path in ("/admin/commission", url):
        method = client.get if path == "/admin/commission" else client.post
        assert method(path, headers=worker["headers"]).status_code == 403
