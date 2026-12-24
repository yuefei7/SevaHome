import threading
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import update
from sqlalchemy.dialects.postgresql import Range
from sqlalchemy.exc import IntegrityError

from app.models import Booking, BookingStatus, BookingStatusHistory, ProviderService
from tests.conftest import ADDRESS, nepal_day, nepal_time


@pytest.fixture
def other_customer_headers(make_client, customer_data):
    data = customer_data | {"email": "other@example.com", "phone": "9841000000"}
    token = make_client().post("/auth/register/customer", json=data).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def act(client, customer_headers, worker):
    def act(booking, action, by, reason=""):
        headers = {"customer": customer_headers, "provider": worker["headers"]}[by]
        return client.post(
            f"/bookings/{booking['id']}/{action}", headers=headers, json={"reason": reason}
        )

    return act


def _start_in(db, booking, delta):
    """Move a booking in time, to test the rules that depend on the clock."""
    start = datetime.now(UTC) + delta
    slot = Range(start, start + timedelta(hours=2))
    db.execute(update(Booking).where(Booking.id == booking["id"]).values(slot=slot))
    db.commit()


def test_full_booking(client, act, booking, db):
    assert booking["status"] == "pending"
    assert (booking["hours"], booking["price_paisa"]) == (2, 60000)

    assert act(booking, "accept", "provider").json()["status"] == "accepted"
    assert act(booking, "choose-cash", "customer").json()["status"] == "confirmed"
    _start_in(db, booking, timedelta(minutes=29))
    assert act(booking, "start", "provider").json()["status"] == "in_progress"
    assert act(booking, "complete", "provider").json()["status"] == "completed"
    done = act(booking, "confirm", "customer").json()
    assert done["customer_confirmed_at"]
    assert done["actions"] == []
    assert [(change["status"], change["by"]) for change in done["history"]] == [
        ("pending", "customer"),
        ("accepted", "provider"),
        ("confirmed", "customer"),
        ("in_progress", "provider"),
        ("completed", "provider"),
    ]
    assert act(booking, "confirm", "customer").status_code == 409


# What each side can do in each status, when the start is far enough away.
ALLOWED = {
    "pending": {"customer": {"cancel"}, "provider": {"accept", "reject"}},
    "accepted": {"customer": {"choose-cash", "cancel"}, "provider": {"cancel"}},
    "rejected": {"customer": set(), "provider": set()},
    "confirmed": {"customer": {"cancel"}, "provider": {"cancel"}},
    "in_progress": {"customer": set(), "provider": {"complete"}},
    "completed": {"customer": {"confirm"}, "provider": set()},
    "cancelled": {"customer": set(), "provider": set()},
}
ACTIONS = ["accept", "reject", "choose-cash", "start", "complete", "confirm", "cancel"]


@pytest.mark.parametrize("by", ["customer", "provider"])
@pytest.mark.parametrize("status", ALLOWED)
def test_only_the_designed_changes_are_possible(
    client, act, booking, worker, customer_headers, db, status, by
):
    headers = customer_headers if by == "customer" else worker["headers"]
    for action in ACTIONS:
        db.execute(update(Booking).values(status=status, customer_confirmed_at=None))
        db.commit()
        seen = client.get(f"/bookings/{booking['id']}", headers=headers).json()
        assert set(seen["actions"]) == ALLOWED[status][by]
        expected = 200 if action in ALLOWED[status][by] else 409
        assert act(booking, action, by, "A good reason").status_code == expected, action


