"""Who can reach what. Every API route is listed here with the roles that may use it, so a
new route fails the first test until someone decides who it is for."""

import re
import uuid

import pytest

from app.main import app
from tests.conftest import ADDRESS

ANYONE = {"visitor", "customer", "provider", "admin"}
SIGNED_IN = {"customer", "provider", "admin"}
BOTH_SIDES = {"customer", "provider"}
CUSTOMER = {"customer"}
PROVIDER = {"provider"}
ADMIN = {"admin"}

ACCESS = {
    "GET /health": ANYONE,
    "POST /auth/register/customer": ANYONE,
    "POST /auth/register/provider": ANYONE,
    "POST /auth/login": ANYONE,
    "POST /auth/refresh": ANYONE,  # needs the login cookie instead of a token
    "POST /auth/logout": ANYONE,
    "POST /auth/forgot-password": ANYONE,
    "POST /auth/reset-password": ANYONE,
    "POST /auth/ws-ticket": SIGNED_IN,
    "GET /auth/me": SIGNED_IN,
    "GET /customers/me": CUSTOMER,
    "PATCH /customers/me": CUSTOMER,
    "GET /customers/me/addresses": CUSTOMER,
    "POST /customers/me/addresses": CUSTOMER,
    "DELETE /customers/me/addresses/{address_id}": CUSTOMER,
    "GET /services": ANYONE,
    "GET /services/{slug}": ANYONE,
    "GET /providers": ANYONE,
    "GET /providers/me": PROVIDER,
    "PATCH /providers/me": PROVIDER,
    "POST /providers/me/photo": PROVIDER,
    "GET /providers/me/services": PROVIDER,
    "PUT /providers/me/services": PROVIDER,
    "GET /providers/me/availability": PROVIDER,
    "PUT /providers/me/availability": PROVIDER,
    "GET /providers/me/verification": PROVIDER,
    "POST /providers/me/verification": PROVIDER,
    "GET /providers/me/commission": PROVIDER,
    "GET /providers/{provider_id}": ANYONE,
    "GET /providers/{provider_id}/slots": ANYONE,
    "GET /providers/{provider_id}/reviews": ANYONE,
    "GET /photos/{photo_id}": ANYONE,
    "POST /bookings": CUSTOMER,
    "GET /bookings": BOTH_SIDES,
    "GET /bookings/{booking_id}": BOTH_SIDES,
    "POST /bookings/{booking_id}/review": CUSTOMER,
    "POST /bookings/{booking_id}/{action}": BOTH_SIDES,
    "POST /complaints": BOTH_SIDES,
    "POST /payments/{booking_id}/initiate": CUSTOMER,
    "POST /payments/esewa/{payment_id}/check": CUSTOMER,
    "POST /payments/test/{payment_id}/finish": CUSTOMER,
    "GET /conversations": BOTH_SIDES,
    "GET /conversations/{conversation_id}": BOTH_SIDES,
    "GET /conversations/{conversation_id}/messages": BOTH_SIDES,
    "POST /conversations/{conversation_id}/messages": BOTH_SIDES,
    "POST /conversations/{conversation_id}/read": BOTH_SIDES,
    "GET /notifications": BOTH_SIDES,
    "GET /notifications/unread": BOTH_SIDES,
    "POST /notifications/read-all": BOTH_SIDES,
    "POST /notifications/{notification_id}/read": BOTH_SIDES,
    "GET /admin/users": ADMIN,
    "PATCH /admin/users/{user_id}/suspend": ADMIN,
    "GET /admin/bookings": ADMIN,
    "GET /admin/complaints": ADMIN,
    "PATCH /admin/complaints/{complaint_id}": ADMIN,
    "GET /admin/analytics": ADMIN,
    "GET /admin/logs": ADMIN,
    "GET /admin/services": ADMIN,
    "POST /admin/services": ADMIN,
    "PATCH /admin/services/{category_id}": ADMIN,
    "DELETE /admin/services/{category_id}": ADMIN,
    "GET /admin/verifications": ADMIN,
    "GET /admin/verifications/{verification_id}/document": ADMIN,
    "POST /admin/verifications/{verification_id}/approve": ADMIN,
    "POST /admin/verifications/{verification_id}/reject": ADMIN,
    "GET /admin/payments": ADMIN,
    "GET /admin/reviews": ADMIN,
    "PATCH /admin/reviews/{review_id}/hide": ADMIN,
    "GET /admin/commission": ADMIN,
    "POST /admin/commission/{provider_id}/paid": ADMIN,
}


