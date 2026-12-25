import logging
import threading
import time

import pytest
from sqlalchemy import select, update

from app.core import security
from app.core.config import get_settings
from app.core.database import REQUEST_CONNECTIONS
from app.core.headers import SecurityHeaders
from app.main import app
from app.models import User
from app.routers import services
from tests.conftest import PASSWORD


@pytest.mark.parametrize("path", ["/health", "/missing", "/admin/users"])
def test_every_answer_switches_on_the_browsers_protection(client, path):
    headers = client.get(path).headers
    assert headers["X-Content-Type-Options"] == "nosniff"
    assert headers["X-Frame-Options"] == "DENY"
    policy = headers["Content-Security-Policy"]
    assert "default-src 'self'" in policy
    assert "frame-ancestors 'none'" in policy
    assert "unsafe" not in policy
    assert "wss://sewa.example" in policy


def test_https_is_required_only_where_the_site_has_it(monkeypatch):
    assert "Strict-Transport-Security" not in SecurityHeaders(app).headers
    monkeypatch.setattr(get_settings(), "cookie_secure", True)
    assert "Strict-Transport-Security" in SecurityHeaders(app).headers


@pytest.mark.parametrize("password", ["12345678", "password", "PassWord", "iloveyou"])
def test_common_passwords_are_refused(client, customer_data, password):
    data = customer_data | {"password": password}
    response = client.post("/auth/register/customer", json=data)
    assert response.status_code == 422
    assert "harder to guess" in response.text


def test_accounts_made_before_the_rule_can_still_log_in(client, customer_data, db):
    assert client.post("/auth/register/customer", json=customer_data).is_success
    # A common password, hashed with the settings used before.
    old = security.PasswordHash((security.Argon2Hasher(),)).hash("password")
    db.execute(update(User).values(password_hash=old))
    db.commit()
    login = {"email": customer_data["email"], "password": "password"}
    assert client.post("/auth/login", json=login).is_success
    db.expire_all()
    new = db.scalar(select(User.password_hash))
    assert new != old and "m=19456,t=2,p=1" in new
    assert client.post("/auth/login", json=login).is_success


def test_refused_logins_are_logged_without_the_email(client, customer_data, caplog):
    client.post("/auth/register/customer", json=customer_data)
    login = {"email": customer_data["email"], "password": "wrong-password"}
    with caplog.at_level(logging.WARNING):
        client.post("/auth/login", json=login)
        client.post("/auth/login", json=login | {"password": PASSWORD})
    lines = [r.getMessage() for r in caplog.records if r.name == "app.routers.auth"]
    assert lines == ["Login refused for testclient: Incorrect email or password"]


def test_a_crowd_does_not_lock_up_the_site(client, monkeypatch):
    """Far more requests at once than there are database connections or worker threads. They
    used to take every thread while waiting for a connection, and then all stood still."""
    real = services.category_service.list_active

    def slow(db):
        rows = real(db)  # takes a connection
        time.sleep(0.02)
        return rows

    monkeypatch.setattr(services.category_service, "list_active", slow)
    codes = []
    with client:  # one event loop for all threads, as on the real server
        crowd = [
            threading.Thread(target=lambda: codes.append(client.get("/services").status_code))
            for _ in range(REQUEST_CONNECTIONS * 8)
        ]
        started = time.monotonic()
        for thread in crowd:
            thread.start()
        for thread in crowd:
            thread.join()
    assert codes == [200] * len(crowd)
    assert time.monotonic() - started < 10
