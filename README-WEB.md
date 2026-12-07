# SupplierSelect Web
Python 3.12 / Flask / SQLite / HTML / CSS / JS.

## Mac
From the existing project folder:
```sh
python3 setup_web.py
source .venv/bin/activate
python -m pip install -r requirements-web.txt
export SUPPLIER_SECRET="$(python -c 'import secrets; print(secrets.token_hex(32))')"
python web_app.py
```
Open http://127.0.0.1:5050. Register a new account with a strong password, then in another terminal with the same venv run:
```sh
python -m flask --app web_app web-admin YOUR_EMAIL
```
Existing desktop accounts work; existing accounts default to viewer. Never promote the known demo account without changing its password. Roles: viewer (read and analysis), staff (supplier/score edits), admin (user role/block management, archive suppliers). Archiving preserves data. Web roles do not govern desktop access.
The desktop app and existing SQLite database are retained. Web startup adds only an auxiliary web_roles table to an existing initialized DB. New suppliers need complete scores; analysis excludes inactive and incomplete suppliers. AHP uses the original project's ratio-based importance approach, followed by TOPSIS, not a free-form pairwise comparison matrix.
AI advice works offline using the original deterministic rules. Optional external Claude requests require SUPPLIER_ENABLE_AI=1 and ANTHROPIC_API_KEY; enabling sends analysis data to the provider.
For shared deployment use HTTPS, SUPPLIER_HTTPS=1, a stable secret, production WSGI server and rate limiting; do not expose Flask development server publicly.
## Tests
```sh
python -m pytest web_tests -v
LOCUST_EMAIL=your-test@example.com LOCUST_PASSWORD='your-password' locust -f locustfile.py --host http://127.0.0.1:5050
```
Use a dedicated test database/account for load tests. GitHub Actions runs web tests on push and PR.
## API
GET /api/csrf: session CSRF token. POST /login with form email, password, csrf. Use session cookies and fresh token after login. GET /api/suppliers, POST /api/suppliers, PATCH /api/suppliers/:id, DELETE /api/suppliers/:id (archive), POST /api/analysis (dataset_id, method, optional w_ID), GET /api/history. Write requests require X-CSRF-Token header for JSON. GET /export yields XLSX.
