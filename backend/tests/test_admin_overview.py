from datetime import time, timedelta

from sqlalchemy import update

from app.models import Booking
from app.utils.nepal_time import nepal_datetime
from tests.conftest import nepal_day


def test_analytics(client, finished, admin_headers, customer_headers, db):
    data = {"booking_id": finished["id"], "description": "The kitchen was left dirty."}
    client.post("/complaints", headers=customer_headers, json=data)

    numbers = client.get("/admin/analytics", headers=admin_headers).json()
    assert (numbers["customers"], numbers["workers"], numbers["verified_workers"]) == (1, 1, 1)
    assert numbers["open_complaints"] == 1
    assert numbers["bookings"]["completed"] == 1
    assert numbers["bookings"]["pending"] == 0
    assert numbers["finished_value_paisa"] == 60000
    assert numbers["commission_paisa"] == 0
    assert numbers["rating_avg"] is None
    assert len(numbers["days"]) == 30
    assert numbers["days"][-1] == {"day": nepal_day(0).isoformat(), "bookings": 1}
    assert numbers["services"] == [{"service": "Cooking", "bookings": 1}]


def test_days_follow_the_clock_in_nepal(client, booking, admin_headers, db):
    def days(moment):
        db.execute(update(Booking).values(created_at=moment, status="completed"))
        db.commit()
        numbers = client.get("/admin/analytics", headers=admin_headers).json()
        return {item["day"]: item["bookings"] for item in numbers["days"] if item["bookings"]}

    midnight = nepal_datetime(nepal_day(-5), time())
    assert days(midnight) == {nepal_day(-5).isoformat(): 1}
    assert days(midnight - timedelta(seconds=1)) == {nepal_day(-6).isoformat(): 1}
    assert days(nepal_datetime(nepal_day(-30), time())) == {}


def test_all_bookings(client, booking, admin_headers, customer_headers):
    def total(**params):
        response = client.get("/admin/bookings", headers=admin_headers, params=params)
        return response.json()["total"]

    (item,) = client.get("/admin/bookings", headers=admin_headers).json()["items"]
    assert (item["customer_name"], item["provider_name"]) == ("Asha Tamang", "Bikash Rai")
    assert total(status="pending") == total(q="asha") == total(q="bikash") == 1
    assert total(status="completed") == total(q="nobody") == 0
    assert client.get("/admin/bookings", headers=customer_headers).status_code == 403


def test_activity_log(client, finished, act, admin_headers, customer_headers):
    act(finished, "confirm", "customer")
    client.post(f"/bookings/{finished['id']}/review", headers=customer_headers, json={"rating": 1})
    review = client.get("/admin/reviews", headers=admin_headers).json()["items"][0]
    hide = {"is_hidden": True}
    client.patch(f"/admin/reviews/{review['id']}/hide", headers=admin_headers, json=hide)
    name = {"name": "Painting", "description": "", "is_care_service": False}
    category = client.post("/admin/services", headers=admin_headers, json=name).json()
    client.patch(
        f"/admin/services/{category['id']}", headers=admin_headers, json={"is_active": False}
    )
    client.delete(f"/admin/services/{category['id']}", headers=admin_headers)
    data = {"booking_id": finished["id"], "description": "The kitchen was left dirty."}
    client.post("/complaints", headers=customer_headers, json=data)
    complaint = client.get("/admin/complaints", headers=admin_headers).json()["items"][0]
    answer = {"status": "dismissed", "answer": "Nothing to do."}
    client.patch(f"/admin/complaints/{complaint['id']}", headers=admin_headers, json=answer)
    suspend = {"is_suspended": True, "reason": "Rude to people"}
    url = f"/admin/users/{complaint['about']['id']}/suspend"
    client.patch(url, headers=admin_headers, json=suspend)

    page = client.get("/admin/logs", headers=admin_headers).json()
    assert [(item["action"], item["target"]) for item in page["items"]] == [
        ("user.suspend", "Bikash Rai"),
        ("complaint.dismissed", "Asha Tamang"),
        ("category.delete", None),
        ("category.update", None),
        ("category.create", None),
        ("review.hide", "Asha Tamang"),
        ("verification.approved", "Bikash Rai"),
    ]
    assert page["items"][0]["admin_email"] == "admin@example.com"
    assert page["items"][2]["details"]["name"] == "Painting"
    assert client.get("/admin/logs", headers=customer_headers).status_code == 403
