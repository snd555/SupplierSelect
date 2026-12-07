import shutil
from pathlib import Path
import pytest
import core
from supplier_web import create_app
from openpyxl import load_workbook
import io

@pytest.fixture
def client(tmp_path):
    original=core.DB_PATH
    app=create_app(tmp_path/"test.db",testing=True)
    c=app.test_client()
    yield c,app
    core.DB_PATH=original

def token(c): return c.get("/api/csrf").json["csrf"]
def register(c,email="test@example.com"):
    return c.post("/register",data=dict(csrf=token(c),full_name="Test User",email=email,password="SecurePass123",password2="SecurePass123"))
def login(c,email="test@example.com"):
    return c.post("/login",data=dict(csrf=token(c),email=email,password="SecurePass123"))
def test_auth(client):
    c,a=client
    assert c.get("/api/suppliers").status_code==401
    assert c.post("/register").status_code==400
    assert register(c).status_code==302
    assert login(c).status_code==302
    assert c.get("/dashboard").status_code==200
    assert c.get("/admin").status_code==403
    assert c.post("/api/suppliers",json={"name":"X"},headers={"X-CSRF-Token":token(c)}).status_code==403
def test_admin_and_analysis(client):
    c,a=client
    register(c); login(c)
    assert a.test_cli_runner().invoke(args=["web-admin","test@example.com"]).exit_code==0
    assert c.get("/admin").status_code==200
    headers={"X-CSRF-Token":token(c)}
    r=c.post("/api/suppliers",json={"name":"New"},headers=headers)
    assert r.status_code==200
    i=r.json["id"]
    assert c.patch(f"/api/suppliers/{i}",json={"category":"Food"},headers=headers).status_code==200
    for method in ("TOPSIS","AHP"):
        r=c.post("/api/analysis",json={"dataset_id":1,"method":method},headers=headers)
        assert r.status_code==200
        assert len(r.json["ranking"])==3
        assert all(0<=x["score"]<=1 for x in r.json["ranking"])
    assert c.delete(f"/api/suppliers/{i}",headers=headers).status_code==200
    assert len(c.get("/api/history").json)>=2
    assert "История" in load_workbook(io.BytesIO(c.get("/export").data)).sheetnames
    for url in ("/","/suppliers","/analysis","/history","/profile","/scores"):
        assert c.get(url).status_code==200
def test_roles(client):
    c,a=client
    register(c);login(c)
    a.test_cli_runner().invoke(args=["web-admin","test@example.com"])
    register(c,"other@example.com")
    with core.db() as db: uid=db.execute("SELECT id FROM users WHERE email='other@example.com'").fetchone()[0]
    assert c.post(f"/admin/{uid}",data={"csrf":token(c),"role":"staff","active":"0"}).status_code==302
    assert login(c,"other@example.com").status_code==400
