import re
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from sqlalchemy import select, update

from app.core.config import Settings, get_settings
from app.models import PasswordResetToken, User

NEW_PASSWORD = "a-brand-new-one-7"


@pytest.fixture
def sent(monkeypatch):
    """What was sent to Brevo, without contacting it."""
    calls = []

    def post(url, **options):
        calls.append({"url": url, **options})
        return httpx.Response(201, json={"messageId": "1"})

    monkeypatch.setattr("app.services.email_service.httpx.post", post)
    return calls


def ask(client, email):
    response = client.post("/auth/forgot-password", json={"email": email})
    assert response.status_code == 204, response.text


def token_in(email):
    link = re.search(
        r"https://sewa\.example/reset-password\?token=(\S+)", email["json"]["textContent"]
    )
    return link[1]


def reset(client, token, password=NEW_PASSWORD):
    return client.post("/auth/reset-password", json={"token": token, "password": password})


def login(client, email, password):
    return client.post("/auth/login", json={"email": email, "password": password}).status_code


@pytest.mark.parametrize("kind", ["customer", "provider"])
def test_reset_changes_the_password(client, request, sent, kind):
    data = request.getfixturevalue(f"{kind}_data")
    request.getfixturevalue(f"{kind}_headers")
    ask(client, data["email"].upper())

    [email] = sent
    assert email["url"] == "https://api.brevo.com/v3/smtp/email"
    assert email["headers"] == {"api-key": "test-key"}
    assert email["json"]["to"] == [{"email": data["email"]}]
    assert email["json"]["sender"]["email"] == "hello@sewa.example"
    assert token_in(email) in email["json"]["htmlContent"]

    assert reset(client, token_in(email)).status_code == 204
    assert login(client, data["email"], data["password"]) == 401
    assert login(client, data["email"], NEW_PASSWORD) == 200


def test_only_a_hash_of_the_token_is_stored(client, customer_headers, customer_data, sent, db):
    ask(client, customer_data["email"])
    assert db.scalar(select(PasswordResetToken.token_hash)) != token_in(sent[0])


def test_reset_ends_every_open_session(client, make_client, customer_data, sent):
    signed_in = make_client()
    response = signed_in.post("/auth/register/customer", json=customer_data)
    headers = {"Authorization": f"Bearer {response.json()['access_token']}"}
    ask(client, customer_data["email"])
    assert signed_in.get("/auth/me", headers=headers).status_code == 200

    reset(client, token_in(sent[0]))
    assert signed_in.get("/auth/me", headers=headers).status_code == 401
    assert signed_in.post("/auth/refresh").status_code == 401


def test_a_used_link_and_older_links_stop_working(client, customer_headers, customer_data, sent):
    ask(client, customer_data["email"])
    ask(client, customer_data["email"])
    older, newer = map(token_in, sent)
    assert reset(client, newer).status_code == 204
    assert reset(client, newer, "another-password").status_code == 400
    assert reset(client, older, "another-password").status_code == 400
    assert login(client, customer_data["email"], NEW_PASSWORD) == 200


def test_a_link_works_once_when_used_twice_at_the_same_time(
    make_client, customer_headers, customer_data, sent
):
    ask(make_client(), customer_data["email"])
    token = token_in(sent[0])
    with ThreadPoolExecutor(4) as pool:
        codes = sorted(pool.map(lambda _: reset(make_client(), token).status_code, range(4)))
    assert codes == [204, 400, 400, 400]


def test_expired_and_made_up_links_are_refused(client, customer_headers, customer_data, sent, db):
    ask(client, customer_data["email"])
    db.execute(
        update(PasswordResetToken).values(expires_at=datetime.now(UTC) - timedelta(seconds=1))
    )
    db.commit()
    expired, made_up = reset(client, token_in(sent[0])), reset(client, "made-up")
    assert expired.status_code == made_up.status_code == 400
    assert expired.json() == made_up.json()
    assert login(client, customer_data["email"], customer_data["password"]) == 200


def test_a_short_password_is_refused_and_the_link_still_works(
    client, customer_headers, customer_data, sent
):
    ask(client, customer_data["email"])
    assert reset(client, token_in(sent[0]), "short").status_code == 422
    assert reset(client, token_in(sent[0])).status_code == 204


def test_unknown_admin_and_suspended_accounts_get_no_email(
    client, admin_headers, customer_headers, customer_data, sent, db
):
    db.execute(update(User).where(User.role == "customer").values(is_active=False))
    db.commit()
    for email in ("nobody@example.com", "admin@example.com", customer_data["email"]):
        ask(client, email)
    assert sent == []


def test_an_account_suspended_after_asking_cannot_be_reset(
    client, customer_headers, customer_data, sent, db
):
    ask(client, customer_data["email"])
    db.execute(update(User).values(is_active=False))
    db.commit()
    assert reset(client, token_in(sent[0])).status_code == 400


def test_one_person_gets_at_most_three_emails_an_hour(
    client, customer_headers, customer_data, sent, db
):
    for _ in range(4):
        ask(client, customer_data["email"])
    assert len(sent) == 3

    db.execute(
        update(PasswordResetToken).values(
            created_at=PasswordResetToken.created_at - timedelta(hours=2),
            expires_at=PasswordResetToken.expires_at - timedelta(hours=2),
        )
    )
    db.commit()
    ask(client, customer_data["email"])
    assert len(sent) == 4


def test_asking_is_rate_limited(client, sent):
    codes = [
        client.post("/auth/forgot-password", json={"email": "nobody@example.com"}).status_code
        for _ in range(6)
    ]
    assert codes == [204] * 5 + [429]


def test_without_an_email_key_the_visitor_is_told(client, customer_headers, sent, monkeypatch):
    monkeypatch.setattr(get_settings(), "brevo_api_key", None)
    response = client.post("/auth/forgot-password", json={"email": "asha@example.com"})
    assert response.status_code == 503
    assert "cannot send emails" in response.json()["detail"]


@pytest.mark.parametrize("failure", ["refused", "unreachable"])
def test_a_brevo_failure_is_logged_without_the_link(
    client, customer_headers, customer_data, monkeypatch, caplog, failure
):
    def post(url, **options):
        if failure == "unreachable":
            raise httpx.ConnectError("no route")
        return httpx.Response(401, json={"message": "Key not found"})

    monkeypatch.setattr("app.services.email_service.httpx.post", post)
    ask(client, customer_data["email"])
    assert ("Key not found" if failure == "refused" else "no route") in caplog.text
    assert "reset-password?token" not in caplog.text
    assert "test-key" not in caplog.text


def test_links_use_the_address_that_render_gives(monkeypatch):
    monkeypatch.delenv("SITE_URL")
    monkeypatch.setenv("RENDER_EXTERNAL_URL", "https://site.onrender.com")
    assert Settings(_env_file=None).site_url == "https://site.onrender.com"
