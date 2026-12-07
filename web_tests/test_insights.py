import pytest
import core
from supplier_web import create_app

@pytest.fixture
def site(tmp_path, monkeypatch):
    monkeypatch.setattr(core, 'DB_PATH', str(tmp_path/'insights.db'))
    app=create_app(tmp_path/'insights.db', testing=True)
    return app,app.test_client()

def csrf(c):
    return c.get('/api/csrf').json['csrf']

def account(app,c,email='monitor@example.com',admin=False):
    password='TestMonitor2026'
    assert c.post('/register',data=dict(csrf=csrf(c),full_name='Test Monitor',email=email,password=password,password2=password)).status_code==302
    if admin:
        assert app.test_cli_runner().invoke(args=['web-admin',email]).exit_code==0
    assert c.post('/login',data=dict(csrf=csrf(c),email=email,password=password)).status_code==302

def test_dashboard_charts(site):
    a,c=site; account(a,c)
    r=c.get('/dashboard'); assert r.status_code==200 and b'ss-data' in r.data and b'ss-trend' in r.data

def test_monitor_requires_login(site):
    a,c=site; assert c.get('/monitor').status_code==302

def test_viewer_cannot_change_location(site):
    a,c=site; account(a,c)
    assert c.post('/monitor/1/location',data=dict(csrf=csrf(c),city='Test',lat='51',lon='71')).status_code==403

def test_location_validation_and_persistence(site):
    a,c=site; account(a,c,admin=True)
    assert c.post('/monitor/1/location',data=dict(csrf=csrf(c),city='Test city',lat='999',lon='71')).status_code==302
    with core.db() as db: assert db.execute('SELECT COUNT(*) FROM web_locations').fetchone()[0]==0
    assert c.post('/monitor/1/location',data=dict(csrf=csrf(c),city='Test city',lat='51.1',lon='71.4')).status_code==302
    with core.db() as db: assert db.execute('SELECT latitude FROM web_locations WHERE supplier_id=1').fetchone()[0]==51.1
    assert b'Test city' in c.get('/monitor').data

def test_watchlist_and_csrf(site):
    a,c=site; account(a,c)
    assert c.post('/monitor/1/watch',data={'watch':'1'}).status_code==400
    assert c.post('/monitor/1/watch',data=dict(csrf=csrf(c),watch='1')).status_code==302
    with core.db() as db: assert db.execute('SELECT COUNT(*) FROM web_watchlist').fetchone()[0]==1
    assert c.post('/monitor/1/watch',data=dict(csrf=csrf(c),watch='0')).status_code==302
    with core.db() as db: assert db.execute('SELECT COUNT(*) FROM web_watchlist').fetchone()[0]==0
