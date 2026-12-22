import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings
from app.frontend import add_frontend

SECRET = "x" * 32


@pytest.mark.parametrize("scheme", ["postgres", "postgresql", "postgresql+psycopg"])
def test_host_database_urls_use_the_installed_driver(scheme):
    settings = Settings(database_url=f"{scheme}://u:p@host/db", jwt_secret=SECRET)
    assert settings.database_url == "postgresql+psycopg://u:p@host/db"


@pytest.fixture
def site(tmp_path):
    folder = tmp_path / "dist"
    (folder / "assets").mkdir(parents=True)
    (folder / "index.html").write_text("the app")
    (folder / "favicon.svg").write_text("icon")
    (folder / "assets" / "index.js").write_text("script")
    (tmp_path / "secret.txt").write_text("secret")
    app = FastAPI()
    add_frontend(app, folder)
    return TestClient(app)


@pytest.mark.parametrize("path", ["/", "/login", "/admin"])
def test_pages_open_the_app(site, path):
    assert site.get(path).text == "the app"


def test_files_are_served(site):
    assert site.get("/favicon.svg").text == "icon"
    assert site.get("/assets/index.js").text == "script"


@pytest.mark.parametrize("path", ["/api/v1/missing", "/assets/missing.js"])
def test_missing_api_routes_and_assets_are_404(site, path):
    assert site.get(path).status_code == 404


def test_files_outside_the_folder_are_not_served(site):
    assert site.get("/%2e%2e/secret.txt").text == "the app"


def test_a_missing_build_stops_the_app(tmp_path):
    with pytest.raises(RuntimeError):
        add_frontend(FastAPI(), tmp_path)


def test_rate_limit_counts_visitors_behind_a_proxy_separately(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "client_ip_header", "CF-Connecting-IP")
    login = {"email": "nobody@example.com", "password": "wrong-password"}

    def attempt(address):
        headers = {"CF-Connecting-IP": address}
        return client.post("/auth/login", json=login, headers=headers).status_code

    assert [attempt("203.0.113.1") for _ in range(6)] == [401] * 5 + [429]
    assert attempt("203.0.113.2") == 401


def test_rate_limit_ignores_the_header_unless_configured(client):
    login = {"email": "nobody@example.com", "password": "wrong-password"}
    codes = [
        client.post(
            "/auth/login", json=login, headers={"CF-Connecting-IP": f"203.0.113.{i}"}
        ).status_code
        for i in range(6)
    ]
    assert codes[-1] == 429
