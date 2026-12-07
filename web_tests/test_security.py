import pytest
import core
from supplier_web import create_app


@pytest.fixture
def client(monkeypatch, tmp_path):
    database = tmp_path / "security.db"
    monkeypatch.setattr(core, "DB_PATH", str(database))
    app = create_app(database=database, testing=True)
    return app.test_client()


def token(client):
    return client.get("/api/csrf").json["csrf"]


def login_user(client):
    password = "SecurityTest123"

    response = client.post("/register", data={
        "csrf": token(client),
        "full_name": "Security Tester",
        "email": "security@example.com",
        "password": password,
        "password2": password
    })
    assert response.status_code == 302

    response = client.post("/login", data={
        "csrf": token(client),
        "email": "security@example.com",
        "password": password
    })
    assert response.status_code == 302


def test_empty_password(client):
    response = client.post("/register", data={
        "csrf": token(client),
        "full_name": "Security Tester",
        "email": "empty@example.com",
        "password": "",
        "password2": ""
    })
    assert response.status_code == 400

    print("\n[SECURITY] Empty password rejected")


def test_invalid_login(client):
    response = client.post("/login", data={
        "csrf": token(client),
        "email": "unknown@example.com",
        "password": "WrongPassword123"
    })
    assert response.status_code in (400, 401)
    assert client.get("/api/suppliers").status_code == 401

    print("\n[SECURITY] Invalid login rejected")


def test_unauthorized_api(client):
    response = client.get("/api/suppliers")
    assert response.status_code == 401

    print("\n[SECURITY] Unauthorized API access: 401")


def test_invalid_json(client):
    login_user(client)

    response = client.post(
        "/api/analysis",
        data='{"dataset_id":',
        content_type="application/json",
        headers={"X-CSRF-Token": token(client)}
    )
    assert response.status_code == 400

    print("\n[SECURITY] Invalid JSON rejected: 400")


def test_admin_access_denied(client):
    login_user(client)

    response = client.get("/admin")
    assert response.status_code == 403

    response = client.post(
        "/api/suppliers",
        json={"name": "Forbidden supplier"},
        headers={"X-CSRF-Token": token(client)}
    )
    assert response.status_code == 403

    print("\n[SECURITY] Administrator actions denied: 403")