def test_every_route_is_listed():
    routes = {
        f"{method.upper()} {path.removeprefix('/api/v1')}"
        for path, methods in app.openapi()["paths"].items()
        for method in methods
    }
    assert routes == set(ACCESS)


@pytest.mark.parametrize("who", ["visitor", "customer", "provider", "admin"])
def test_each_role_reaches_only_its_routes(client, request, who):
    headers = {} if who == "visitor" else request.getfixturevalue(f"{who}_headers")
    wrong = []
    for route, allowed in ACCESS.items():
        method, path = route.split()
        path = path.replace("{action}", "accept")
        path = re.sub(r"\{\w+\}", str(uuid.uuid4()), path)
        # Made-up ids and empty bodies: someone who may use a route gets 404 or 422 at worst.
        status = client.request(method, path, headers=headers).status_code
        refused = 401 if who == "visitor" else 403
        if who in allowed:
            # Refreshing without the login cookie is refused for everyone.
            ok = status not in (401, 403) or route == "POST /auth/refresh"
        else:
            ok = status == refused
        if not ok:
            wrong.append(f"{who}: {route} answered {status}")
    assert wrong == []


def test_strangers_cannot_touch_someone_elses_records(
    client,
    make_client,
    make_provider,
    categories,
    customer_headers,
    customer_data,
    worker,
    act,
    pay,
    booking,
):
    """A second customer and a second worker, signed in, using the real ids of a booking
    between two other people."""
    act(booking, "accept", "provider")
    payment = pay(booking, "test").json()
    address = client.post("/customers/me/addresses", headers=customer_headers, json=ADDRESS).json()
    notification = client.get("/notifications", headers=customer_headers).json()["items"][0]
    id, chat = booking["id"], booking["conversation_id"]

    changes = {"email": "stranger@example.com", "phone": "9841000001"}
    signed_up = make_client().post("/auth/register/customer", json=customer_data | changes)
    stranger = {"Authorization": f"Bearer {signed_up.json()['access_token']}"}
    other_worker = make_provider({categories["cooking"]: 30000})

    for headers in (stranger, other_worker):
        attempts = [
            ("GET", f"/bookings/{id}", None),
            *[
                ("POST", f"/bookings/{id}/{action}", {"reason": "Not my booking"})
                for action in ("accept", "reject", "start", "complete", "cash-received", "confirm")
            ],
            ("POST", f"/bookings/{id}/cancel", {"reason": "Not my booking"}),
            ("POST", "/complaints", {"booking_id": id, "description": "Not my booking at all"}),
            ("GET", f"/conversations/{chat}", None),
            ("GET", f"/conversations/{chat}/messages", None),
            ("POST", f"/conversations/{chat}/messages", {"body": "Hello"}),
            ("POST", f"/conversations/{chat}/read", None),
            ("POST", f"/notifications/{notification['id']}/read", None),
        ]
        if headers is stranger:
            attempts += [
                ("DELETE", f"/customers/me/addresses/{address['id']}", None),
                ("POST", f"/bookings/{id}/review", {"rating": 1}),
                ("POST", f"/payments/{id}/initiate", {"method": "cash"}),
                ("POST", f"/payments/test/{payment['id']}/finish", {"succeed": True}),
            ]
        for method, path, body in attempts:
            response = client.request(method, path, headers=headers, json=body)
            assert response.status_code == 404, f"{method} {path}: {response.text}"
        for path in ("/bookings", "/conversations"):
            assert client.get(path, headers=headers).json()["total"] == 0

    after = client.get(f"/bookings/{id}", headers=customer_headers).json()
    assert after["status"] == "accepted"
    assert after["complaints"] == []
