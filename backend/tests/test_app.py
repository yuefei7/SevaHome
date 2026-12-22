import pytest

from alembic import command
from app.utils.phone import normalize_nepal_mobile


def test_health_checks_the_database(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_migrations_match_the_models(alembic_config):
    command.check(alembic_config)


def test_cors_allows_only_the_frontend(client):
    def allowed(origin):
        response = client.get("/health", headers={"Origin": origin})
        return response.headers.get("access-control-allow-origin")

    assert allowed("http://localhost:5173") == "http://localhost:5173"
    assert allowed("http://evil.example") is None


@pytest.mark.parametrize(
    "value", ["9841234567", "+9779841234567", "977 9841234567", "+977 984-1234567"]
)
def test_phone_formats(value):
    assert normalize_nepal_mobile(value) == "+9779841234567"


# An Arabic-Indic digit string counts as digits in Python but is not a phone number.
@pytest.mark.parametrize("value", ["", "984123456", "98412345678", "9141234567", "٩٨٤١٢٣٤٥٦٧"])
def test_bad_phones(value):
    with pytest.raises(ValueError):
        normalize_nepal_mobile(value)
