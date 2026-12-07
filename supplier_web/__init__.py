import os, secrets, hmac, math, json, io, click
from pathlib import Path
from functools import wraps
from flask import Flask, request, session, g, render_template, redirect, url_for, abort, jsonify, send_file, flash
import core, auth
from openpyxl import Workbook

def create_app(database=None, testing=False):
    if database: core.DB_PATH = str(database)
    app = Flask(__name__)
    app.config.update(TESTING=testing, SECRET_KEY=os.environ.get("SUPPLIER_SECRET") or secrets.token_hex(32), SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax", SESSION_COOKIE_SECURE=os.environ.get("SUPPLIER_HTTPS")=="1", MAX_CONTENT_LENGTH=1024*1024)
    core.init_db()
    with core.db() as c:
        c.execute("CREATE TABLE IF NOT EXISTS web_roles(user_id INTEGER PRIMARY KEY, role TEXT NOT NULL CHECK(role IN ('admin','staff','viewer')), active INTEGER NOT NULL DEFAULT 1)")
    def rows(sql, args=()):
        with core.db() as c: return [dict(r) for r in c.execute(sql,args)]
    def change(sql,args=()):
        with core.db() as c: return c.execute(sql,args).lastrowid
    @app.before_request
    def guard():
        session.setdefault("csrf", secrets.token_hex(32))
        g.user=None
        if session.get("uid"):
            found=rows("SELECT u.id,u.full_name,u.email,u.phone,u.organization,COALESCE(r.role,'viewer') role,COALESCE(r.active,1) active FROM users u LEFT JOIN web_roles r ON r.user_id=u.id WHERE u.id=?", (session["uid"],))
            if found and found[0]["active"]: g.user=found[0]
        if request.method not in ("GET","HEAD","OPTIONS"):
            token=request.headers.get("X-CSRF-Token") or request.form.get("csrf","")
            if not hmac.compare_digest(token,session["csrf"]): abort(400,"Invalid CSRF token")
    @app.context_processor
    def context(): return dict(user=g.user,csrf=session["csrf"])
    def permit(*roles):
        def deco(fn):
            @wraps(fn)
            def wrapped(*a,**kw):
                if not g.user:
                    if request.path.startswith("/api/"): abort(401)
                    return redirect(url_for("login"))
                if roles and g.user["role"] not in roles: abort(403)
                return fn(*a,**kw)
            return wrapped
        return deco
    def data(): return request.get_json() if request.is_json else request.form
    def output(payload, endpoint):
        if request.path.startswith("/api/"): return jsonify(payload)
        flash("Изменения сохранены")
        return redirect(url_for(endpoint))
    @app.errorhandler(400)
    @app.errorhandler(401)
    @app.errorhandler(403)
    @app.errorhandler(404)
    def err(e):
        if request.path.startswith("/api/"): return jsonify(error=e.description),e.code
        return render_template("error.html",message=e.description),e.code
    @app.errorhandler(ValueError)
    @app.errorhandler(auth.AuthError)
    @app.errorhandler(core.DbError)
    def invalid(e):
        if request.path.startswith("/api/"): return jsonify(error=str(e)),400
        return render_template("error.html",message=str(e)),400
    @app.get("/")
    def home(): return render_template("home.html")
    @app.route("/login",methods=["GET","POST"])
    def login():
        if request.method=="POST":
            d=data(); u=rows("SELECT u.*,COALESCE(r.active,1) active FROM users u LEFT JOIN web_roles r ON r.user_id=u.id WHERE email=?",(d.get("email","").strip(),))
            if not u or not u[0]["active"] or not auth.verify_password(d.get("password",""),u[0]["pw_hash"],u[0]["salt"]): abort(400,"Неверные данные входа")
            session.clear(); session["uid"]=u[0]["id"]; session["csrf"]=secrets.token_hex(32)
            return redirect(url_for("dashboard"))
        return render_template("auth.html",register=False)
    @app.route("/register",methods=["GET","POST"])
    def register():
        if request.method=="POST":
            d=data()
            if len(d.get("password",""))<10: raise ValueError("Минимум 10 символов")
            u=auth.register(d.get("full_name",""),d.get("email",""),d.get("password",""),d.get("password2",""))
            return redirect(url_for("login"))
        return render_template("auth.html",register=True)
    @app.post("/logout")
    def logout(): session.clear(); return redirect(url_for("home"))
    @app.get("/dashboard")
    @permit()
    def dashboard():
        counts = {
            "suppliers": rows("SELECT COUNT(*) n FROM suppliers")[0]["n"],
            "datasets": rows("SELECT COUNT(*) n FROM datasets")[0]["n"],
            "history": rows("SELECT COUNT(*) n FROM history")[0]["n"]
        }
        return render_template("dashboard.html",counts=counts,history=rows("SELECT * FROM history ORDER BY id DESC LIMIT 8"))
    @app.get("/suppliers")
    @app.get("/api/suppliers")
    @permit()
    def suppliers():
        s=rows("SELECT * FROM suppliers ORDER BY id")
        return jsonify(s) if request.path.startswith("/api/") else render_template("suppliers.html",suppliers=s)
    @app.post("/suppliers")
    @app.post("/api/suppliers")
    @permit("admin","staff")
    def add_supplier():
        d=data(); name=d.get("name","").strip()
        if not name: raise ValueError("Введите название")
        status=d.get("status","Активен")
        if status not in core.STATUSES: raise ValueError("Некорректный статус")
        i=change("INSERT INTO suppliers(name,category,contact,status) VALUES(?,?,?,?)",(name,d.get("category",""),d.get("contact",""),status))
        return output({"id":i},"suppliers")
    @app.post("/suppliers/<int:i>")
    @app.put("/api/suppliers/<int:i>")
    @app.patch("/api/suppliers/<int:i>")
    @permit("admin","staff")
    def edit_supplier(i):
        d=data(); s=rows("SELECT * FROM suppliers WHERE id=?",(i,))
        if not s: abort(404)
        old=s[0]; name=d.get("name",old["name"]).strip(); status=d.get("status",old["status"])
        if not name or status not in core.STATUSES: raise ValueError("Некорректные данные")
        change("UPDATE suppliers SET name=?,category=?,contact=?,status=? WHERE id=?",(name,d.get("category",old["category"]),d.get("contact",old["contact"]),status,i))
        return output({"id":i},"suppliers")
    @app.post("/suppliers/<int:i>/archive")
    @permit("admin")
    def archive(i):
        change("UPDATE suppliers SET status='Неактивен' WHERE id=?",(i,))
        return output({"archived":i},"suppliers")

    @app.delete("/api/suppliers/<int:i>")
    @permit("admin")
    def delete_supplier(i):
        with core.db() as con:
            supplier = con.execute(
                "SELECT id FROM suppliers WHERE id=?", (i,)
            ).fetchone()
            if supplier is None:
                abort(404)
            count = con.execute(
                "SELECT COUNT(*) FROM suppliers"
            ).fetchone()[0]
            if count <= 1:
                abort(400, "Cannot delete the last supplier")
            con.execute(
                "DELETE FROM scores WHERE supplier_id=?", (i,)
            )
            con.execute(
                "DELETE FROM suppliers WHERE id=?", (i,)
            )
        return jsonify(deleted=i), 200

    @app.route("/profile",methods=["GET","POST"])
    @permit()
    def profile():
        if request.method=="POST":
            d=data(); auth.update_profile(g.user["id"],d.get("full_name",""),d.get("email",""),d.get("phone",""),d.get("organization",""))
            return redirect(url_for("profile"))
        return render_template("profile.html")
    @app.get("/admin")
    @permit("admin")
    def admin():
        return render_template("admin.html",users=rows("SELECT u.id,u.full_name,u.email,COALESCE(r.role,'viewer') role,COALESCE(r.active,1) active FROM users u LEFT JOIN web_roles r ON r.user_id=u.id"))
    @app.post("/admin/<int:i>")
    @permit("admin")
    def admin_update(i):
        d=data(); role=d.get("role"); active=int(d.get("active","0"))
        if i==g.user["id"] or role not in ("admin","staff","viewer") or active not in (0,1) or not auth.get_user(i): abort(400)
        change("INSERT INTO web_roles VALUES(?,?,?) ON CONFLICT(user_id) DO UPDATE SET role=excluded.role,active=excluded.active",(i,role,active))
        return output({}, "admin")
    @app.cli.command("web-admin")
    @click.argument("email")
    def web_admin(email):
        u=rows("SELECT id FROM users WHERE email=?",(email,))
        if not u: raise click.ClickException("Register the account first.")
        change("INSERT INTO web_roles VALUES(?,'admin',1) ON CONFLICT(user_id) DO UPDATE SET role='admin',active=1",(u[0]["id"],))
        click.echo("Admin granted.")
    def calculate(d):
        did=int(d.get("dataset_id",0)); method=d.get("method","TOPSIS")
        if method not in ("TOPSIS","AHP"): raise ValueError("Неверный метод")
        ds=rows("SELECT * FROM datasets WHERE id=?",(did,))
        if not ds: abort(404)
        criteria=rows("SELECT * FROM criteria ORDER BY id")
        sups=rows("SELECT * FROM suppliers WHERE status='Активен' ORDER BY id")
        scores={(r["supplier_id"],r["criterion_id"]):r["value"] for r in rows("SELECT * FROM scores WHERE dataset_id=?",(did,))}
        matrix=[]; eligible=[]
        for s in sups:
            vals=[scores.get((s["id"],c["id"])) for c in criteria]
            if all(v is not None and math.isfinite(v) and v>=0 for v in vals): matrix.append(vals); eligible.append(s)
        if not criteria or len(matrix)<2: raise ValueError("Нужны минимум два активных поставщика с полными оценками")
        weights=[float(d.get("w_"+str(c["id"]),c["weight"])) for c in criteria]
        if any(not math.isfinite(w) or w<=0 for w in weights): raise ValueError("Веса должны быть положительными")
        weights=core.ahp_weights(weights) if method=="AHP" else [w/sum(weights) for w in weights]
        for c,w in zip(criteria,weights): c["weight"]=w
        ranking=sorted([dict(name=s["name"],score=v,values=m) for s,v,m in zip(eligible,core.topsis(matrix,weights,[c["kind"] for c in criteria]),matrix)],key=lambda r:-r["score"])
        result=dict(dataset=ds[0]["name"],dataset_id=did,method="AHP + TOPSIS" if method=="AHP" else method,criteria=criteria,ranking=ranking,created=core.now(),excluded=len(sups)-len(eligible))
        advice=core.local_advice(result)
        if os.environ.get("SUPPLIER_ENABLE_AI")=="1": advice=core.ai_advice(result)
        result["advice"]=advice
        return result
    @app.route("/analysis",methods=["GET","POST"])
    @app.post("/api/analysis")
    @permit()
    def analysis():
        result=None
        if request.method=="POST":
            result=calculate(data())
            best=result["ranking"][0]
            change("INSERT INTO history(created,method,best,score,dataset,ranking,ai_text,user) VALUES(?,?,?,?,?,?,?,?)",(result["created"],result["method"],best["name"],best["score"],result["dataset"],json.dumps(result["ranking"],ensure_ascii=False),result["advice"]["text"],g.user["email"]))
            if request.path.startswith("/api/"): return jsonify(result)
        return render_template("analysis.html",datasets=rows("SELECT * FROM datasets"),criteria=rows("SELECT * FROM criteria"),result=result)
    @app.route("/scores",methods=["GET","POST"])
    @permit("admin","staff")
    def scores():
        if request.method=="POST":
            d=data(); did,sid,cid=map(int,(d["dataset_id"],d["supplier_id"],d["criterion_id"])); value=float(d["value"])
            if not math.isfinite(value) or value<0: raise ValueError("Некорректная оценка")
            for table,i in (("datasets",did),("suppliers",sid),("criteria",cid)):
                if not rows({
                "datasets": "SELECT id FROM datasets WHERE id=?",
                "suppliers": "SELECT id FROM suppliers WHERE id=?",
                "criteria": "SELECT id FROM criteria WHERE id=?"
            }[table], (i,)): abort(404)
            change("INSERT INTO scores VALUES(?,?,?,?) ON CONFLICT(dataset_id,supplier_id,criterion_id) DO UPDATE SET value=excluded.value",(did,sid,cid,value))
            return redirect(url_for("scores"))
        return render_template("scores.html",datasets=rows("SELECT * FROM datasets"),suppliers=rows("SELECT * FROM suppliers"),criteria=rows("SELECT * FROM criteria"))
    @app.get("/history")
    @app.get("/api/history")
    @permit()
    def history():
        h=rows("SELECT * FROM history ORDER BY id DESC")
        return jsonify(h) if request.path.startswith("/api/") else render_template("history.html",history=h)
    @app.get("/export")
    @permit()
    def export():
        wb=Workbook(); ws=wb.active; ws.title="Поставщики"; ws.append(["ID","Название","Категория","Контакт","Статус"])
        def clean(v): return "'"+v if isinstance(v,str) and v.startswith(("=","+","-","@")) else v
        for r in rows("SELECT * FROM suppliers"): ws.append([clean(r[k]) for k in ("id","name","category","contact","status")])
        ws=wb.create_sheet("История"); ws.append(["Дата","Метод","Набор","Лидер","Балл"])
        for r in rows("SELECT * FROM history"): ws.append([clean(r[k]) for k in ("created","method","dataset","best","score")])
        for ws in wb:
            ws.freeze_panes="A2"; ws.auto_filter.ref=ws.dimensions
        buf=io.BytesIO(); wb.save(buf); buf.seek(0)
        return send_file(buf,download_name="SupplierSelect.xlsx",as_attachment=True,mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    @app.get("/api/csrf")
    def csrf(): return jsonify(csrf=session["csrf"])
    # SupplierSelect insights upgrade
    from .insights import install as install_insights
    install_insights(app, permit)
    return app
