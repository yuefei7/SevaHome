import pytest
from sqlalchemy import select, text

from alembic import command
from app.core.database import engine
from app.models import AdminActivityLog
from tests.conftest import submit_id


def test_migration_adds_the_ten_starting_categories(alembic_config):
    command.downgrade(alembic_config, "b230bf931c4b")
    command.upgrade(alembic_config, "head")
    with engine.connect() as connection:
        rows = connection.execute(
            text("SELECT slug, is_care_service FROM service_categories")
        ).all()
    assert len(rows) == 10
    assert {slug for slug, is_care in rows if is_care} == {"babysitting", "elderly-care"}


def test_admin_manages_categories(client, admin_headers, db):
    new = {"name": "Window  & Glass cleaning", "description": "Inside and out"}
    created = client.post("/admin/services", headers=admin_headers, json=new)
    assert created.status_code == 201
    assert created.json()["slug"] == "window-glass-cleaning"
    url = f"/admin/services/{created.json()['id']}"
    assert client.get("/services/window-glass-cleaning").json()["description"] == "Inside and out"

    changed = client.patch(url, headers=admin_headers, json={"name": "Windows"}).json()
    assert (changed["name"], changed["slug"]) == ("Windows", "window-glass-cleaning")

    client.patch(url, headers=admin_headers, json={"is_active": False})
    assert client.get("/services").json() == []
    assert client.get("/services/window-glass-cleaning").status_code == 404
    assert len(client.get("/admin/services", headers=admin_headers).json()) == 1

    assert client.delete(url, headers=admin_headers).status_code == 204
    assert client.get("/admin/services", headers=admin_headers).json() == []
    actions = db.scalars(select(AdminActivityLog.action).order_by(AdminActivityLog.created_at))
    assert list(actions) == ["category.create", *["category.update"] * 2, "category.delete"]


@pytest.mark.parametrize("name", ["Cooking", "cooking"])
def test_category_names_are_unique(client, admin_headers, categories, name):
    response = client.post("/admin/services", headers=admin_headers, json={"name": name})
    assert response.status_code == 409
    assert response.json()["detail"][0]["loc"] == ["body", "name"]


def test_a_category_name_needs_a_usable_web_address(client, admin_headers):
    response = client.post("/admin/services", headers=admin_headers, json={"name": "खाना"})
    assert response.status_code == 422


def test_a_category_in_use_cannot_be_deleted(client, admin_headers, categories, make_provider):
    make_provider({categories["cooking"]: 30000}, approve=False)
    url = f"/admin/services/{categories['cooking']}"
    assert client.delete(url, headers=admin_headers).status_code == 409
    counts = client.get("/admin/services", headers=admin_headers).json()
    assert {row["slug"]: row["provider_count"] for row in counts} == {"cooking": 1, "gardening": 0}


def _offer(client, headers, *services):
    body = {"services": [{"category_id": id, "hourly_rate_paisa": rate} for id, rate in services]}
    return client.put("/providers/me/services", headers=headers, json=body)


def test_provider_replaces_their_services(client, provider_headers, categories):
    cooking, gardening = categories["cooking"], categories["gardening"]
    assert _offer(client, provider_headers, (cooking, 30000)).status_code == 200
    response = _offer(client, provider_headers, (cooking, 35000), (gardening, 20000))
    rates = [(s["category"]["slug"], s["hourly_rate_paisa"]) for s in response.json()]
    assert rates == [("cooking", 35000), ("gardening", 20000)]

    assert _offer(client, provider_headers).json() == []
    assert client.get("/providers/me/services", headers=provider_headers).json() == []


def test_bad_services_are_refused(client, provider_headers, categories):
    cooking = categories["cooking"]
    missing = "00000000-0000-4000-8000-000000000000"
    for services in [
        [(cooking, 0)],
        [(cooking, 1_000_001)],
        [(cooking, 30000), (cooking, 40000)],
        [(missing, 30000)],
    ]:
        assert _offer(client, provider_headers, *services).status_code == 422


def test_hiding_a_category_keeps_the_providers_price(
    client, admin_headers, provider_headers, categories
):
    cooking, gardening = categories["cooking"], categories["gardening"]
    _offer(client, provider_headers, (cooking, 30000))
    url = f"/admin/services/{cooking}"
    client.patch(url, headers=admin_headers, json={"is_active": False})
    assert _offer(client, provider_headers, (cooking, 30000)).status_code == 422
    assert len(_offer(client, provider_headers, (gardening, 20000)).json()) == 1

    client.patch(url, headers=admin_headers, json={"is_active": True})
    services = client.get("/providers/me/services", headers=provider_headers).json()
    assert [s["hourly_rate_paisa"] for s in services] == [30000, 20000]


def test_jobs_chosen_when_registering_stay_hidden_until_priced(
    client, provider_data, admin_headers, categories
):
    def register(*category_ids):
        data = provider_data | {"category_ids": category_ids}
        return client.post("/auth/register/provider", json=data)

    # A refused job leaves no half-made account behind, so the same email works after.
    refused = register("00000000-0000-4000-8000-000000000000")
    assert refused.status_code == 422
    assert refused.json()["detail"][0]["loc"] == ["body", "category_ids"]

    cooking, gardening = categories["cooking"], categories["gardening"]
    response = register(gardening, cooking, cooking)
    assert response.status_code == 201
    headers = {"Authorization": f"Bearer {response.json()['access_token']}"}

    submit_id(client, headers)
    [waiting] = client.get("/admin/verifications", headers=admin_headers).json()["items"]
    assert waiting["jobs"] == ["Cooking", "Gardening"]
    approve = f"/admin/verifications/{waiting['id']}/approve"
    assert client.post(approve, headers=admin_headers).is_success

    mine = client.get("/providers/me/services", headers=headers).json()
    assert [service["hourly_rate_paisa"] for service in mine] == [None, None]
    assert client.get("/providers").json()["total"] == 0

    # A provider with only some prices shows only those services.
    with engine.begin() as connection:
        connection.execute(
            text("UPDATE provider_services SET hourly_rate_paisa = 30000 WHERE category_id = :id"),
            {"id": cooking},
        )
    [found] = client.get("/providers").json()["items"]
    assert [service["category"]["slug"] for service in found["services"]] == ["cooking"]
    assert client.get("/providers?category=gardening").json()["total"] == 0

    assert [s["hourly_rate_paisa"] for s in _offer(client, headers, (cooking, 35000)).json()] == [
        35000
    ]
