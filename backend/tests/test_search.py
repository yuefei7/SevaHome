import pytest

from app.models import User


@pytest.fixture
def workers(make_provider, categories):
    cooking, gardening = categories["cooking"], categories["gardening"]
    make_provider({cooking: 50000, gardening: 10000}, full_name="Asmita", district="Lalitpur")
    make_provider({cooking: 30000}, full_name="Binod", district="Kathmandu")
    make_provider({gardening: 20000}, full_name="Chandra", district="Lalitpur")
    make_provider({cooking: 5000}, full_name="Unverified", approve=False)
    make_provider({}, full_name="No services")


@pytest.mark.parametrize(
    ("params", "names"),
    [
        ({}, ["Asmita", "Chandra", "Binod"]),
        ({"category": "cooking"}, ["Binod", "Asmita"]),
        ({"category": "cooking", "max_rate_paisa": 40000}, ["Binod"]),
        ({"max_rate_paisa": 10000}, ["Asmita"]),
        ({"district": "Lalitpur"}, ["Asmita", "Chandra"]),
        ({"district": "Lalitpur", "category": "cooking"}, ["Asmita"]),
        ({"q": " chan "}, ["Chandra"]),
        ({"q": "%"}, []),
        ({"q": "\x00"}, ["Asmita", "Chandra", "Binod"]),
        ({"category": "no-such-service"}, []),
        ({"limit": 1, "offset": 1}, ["Chandra"]),
    ],
)
def test_search(client, workers, params, names):
    page = client.get("/providers", params=params).json()
    assert [item["full_name"] for item in page["items"]] == names
    if "limit" in params:
        assert page["total"] == 3


@pytest.mark.parametrize("params", [{"district": "Pokhara"}, {"max_rate_paisa": 0}, {"limit": 51}])
def test_bad_filters_are_refused(client, params):
    assert client.get("/providers", params=params).status_code == 422


def test_public_profile_has_no_contact_details(client, workers):
    found = client.get("/providers", params={"q": "Asmita"}).json()["items"][0]
    profile = client.get(f"/providers/{found['id']}").json()
    assert profile == found
    assert set(profile) == {
        "id", "full_name", "bio", "years_experience", "district", "photo_url", "services",
        "availability", "rating_avg", "rating_count",
    }  # fmt: skip


def test_a_suspended_provider_disappears(client, workers, db):
    found = client.get("/providers", params={"q": "Binod"}).json()["items"][0]
    db.query(User).filter(User.email == "worker2@example.com").update({"is_active": False})
    db.commit()
    assert client.get("/providers", params={"q": "Binod"}).json()["total"] == 0
    assert client.get(f"/providers/{found['id']}").status_code == 404


def test_hidden_categories_leave_search_and_profiles(client, workers, admin_headers, categories):
    url = f"/admin/services/{categories['gardening']}"
    client.patch(url, headers=admin_headers, json={"is_active": False})
    items = client.get("/providers").json()["items"]
    assert [(item["full_name"], len(item["services"])) for item in items] == [
        ("Binod", 1),
        ("Asmita", 1),
    ]
