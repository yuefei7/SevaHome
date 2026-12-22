import pytest

ROUTES = {
    "customer": ("GET", "/customers/me"),
    "provider": ("GET", "/providers/me"),
    "admin": ("GET", "/admin/users"),
}


@pytest.mark.parametrize("owner", ROUTES)
@pytest.mark.parametrize("role", ROUTES)
def test_each_role_reaches_only_its_own_routes(client, request, role, owner):
    headers = request.getfixturevalue(f"{role}_headers")
    method, path = ROUTES[owner]
    response = client.request(method, path, headers=headers)
    assert response.status_code == (200 if role == owner else 403)


@pytest.mark.parametrize("path", [path for _, path in ROUTES.values()] + ["/auth/me"])
def test_protected_routes_need_a_token(client, path):
    assert client.get(path).status_code == 401


def test_admin_lists_and_filters_users(client, admin_headers, customer_headers, provider_headers):
    everyone = client.get("/admin/users", headers=admin_headers).json()
    assert everyone["total"] == 3
    assert "password" not in str(everyone)

    providers = client.get("/admin/users?role=provider", headers=admin_headers).json()
    assert providers["total"] == 1
    assert providers["items"][0]["full_name"] == "Bikash Rai"

    page = client.get("/admin/users?limit=1&offset=1", headers=admin_headers).json()
    assert page["total"] == 3
    assert len(page["items"]) == 1