def test_two_requests_for_one_slot_at_the_same_moment(
    make_client, booking_data, customer_headers, other_customer_headers, db
):
    barrier = threading.Barrier(2)
    statuses = []

    def book(headers, address_id):
        client = make_client()
        barrier.wait()
        data = booking_data | {"address_id": address_id}
        statuses.append(client.post("/bookings", headers=headers, json=data).status_code)

    other_address = make_client().post(
        "/customers/me/addresses", headers=other_customer_headers, json=ADDRESS
    )
    threads = [
        threading.Thread(target=book, args=args)
        for args in (
            (customer_headers, booking_data["address_id"]),
            (other_customer_headers, other_address.json()["id"]),
        )
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert sorted(statuses) == [201, 409]
    assert db.query(Booking).count() == 1


def test_the_database_itself_refuses_an_overlap(db, booking):
    """Without the checks in the booking service."""
    first = db.get(Booking, booking["id"])
    columns = ("customer_id", "provider_id", "category_id", "address_id", "hours", "price_paisa")
    copy = {name: getattr(first, name) for name in columns}
    hour = timedelta(hours=1)
    db.add(Booking(**copy, slot=Range(first.slot.upper, first.slot.upper + hour)))
    db.commit()  # straight after is fine

    db.add(Booking(**copy, slot=Range(first.slot.lower + hour, first.slot.upper)))
    with pytest.raises(IntegrityError, match="ex_bookings_no_overlap"):
        db.commit()


@pytest.mark.parametrize(
    ("days_ahead", "hour", "hours"),
    [
        (3, 11, 1),  # inside the first booking
        (3, 9, 2),  # runs into it
        (3, 8, 1),  # before the working day
        (3, 16, 2),  # past its end
        (-1, 10, 1),
        (61, 10, 1),
    ],
)
def test_unavailable_times(
    client, booking, booking_data, customer_headers, days_ahead, hour, hours
):
    data = booking_data | {"start": nepal_time(nepal_day(days_ahead), hour), "hours": hours}
    assert client.post("/bookings", headers=customer_headers, json=data).status_code == 409


@pytest.mark.parametrize("start", ["10:30:00+05:45", "10:00:00+00:00"])
def test_a_booking_starts_on_the_hour_in_nepal(client, booking_data, customer_headers, start):
    data = booking_data | {"start": f"{nepal_day(3)}T{start}"}
    assert client.post("/bookings", headers=customer_headers, json=data).status_code == 409


@pytest.mark.parametrize(
    "change",
    [
        {"hours": 0},
        {"hours": 13},
        {"start": "2027-01-01T10:00:00"},
        {"care_notes": "Not a care service"},
    ],
)
def test_bad_requests(client, booking_data, customer_headers, change):
    response = client.post("/bookings", headers=customer_headers, json=booking_data | change)
    assert response.status_code == 422


@pytest.mark.parametrize("start", ["0001-01-01T00:00:00Z", "9999-12-31T23:00:00Z"])
def test_dates_at_the_ends_of_the_calendar(client, booking_data, customer_headers, start):
    data = booking_data | {"start": start}
    assert client.post("/bookings", headers=customer_headers, json=data).status_code == 409
    url = f"/providers/{booking_data['provider_id']}/slots"
    assert client.get(url, params={"date": start[:10]}).json() == []


@pytest.mark.parametrize("answer", ["reject", "cancel"])
def test_a_refused_or_cancelled_time_is_free_again(
    client, act, booking, booking_data, customer_headers, answer
):
    act(booking, answer, "provider" if answer == "reject" else "customer")
    again = client.post("/bookings", headers=customer_headers, json=booking_data)
    assert again.status_code == 201


def test_care_services_need_care_details(
    client, admin_headers, booking_data, customer_headers, categories
):
    url = f"/admin/services/{categories['cooking']}"
    client.patch(url, headers=admin_headers, json={"is_care_service": True})
    response = client.post("/bookings", headers=customer_headers, json=booking_data)
    assert response.json()["detail"][0]["loc"] == ["body", "care_notes"]
    data = booking_data | {"care_notes": "One child, aged 4. Call 9841234567."}
    assert client.post("/bookings", headers=customer_headers, json=data).status_code == 201


def test_private_details_are_shared_only_while_needed(
    client, act, booking, worker, customer_headers, db
):
    db.execute(update(Booking).values(care_notes="Allergic to nuts"))
    db.commit()
    private = {
        "address": {"id": booking["address"]["id"]} | ADDRESS,
        "care_notes": "Allergic to nuts",
        "other_phone": "+9779841234567",
    }
    hidden = dict.fromkeys(private)

    def seen(headers=worker["headers"]):
        page = client.get("/bookings", headers=headers).json()["items"][0]
        return {name: page[name] for name in private}

    assert seen() == hidden
    assert seen(customer_headers)["other_phone"] is None
    act(booking, "accept", "provider")
    assert seen() == private
    assert seen(customer_headers)["other_phone"] == "+9779800000001"
    act(booking, "cancel", "customer")
    assert seen() == hidden


def test_nobody_else_can_see_or_change_a_booking(
    client, booking, booking_data, make_provider, other_customer_headers, admin_headers, categories
):
    stranger = make_provider({categories["cooking"]: 10000})
    for headers in (stranger, other_customer_headers):
        assert client.get(f"/bookings/{booking['id']}", headers=headers).status_code == 404
        url = f"/bookings/{booking['id']}/cancel"
        assert client.post(url, headers=headers).status_code == 404
        assert client.get("/bookings", headers=headers).json()["total"] == 0
    assert client.get("/bookings", headers=admin_headers).status_code == 403
    assert client.post("/bookings", headers=stranger, json=booking_data).status_code == 403
    # Someone else's address
    response = client.post("/bookings", headers=other_customer_headers, json=booking_data)
    assert response.status_code == 404


def test_the_provider_gives_a_reason_when_cancelling(act, booking):
    act(booking, "accept", "provider")
    assert act(booking, "cancel", "provider").status_code == 422
    cancelled = act(booking, "cancel", "provider", " I am ill today ").json()
    assert cancelled["history"][-1]["reason"] == "I am ill today"


@pytest.mark.parametrize(("minutes", "expected"), [(119, 409), (121, 200)])
def test_the_customer_cancels_up_to_two_hours_before(act, booking, db, minutes, expected):
    _start_in(db, booking, timedelta(minutes=minutes))
    assert act(booking, "cancel", "customer").status_code == expected


def test_a_job_cannot_start_early(act, booking, db):
    db.execute(update(Booking).values(status=BookingStatus.CONFIRMED))
    _start_in(db, booking, timedelta(minutes=31))
    assert act(booking, "start", "provider").status_code == 409


@pytest.mark.parametrize("status", ["pending", "accepted"])
def test_unanswered_or_unconfirmed_bookings_end_when_their_time_comes(act, booking, db, status):
    db.execute(update(Booking).values(status=status))
    _start_in(db, booking, timedelta(minutes=-1))
    assert (
        act(booking, "accept" if status == "pending" else "cancel", "provider").status_code == 409
    )
    db.expire_all()
    assert db.get(Booking, booking["id"]).status == "cancelled"
    change = db.query(BookingStatusHistory).filter_by(to_status="cancelled").one()
    assert (change.from_status, change.changed_by) == (status, None)


def test_a_request_not_answered_in_a_day_frees_its_time(
    client, booking, booking_data, customer_headers, db
):
    db.execute(update(Booking).values(created_at=datetime.now(UTC) - timedelta(hours=24)))
    db.commit()
    again = client.post("/bookings", headers=customer_headers, json=booking_data)
    assert again.status_code == 201
    old = client.get(f"/bookings/{booking['id']}", headers=customer_headers).json()
    assert old["status"] == "cancelled"
    assert old["history"][-1]["by"] is None


def test_open_and_past_lists(client, act, booking, worker, customer_headers, db):
    def totals(headers):
        return [
            client.get(f"/bookings?open={value}", headers=headers).json()["total"]
            for value in ("true", "false")
        ]

    assert totals(customer_headers) == totals(worker["headers"]) == [1, 0]
    db.execute(update(Booking).values(status="completed"))
    db.commit()
    # Still open for the customer, who has not confirmed the work.
    assert (totals(customer_headers), totals(worker["headers"])) == ([1, 0], [0, 1])
    act(booking, "confirm", "customer")
    assert totals(customer_headers) == [0, 1]


def test_a_booking_outlives_the_service_price_and_address(
    client, booking, worker, customer_headers, admin_headers, categories, db
):
    client.put("/providers/me/services", headers=worker["headers"], json={"services": []})
    assert db.query(ProviderService).count() == 0
    address = f"/customers/me/addresses/{booking['address']['id']}"
    assert client.delete(address, headers=customer_headers).status_code == 204
    assert client.get("/customers/me/addresses", headers=customer_headers).json() == []
    category = f"/admin/services/{categories['cooking']}"
    assert client.delete(category, headers=admin_headers).status_code == 409

    kept = client.get(f"/bookings/{booking['id']}", headers=customer_headers).json()
    assert kept == booking


def test_a_service_that_is_no_longer_offered(client, worker, booking_data, customer_headers):
    services = [{"category_id": booking_data["category_id"], "hourly_rate_paisa": 100}]
    client.put("/providers/me/services", headers=worker["headers"], json={"services": services})
    missing = booking_data | {"category_id": "00000000-0000-4000-8000-000000000000"}
    assert client.post("/bookings", headers=customer_headers, json=missing).status_code == 409


@pytest.mark.parametrize("change", [{"ward_no": 0}, {"ward_no": 33}, {"district": "Pokhara"}])
def test_bad_addresses(client, customer_headers, change):
    response = client.post(
        "/customers/me/addresses", headers=customer_headers, json=ADDRESS | change
    )
    assert response.status_code == 422


def test_an_address_belongs_to_one_customer(client, booking, other_customer_headers):
    url = f"/customers/me/addresses/{booking['address']['id']}"
    assert client.delete(url, headers=other_customer_headers).status_code == 404
