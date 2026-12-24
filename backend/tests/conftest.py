import io
import os
from datetime import UTC, date, datetime, time, timedelta, timezone

# Tests run on their own database, which is emptied before every test.
# This must be set before the app is imported.
TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql+psycopg://sewahome:sewahome@localhost:5432/sewahome_test",
)
os.environ["DATABASE_URL"] = TEST_DATABASE_URL
os.environ["JWT_SECRET"] = "test-secret-that-is-long-enough-for-hs256"
os.environ["COOKIE_SECURE"] = "false"
os.environ["SITE_URL"] = "https://sewa.example"
os.environ["LOG_EMAILS"] = "false"
os.environ["BREVO_API_KEY"] = "test-key"
os.environ["EMAIL_FROM"] = "hello@sewa.example"
os.environ["TEST_PAYMENTS"] = "true"
os.environ["CORS_ORIGINS"] = '["http://localhost:5173"]'

import pytest  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from PIL import Image  # noqa: E402
from sqlalchemy import text, update  # noqa: E402
from sqlalchemy.dialects.postgresql import Range  # noqa: E402

from alembic import command  # noqa: E402
from app.core.database import SessionLocal, engine  # noqa: E402
from app.core.rate_limit import limiter  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Base, Booking, ServiceCategory  # noqa: E402
from app.services import user_service  # noqa: E402

PASSWORD = "correct-horse-9"


@pytest.fixture(scope="session")
def alembic_config() -> Config:
    return Config(os.path.join(os.path.dirname(__file__), "..", "alembic.ini"))


@pytest.fixture(scope="session", autouse=True)
def migrated_database(alembic_config):
    if "test" not in engine.url.database:
        pytest.exit("Refusing to run: the test database name must contain 'test'")
    command.upgrade(alembic_config, "head")


@pytest.fixture(autouse=True)
def clean_state(migrated_database):
    tables = ", ".join(table.name for table in Base.metadata.sorted_tables)
    with engine.begin() as connection:
        connection.execute(text(f"TRUNCATE {tables} CASCADE"))
    limiter.reset()


@pytest.fixture
def db():
    with SessionLocal() as session:
        yield session


@pytest.fixture
def make_client():
    """Each client has its own cookies, like a separate browser."""
    return lambda: TestClient(app, base_url="http://testserver/api/v1")


@pytest.fixture
def client(make_client):
    return make_client()


@pytest.fixture
def customer_data():
    return {
        "full_name": "Asha Tamang",
        "email": "asha@example.com",
        "phone": "9841234567",
        "password": PASSWORD,
    }


@pytest.fixture
def provider_data():
    return {
        "full_name": "Bikash Rai",
        "email": "bikash@example.com",
        "phone": "9801112223",
        "password": PASSWORD,
        "district": "Lalitpur",
        "years_experience": 4,
    }


def _auth(response) -> dict[str, str]:
    assert response.is_success, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.fixture
def customer_headers(make_client, customer_data):
    return _auth(make_client().post("/auth/register/customer", json=customer_data))


@pytest.fixture
def provider_headers(make_client, provider_data):
    return _auth(make_client().post("/auth/register/provider", json=provider_data))


@pytest.fixture
def admin_headers(make_client, db):
    user_service.create_admin(db, "admin@example.com", "+9779700000000", PASSWORD)
    db.commit()
    login = {"email": "admin@example.com", "password": PASSWORD}
    return _auth(make_client().post("/auth/login", json=login))


@pytest.fixture
def categories(db):
    """Category ids by slug."""
    rows = [
        ServiceCategory(name="Cooking", slug="cooking"),
        ServiceCategory(name="Gardening", slug="gardening"),
    ]
    db.add_all(rows)
    db.commit()
    return {row.slug: str(row.id) for row in rows}


def picture(kind="JPEG", size=(900, 600), **options) -> bytes:
    output = io.BytesIO()
    Image.new("RGB", size, "teal").save(output, kind, **options)
    return output.getvalue()


