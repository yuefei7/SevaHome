from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta

import jwt
import pytest
from sqlalchemy import func, select, update

from app.core.config import get_settings
from app.models import RefreshToken, User


def bearer(response):
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def error_fields(response):
    return {error["loc"][-1] for error in response.json()["detail"]}


def login_data(data):
    return {"email": data["email"], "password": data["password"]}


def test_register_customer_signs_in(client, customer_data, db):
    response = client.post("/auth/register/customer", json=customer_data)

    assert response.status_code == 201
    user = response.json()["user"]
    assert user["role"] == "customer"
    assert user["full_name"] == "Asha Tamang"
    assert user["phone"] == "+9779841234567"
    assert "password" not in response.text
    assert client.get("/auth/me", headers=bearer(response)).json() == user

    stored = db.scalar(select(User.password_hash))
    assert stored.startswith("$argon2id$")


def test_register_provider_starts_unverified(client, provider_data):
    response = client.post("/auth/register/provider", json=provider_data)

    assert response.status_code == 201
    assert response.json()["user"]["role"] == "provider"
    profile = client.get("/providers/me", headers=bearer(response)).json()
    assert profile["district"] == "Lalitpur"
    assert profile["years_experience"] == 4
    assert profile["verification_status"] == "unsubmitted"


def test_role_cannot_be_chosen_at_registration(client, customer_data):
    response = client.post("/auth/register/customer", json=customer_data | {"role": "admin"})
    assert response.json()["user"]["role"] == "customer"


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("email", "not-an-email"),
        ("phone", "12345"),
        ("phone", "+919841234567"),
        ("password", "short"),
        ("full_name", "  "),
        ("full_name", "Asha\x00"),
    ],
)
def test_register_rejects_bad_input(client, customer_data, field, value):
    response = client.post("/auth/register/customer", json=customer_data | {field: value})
    assert response.status_code == 422
    assert error_fields(response) == {field}


def test_provider_district_must_be_in_the_valley(client, provider_data):
    response = client.post("/auth/register/provider", json=provider_data | {"district": "Pokhara"})
    assert response.status_code == 422
    assert error_fields(response) == {"district"}


def test_email_and_phone_are_unique_across_roles(client, customer_data, provider_data):
    client.post("/auth/register/customer", json=customer_data)

    same_email = provider_data | {"email": "ASHA@Example.com"}
    response = client.post("/auth/register/provider", json=same_email)
    assert response.status_code == 409
    assert error_fields(response) == {"email"}

    same_phone = provider_data | {"phone": "+977 984-1234567"}
    response = client.post("/auth/register/provider", json=same_phone)
    assert response.status_code == 409
    assert error_fields(response) == {"phone"}


def test_simultaneous_registrations_create_one_account(make_client, customer_data, db):
    def register(_):
        return make_client().post("/auth/register/customer", json=customer_data).status_code

    with ThreadPoolExecutor(5) as pool:
        statuses = sorted(pool.map(register, range(5)))

    assert statuses == [201, 409, 409, 409, 409]
    assert db.scalar(select(func.count()).select_from(User)) == 1


def test_login_ignores_email_case(client, customer_data):
    client.post("/auth/register/customer", json=customer_data)
    login = login_data(customer_data) | {"email": "Asha@EXAMPLE.com"}
    assert client.post("/auth/login", json=login).status_code == 200


def test_login_failure_does_not_reveal_whether_account_exists(client, customer_data):
    client.post("/auth/register/customer", json=customer_data)
    wrong_password = client.post(
        "/auth/login", json=login_data(customer_data) | {"password": "wrong-password"}
    )
    unknown_email = client.post(
        "/auth/login", json={"email": "nobody@example.com", "password": "wrong-password"}
    )
    assert wrong_password.status_code == unknown_email.status_code == 401
    assert wrong_password.json() == unknown_email.json()


def test_login_is_rate_limited(client):
    login = {"email": "nobody@example.com", "password": "wrong-password"}
    statuses = [client.post("/auth/login", json=login).status_code for _ in range(6)]
    assert statuses == [401] * 5 + [429]


def test_refresh_cookie_is_http_only_and_only_its_hash_is_stored(client, customer_data, db):
    response = client.post("/auth/register/customer", json=customer_data)

    cookie = response.headers["set-cookie"]
    assert "HttpOnly" in cookie
    assert "SameSite=lax" in cookie
    assert "Path=/api/v1/auth" in cookie
    assert db.scalar(select(RefreshToken.token_hash)) != client.cookies["refresh_token"]


def test_refresh_returns_a_working_access_token(client, customer_data):
    client.post("/auth/register/customer", json=customer_data)
    response = client.post("/auth/refresh")
    assert response.status_code == 200
    assert client.get("/auth/me", headers=bearer(response)).status_code == 200


def test_refresh_needs_a_valid_cookie(client):
    assert client.post("/auth/refresh").status_code == 401
    client.cookies.set("refresh_token", "made-up")
    assert client.post("/auth/refresh").status_code == 401


def test_expired_session_cannot_be_refreshed(client, customer_data, db):
    client.post("/auth/register/customer", json=customer_data)
    db.execute(update(RefreshToken).values(expires_at=datetime.now(UTC) - timedelta(seconds=1)))
    db.commit()
    assert client.post("/auth/refresh").status_code == 401


def test_logout_ends_this_session_only(make_client, customer_data):
    phone, laptop = make_client(), make_client()
    phone_auth = bearer(phone.post("/auth/register/customer", json=customer_data))
    laptop_auth = bearer(laptop.post("/auth/login", json=login_data(customer_data)))
    old_cookie = phone.cookies["refresh_token"]

    assert phone.post("/auth/logout").status_code == 204

    assert "refresh_token" not in phone.cookies
    assert phone.get("/auth/me", headers=phone_auth).status_code == 401
    phone.cookies.set("refresh_token", old_cookie)
    assert phone.post("/auth/refresh").status_code == 401
    assert laptop.get("/auth/me", headers=laptop_auth).status_code == 200


def test_suspended_user_is_locked_out_at_once(client, customer_data, db):
    auth = bearer(client.post("/auth/register/customer", json=customer_data))
    db.execute(update(User).values(is_active=False))
    db.commit()

    assert client.get("/auth/me", headers=auth).status_code == 401
    assert client.post("/auth/refresh").status_code == 401
    assert client.post("/auth/login", json=login_data(customer_data)).status_code == 403


def test_tampered_and_expired_tokens_are_rejected(client, customer_data):
    token = client.post("/auth/register/customer", json=customer_data).json()["access_token"]
    claims = jwt.decode(token, options={"verify_signature": False})
    past = datetime.now(UTC) - timedelta(minutes=1)
    bad_tokens = [
        "nonsense",
        jwt.encode(claims, "another-secret-that-is-long-enough-too", algorithm="HS256"),
        jwt.encode(claims | {"exp": past}, get_settings().jwt_secret, algorithm="HS256"),
        jwt.encode(claims, None, algorithm="none"),
    ]
    for bad in bad_tokens:
        response = client.get("/auth/me", headers={"Authorization": f"Bearer {bad}"})
        assert response.status_code == 401
