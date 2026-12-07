import pytest
import core

from supplier_web import create_app


@pytest.fixture
def api(monkeypatch, tmp_path):
    database = tmp_path / "integration.db"
    monkeypatch.setattr(core, "DB_PATH", str(database))

    app = create_app(database=database, testing=True)
    client = app.test_client()

    def token():
        return client.get("/api/csrf").json["csrf"]

    email = "integration@example.com"
    password = "TestPassword123"

    response = client.post("/register", data={
        "csrf": token(),
        "full_name": "Integration Tester",
        "email": email,
        "password": password,
        "password2": password
    })
    assert response.status_code == 302

    result = app.test_cli_runner().invoke(
        args=["web-admin", email]
    )
    assert result.exit_code == 0

    response = client.post("/login", data={
        "csrf": token(),
        "email": email,
        "password": password
    })
    assert response.status_code == 302

    headers = {"X-CSRF-Token": token()}

    return client, headers


def create_supplier(client, headers):
    response = client.post(
        "/api/suppliers",
        json={
            "name": "Integration Supplier",
            "category": "Equipment",
            "contact": "test@example.com",
            "status": "Активен"
        },
        headers=headers
    )
    assert response.status_code in (200, 201)
    return response.json["id"]


def test_api_get_suppliers(api):
    client, headers = api
    response = client.get("/api/suppliers")

    assert response.status_code == 200
    assert isinstance(response.json, list)

    print("GET /api/suppliers -> 200 OK")


def test_api_post_supplier(api):
    client, headers = api
    supplier_id = create_supplier(client, headers)

    with core.db() as con:
        row = con.execute(
            "SELECT name FROM suppliers WHERE id=?",
            (supplier_id,)
        ).fetchone()

    assert row is not None
    assert row["name"] == "Integration Supplier"

    print("POST -> Supplier saved in SQLite")


def test_api_put_supplier(api):
    client, headers = api
    supplier_id = create_supplier(client, headers)

    response = client.put(
        f"/api/suppliers/{supplier_id}",
        json={
            "name": "Updated Supplier",
            "category": "Logistics",
            "contact": "updated@example.com",
            "status": "Активен"
        },
        headers=headers
    )

    assert response.status_code == 200

    with core.db() as con:
        row = con.execute(
            "SELECT name, category FROM suppliers WHERE id=?",
            (supplier_id,)
        ).fetchone()

    assert row["name"] == "Updated Supplier"
    assert row["category"] == "Logistics"

    print("PUT -> 200 OK; SQLite record updated")


def test_api_delete_supplier(api):
    client, headers = api
    supplier_id = create_supplier(client, headers)

    with core.db() as con:
        con.execute(
            "INSERT INTO scores VALUES (?, ?, ?, ?)",
            (1, supplier_id, 1, 100)
        )

    response = client.delete(
        f"/api/suppliers/{supplier_id}",
        headers=headers
    )
    assert response.status_code == 200

    with core.db() as con:
        row = con.execute(
            "SELECT id FROM suppliers WHERE id=?",
            (supplier_id,)
        ).fetchone()

        scores = con.execute(
            "SELECT COUNT(*) FROM scores WHERE supplier_id=?",
            (supplier_id,)
        ).fetchone()[0]

    assert row is None
    assert scores == 0

    print("DELETE -> 200 OK; supplier and scores deleted")


def test_api_invalid_data(api):
    client, headers = api

    response = client.post(
        "/api/suppliers",
        json={"name": ""},
        headers=headers
    )

    assert response.status_code == 400

    print("Invalid POST -> 400 Bad Request")
    print(response.json)


def test_database_transaction_rollback(api):
    with core.db() as con:
        before = con.execute(
            "SELECT COUNT(*) FROM suppliers"
        ).fetchone()[0]

    with pytest.raises(core.DbError):
        with core.db() as con:
            con.execute(
                "INSERT INTO suppliers(name) VALUES (?)",
                ("Rollback Supplier",)
            )
            con.execute(
                "INSERT INTO suppliers(name) VALUES (NULL)"
            )

    with core.db() as con:
        after = con.execute(
            "SELECT COUNT(*) FROM suppliers"
        ).fetchone()[0]

        row = con.execute(
            "SELECT id FROM suppliers WHERE name=?",
            ("Rollback Supplier",)
        ).fetchone()

    assert before == after
    assert row is None

    print("Transaction error detected")
    print(f"Records before: {before}")
    print(f"Records after:  {after}")
    print("ROLLBACK: SUCCESS")