@pytest.fixture
def make_provider(make_client, admin_headers, provider_data):
    """Register a provider with services, approved unless told otherwise.
    Returns their headers."""
    count = 0

    def make(rates, *, approve=True, **changes):
        nonlocal count
        count += 1
        client = make_client()
        data = provider_data | {
            "email": f"worker{count}@example.com",
            "phone": f"98{count:08d}",
            **changes,
        }
        headers = _auth(client.post("/auth/register/provider", json=data))
        services = [{"category_id": id, "hourly_rate_paisa": rate} for id, rate in rates.items()]
        response = client.put(
            "/providers/me/services", headers=headers, json={"services": services}
        )
        assert response.is_success, response.text
        if approve:
            submit_id(client, headers)
            waiting = client.get("/admin/verifications", headers=admin_headers).json()["items"]
            url = f"/admin/verifications/{waiting[-1]['id']}/approve"
            assert client.post(url, headers=admin_headers).is_success
        return headers

    return make


def submit_id(client, headers, content=None, **fields):
    return client.post(
        "/providers/me/verification",
        headers=headers,
        data={"document_type": "citizenship", "consent": "true"} | fields,
        files={"file": ("id.jpg", content if content is not None else picture())},
    )


NEPAL = timezone(timedelta(hours=5, minutes=45))
ADDRESS = {
    "district": "Lalitpur",
    "municipality": "Lalitpur Metropolitan City",
    "ward_no": 3,
    "tole": "Pulchowk",
    "landmark": "Opposite the fire station",
}


def nepal_day(days_ahead: int) -> date:
    return datetime.now(NEPAL).date() + timedelta(days=days_ahead)


def nepal_time(day: date, hour: int) -> str:
    return datetime.combine(day, time(hour), NEPAL).isoformat()


@pytest.fixture
def worker(client, make_provider, categories):
    """A verified provider who cooks and gardens every day from 9 to 17."""
    headers = make_provider({categories["cooking"]: 30000, categories["gardening"]: 20000})
    days = [{"weekday": n, "start_time": "09:00", "end_time": "17:00"} for n in range(7)]
    response = client.put("/providers/me/availability", headers=headers, json={"days": days})
    assert response.is_success, response.text
    return {"id": client.get("/providers").json()["items"][0]["id"], "headers": headers}


@pytest.fixture
def booking_data(client, worker, categories, customer_headers):
    """A valid request: cooking for two hours from 10, three days from now."""
    address = client.post("/customers/me/addresses", headers=customer_headers, json=ADDRESS)
    return {
        "provider_id": worker["id"],
        "category_id": categories["cooking"],
        "address_id": address.json()["id"],
        "start": nepal_time(nepal_day(3), 10),
        "hours": 2,
    }


@pytest.fixture
def booking(client, booking_data, customer_headers):
    response = client.post("/bookings", headers=customer_headers, json=booking_data)
    assert response.status_code == 201, response.text
    return response.json()


@pytest.fixture
def act(client, customer_headers, worker):
    def act(booking, action, by, reason=""):
        headers = {"customer": customer_headers, "provider": worker["headers"]}[by]
        return client.post(
            f"/bookings/{booking['id']}/{action}", headers=headers, json={"reason": reason}
        )

    return act


@pytest.fixture
def pay(client, customer_headers):
    """Choose how to pay for an accepted booking."""

    def pay(booking, method="cash"):
        url = f"/payments/{booking['id']}/initiate"
        return client.post(url, headers=customer_headers, json={"method": method})

    return pay


def start_in(db, booking, delta):
    """Move a booking in time, to test the rules that depend on the clock."""
    start = datetime.now(UTC) + delta
    slot = Range(start, start + timedelta(hours=2))
    db.execute(update(Booking).where(Booking.id == booking["id"]).values(slot=slot))
    db.commit()


@pytest.fixture
def finished(act, pay, booking, db):
    """A cash booking that the worker has finished and the customer has not confirmed."""
    act(booking, "accept", "provider")
    pay(booking)
    start_in(db, booking, timedelta(minutes=5))
    act(booking, "start", "provider")
    assert act(booking, "complete", "provider").json()["status"] == "completed"
    return booking
