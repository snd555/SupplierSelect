"""Web-only dashboard and supplier monitoring; existing desktop data remains intact."""
import math
from collections import Counter
from flask import render_template, request, g, redirect, url_for, abort, flash
import core


def collect():
    with core.db() as db:
        suppliers = [dict(r) for r in db.execute('SELECT id,name,category,status FROM suppliers ORDER BY name')]
        history = [dict(r) for r in db.execute('SELECT id,created,method,best,score,dataset FROM history ORDER BY id DESC LIMIT 500')]
        criteria = [dict(r) for r in db.execute('SELECT id,name,kind,weight,unit FROM criteria ORDER BY id')]
        datasets = [dict(r) for r in db.execute('SELECT id,name FROM datasets ORDER BY id')]
        scored = {(r['dataset_id'],r['supplier_id']):r['n'] for r in db.execute('SELECT dataset_id,supplier_id,COUNT(DISTINCT criterion_id) n FROM scores WHERE value IS NOT NULL AND criterion_id IN (SELECT id FROM criteria) GROUP BY dataset_id,supplier_id')}
        locations = {r['supplier_id']:dict(r) for r in db.execute('SELECT * FROM web_locations')}
        watches = {r[0] for r in db.execute('SELECT supplier_id FROM web_watchlist WHERE user_id=?',(g.user['id'],))}
    total = len(criteria)*len(datasets)
    for s in suppliers:
        s['coverage'] = round(100*sum(min(len(criteria),scored.get((d['id'],s['id']),0)) for d in datasets)/total) if total else 0
        s['location'] = locations.get(s['id'])
        s['watch'] = s['id'] in watches
        s['attention'] = s['status'] != 'Активен' or s['coverage'] < 100
    return dict(suppliers=suppliers,history=history,criteria=criteria,datasets=datasets,
                statuses=dict(Counter(s['status'] for s in suppliers)),categories=dict(Counter(s['category'] or 'Без категории' for s in suppliers)))


def install(app, permit):
    with core.db() as db:
        db.execute('CREATE TABLE IF NOT EXISTS web_locations(supplier_id INTEGER PRIMARY KEY, city TEXT NOT NULL, latitude REAL NOT NULL CHECK(latitude BETWEEN -90 AND 90), longitude REAL NOT NULL CHECK(longitude BETWEEN -180 AND 180), updated TEXT NOT NULL)')
        db.execute('CREATE TABLE IF NOT EXISTS web_watchlist(user_id INTEGER NOT NULL, supplier_id INTEGER NOT NULL, PRIMARY KEY(user_id,supplier_id))')

    @app.context_processor
    def insight_context():
        if request.endpoint == 'dashboard' and g.user:
            return {'insights':collect()}
        return {}

    @app.get('/monitor')
    @permit()
    def monitor():
        return render_template('monitor.html', insights=collect())

    @app.post('/monitor/<int:supplier_id>/location')
    @permit('admin','staff')
    def monitor_location(supplier_id):
        with core.db() as db:
            if not db.execute('SELECT id FROM suppliers WHERE id=?',(supplier_id,)).fetchone(): abort(404)
            if request.form.get('remove')=='1':
                db.execute('DELETE FROM web_locations WHERE supplier_id=?',(supplier_id,))
            else:
                city=request.form.get('city','').strip()
                try:
                    lat=float(request.form.get('lat','')); lon=float(request.form.get('lon',''))
                except (TypeError,ValueError):
                    flash('Введите числовые координаты.'); return redirect(url_for('monitor'))
                if not city or len(city)>150 or not math.isfinite(lat) or not math.isfinite(lon) or not -90<=lat<=90 or not -180<=lon<=180:
                    flash('Проверьте город, широту (−90…90) и долготу (−180…180).'); return redirect(url_for('monitor'))
                db.execute('INSERT INTO web_locations VALUES(?,?,?,?,?) ON CONFLICT(supplier_id) DO UPDATE SET city=excluded.city,latitude=excluded.latitude,longitude=excluded.longitude,updated=excluded.updated',(supplier_id,city,lat,lon,core.now()))
        flash('Местоположение обновлено.'); return redirect(url_for('monitor'))

    @app.post('/monitor/<int:supplier_id>/watch')
    @permit()
    def monitor_watch(supplier_id):
        with core.db() as db:
            if not db.execute('SELECT id FROM suppliers WHERE id=?',(supplier_id,)).fetchone(): abort(404)
            if request.form.get('watch')=='1': db.execute('INSERT OR IGNORE INTO web_watchlist VALUES(?,?)',(g.user['id'],supplier_id))
            else: db.execute('DELETE FROM web_watchlist WHERE user_id=? AND supplier_id=?',(g.user['id'],supplier_id))
        return redirect(url_for('monitor'))
