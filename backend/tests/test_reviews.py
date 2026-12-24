import pytest

from app.models import AdminActivityLog, Booking, Review


@pytest.fixture
def review(client, customer_headers):
    def review(booking, rating=4, comment="", headers=customer_headers):
        data = {"rating": rating, "comment": comment}
        return client.post(f"/bookings/{booking['id']}/review", headers=headers, json=data)

    return review


def _public(client, worker):
    profile = client.get(f"/providers/{worker['id']}").json()
    return profile["rating_avg"], profile["rating_count"]


def test_a_review_needs_confirmed_work_and_comes_once(
    client, act, finished, review, worker, customer_headers
):
    assert review(finished).status_code == 409
    assert act(finished, "confirm", "customer").json()["can_review"]
    assert _public(client, worker) == (None, 0)

    done = review(finished, 4, "  Careful and on time. ").json()
    assert done["review"]["comment"] == "Careful and on time."
    assert not done["can_review"]
    assert review(finished, 1).status_code == 409
    assert _public(client, worker) == (4.0, 1)
    assert client.get("/providers/me", headers=worker["headers"]).json()["rating_avg"] == 4.0

    (item,) = client.get(f"/providers/{worker['id']}/reviews").json()["items"]
    assert (item["first_name"], item["service"], item["rating"]) == ("Asha", "Cooking", 4)
    assert "Tamang" not in str(item)
    note = client.get("/notifications", headers=worker["headers"]).json()["items"][0]
    assert note["type"] == "review_received"


@pytest.mark.parametrize("change", [{"rating": 0}, {"rating": 6}, {"comment": "x" * 1001}])
def test_bad_reviews(act, finished, review, change):
    act(finished, "confirm", "customer")
    assert review(finished, **change).status_code == 422


def test_the_worker_cannot_review(act, finished, review, worker):
    act(finished, "confirm", "customer")
    assert review(finished, headers=worker["headers"]).status_code == 403


def test_hiding_a_review_takes_it_out_of_the_rating(
    client, act, finished, review, worker, admin_headers, db
):
    act(finished, "confirm", "customer")
    review(finished, 5, "Great")
    # A second one, straight into the database.
    first = db.get(Booking, finished["id"])
    columns = (
        "customer_id", "provider_id", "category_id", "address_id", "hours", "price_paisa",
        "slot", "status",
    )  # fmt: skip
    again = Booking(**{name: getattr(first, name) for name in columns})
    db.add(again)
    db.flush()
    db.add(
        Review(
            booking_id=again.id,
            customer_id=first.customer_id,
            provider_id=first.provider_id,
            rating=2,
        )
    )
    db.commit()

    items = client.get("/admin/reviews", headers=admin_headers).json()["items"]
    great = next(item for item in items if item["comment"] == "Great")
    assert great["customer_name"] == "Asha Tamang"
    url = f"/admin/reviews/{great['id']}/hide"
    for _ in range(2):
        response = client.patch(url, headers=admin_headers, json={"is_hidden": True})
        assert response.json()["is_hidden"]
    assert _public(client, worker) == (2.0, 1)
    assert client.get(f"/providers/{worker['id']}/reviews").json()["total"] == 1
    hidden = client.get("/admin/reviews?hidden=true", headers=admin_headers).json()
    assert hidden["total"] == 1

    client.patch(url, headers=admin_headers, json={"is_hidden": False})
    assert _public(client, worker) == (3.5, 2)
    logged = db.query(AdminActivityLog.action).filter(AdminActivityLog.action.like("review.%"))
    assert [action for (action,) in logged.order_by(AdminActivityLog.created_at)] == [
        "review.hide",
        "review.show",
    ]
    assert client.patch(url, headers=worker["headers"], json={"is_hidden": True}).status_code == 403


def test_search_by_rating(client, make_provider, act, finished, review, categories):
    make_provider({categories["cooking"]: 1000}, full_name="Cheap and new")
    act(finished, "confirm", "customer")
    review(finished, 4)

    def names(**params):
        items = client.get("/providers", params=params).json()["items"]
        return [item["full_name"] for item in items]

    assert names() == ["Cheap and new", "Bikash Rai"]
    assert names(sort="rating") == ["Bikash Rai", "Cheap and new"]
    assert names(min_rating=4) == ["Bikash Rai"]
    assert names(min_rating=5) == []
