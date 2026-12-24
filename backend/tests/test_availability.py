import pytest

from tests.conftest import nepal_day, nepal_time

NINE_TO_FIVE = {"start_time": "09:00", "end_time": "17:00"}


def _save(client, headers, *days):
    return client.put("/providers/me/availability", headers=headers, json={"days": days})


def _slots(client, worker, day):
    response = client.get(f"/providers/{worker['id']}/slots", params={"date": day.isoformat()})
    assert response.status_code == 200, response.text
    return response.json()


def test_provider_replaces_their_week(client, provider_headers):
    assert client.get("/providers/me/availability", headers=provider_headers).json() == []
    _save(client, provider_headers, {"weekday": 0} | NINE_TO_FIVE, {"weekday": 6} | NINE_TO_FIVE)
    tuesday = {"weekday": 1, "start_time": "06:00:00", "end_time": "08:00:00"}
    monday = {"weekday": 0, "start_time": "10:00:00", "end_time": "12:00:00"}
    assert _save(client, provider_headers, tuesday, monday).status_code == 200
    saved = client.get("/providers/me/availability", headers=provider_headers).json()
    assert saved == [monday, tuesday]


@pytest.mark.parametrize(
    "days",
    [
        [{"weekday": 7} | NINE_TO_FIVE],
        [{"weekday": 1, "start_time": "09:30", "end_time": "17:00"}],
        [{"weekday": 1, "start_time": "09:00", "end_time": "09:00"}],
        [{"weekday": 1, "start_time": "17:00", "end_time": "09:00"}],
        [{"weekday": 1} | NINE_TO_FIVE, {"weekday": 1} | NINE_TO_FIVE],
    ],
)
def test_bad_hours_are_refused(client, provider_headers, days):
    assert _save(client, provider_headers, *days).status_code == 422


def test_only_providers_set_hours(client, customer_headers):
    assert _save(client, customer_headers).status_code == 403


def test_slots_follow_the_clock_in_nepal(client, worker):
    slots = _slots(client, worker, nepal_day(1))
    # 9:00 in Nepal is 3:15 UTC.
    assert slots[0] == {"start": f"{nepal_day(1)}T03:15:00Z", "max_hours": 8}
    assert [slot["max_hours"] for slot in slots] == [8, 7, 6, 5, 4, 3, 2, 1]


def test_a_booking_takes_its_hours(client, worker, booking):
    slots = _slots(client, worker, nepal_day(3))
    hours = [(int(slot["start"][11:13]) + 6, slot["max_hours"]) for slot in slots]
    # Booked from 10 to 12.
    assert hours == [(9, 1), (12, 5), (13, 4), (14, 3), (15, 2), (16, 1)]


@pytest.mark.parametrize("days_ahead", [-1, 61])
def test_no_slots_outside_the_booking_period(client, worker, days_ahead):
    assert _slots(client, worker, nepal_day(days_ahead)) == []


def test_no_slots_on_a_day_off_or_for_an_unknown_worker(client, worker):
    weekday = nepal_day(1).weekday()
    _save(client, worker["headers"], {"weekday": (weekday + 1) % 7} | NINE_TO_FIVE)
    assert _slots(client, worker, nepal_day(1)) == []
    assert len(_slots(client, worker, nepal_day(2))) == 8
    missing = "/providers/00000000-0000-4000-8000-000000000000/slots?date=2027-01-01"
    assert client.get(missing).status_code == 404


def test_search_by_date_finds_only_workers_with_a_free_hour(
    client, worker, booking_data, customer_headers, make_provider, categories
):
    make_provider({categories["cooking"]: 10000}, full_name="No hours set")
    free_on = lambda day: client.get("/providers", params={"date": day}).json()["total"]  # noqa: E731
    assert client.get("/providers").json()["total"] == 2
    assert (free_on(nepal_day(3)), free_on(nepal_day(-1)), free_on(nepal_day(61))) == (1, 0, 0)

    for start, hours in ((9, 4), (13, 3)):
        data = booking_data | {"start": nepal_time(nepal_day(3), start), "hours": hours}
        client.post("/bookings", headers=customer_headers, json=data)
    assert free_on(nepal_day(3)) == 1  # 16 to 17 is left
    data = booking_data | {"start": nepal_time(nepal_day(3), 16), "hours": 1}
    assert client.post("/bookings", headers=customer_headers, json=data).status_code == 201
    assert free_on(nepal_day(3)) == 0
