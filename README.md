# Warehouse Management System: API

Django + Django REST Framework API for the IIT Bombay warehouse take-home. The React UI is in https://github.com/dhanwalkarjay/wms-ui, which also holds the main documentation ([README](https://github.com/dhanwalkarjay/wms-ui#readme), `DESIGN.md`, `AI_USAGE.md`).

Hosted API: https://wms-api-6ljs.onrender.com (health check: `/health/`)

## Runtime

Python 3.11.9 was used for local verification. Python 3.12 is the deployment target.

## Setup

### Windows PowerShell

```bash
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

$env:EVAL_ADMIN_USERNAME="demo_admin"; $env:EVAL_ADMIN_PASSWORD="<your-local-admin-password>"
$env:EVAL_AUDITOR_USERNAME="demo_auditor"; $env:EVAL_AUDITOR_PASSWORD="<your-local-auditor-password>"
$env:EVAL_TECHNICIAN_USERNAME="demo_technician"; $env:EVAL_TECHNICIAN_PASSWORD="<your-local-technician-password>"
$env:CORS_ALLOWED_ORIGINS="http://127.0.0.1:3100"

python manage.py migrate --noinput
python manage.py seed_demo
python manage.py runserver 127.0.0.1:8001 --noreload
```

### macOS/Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

export EVAL_ADMIN_USERNAME=demo_admin EVAL_ADMIN_PASSWORD='<your-local-admin-password>'
export EVAL_AUDITOR_USERNAME=demo_auditor EVAL_AUDITOR_PASSWORD='<your-local-auditor-password>'
export EVAL_TECHNICIAN_USERNAME=demo_technician EVAL_TECHNICIAN_PASSWORD='<your-local-technician-password>'
export CORS_ALLOWED_ORIGINS=http://127.0.0.1:3100

python manage.py migrate --noinput
python manage.py seed_demo
python manage.py runserver 127.0.0.1:8001 --noreload
```

Replace each password placeholder with a different local password; do not commit real passwords. `seed_demo` uses the configured usernames (falling back to `demo_admin`, `demo_auditor` and `demo_technician` if omitted). If a role's password variable is missing, that user is skipped. It ensures the 25 locations and shuttle exist. It creates eight sample pallets and matching LOAD events only when there are no pallets and no stock events; it adds missing sample-history dates and updates today's occupancy snapshot on every run. With the same usernames, reruns update the demo accounts without duplicating them. Changing usernames can create additional accounts. Existing pallet and stock-event records are not overwritten. The `.env.example` file is a reference; Django settings do not automatically load it.

## Environment variables

| Variable | Purpose |
|---|---|
| `DJANGO_SECRET_KEY` | Set a unique secret, especially in production. If unset, settings currently use the insecure development fallback even when `DEBUG=0`. |
| `DEBUG` | `1` enables debug mode; if unset it defaults to `1`. Set `0` for hosting. |
| `DJANGO_ALLOWED_HOSTS` | Comma-separated hosts |
| `CORS_ALLOWED_ORIGINS` | Comma-separated UI origins, no trailing slash (default: localhost ports 3000) |
| `SQLITE_PATH` | SQLite file for local use (default `db.sqlite3`) |
| `DATABASE_URL` | Postgres URL; when set, it replaces SQLite |
| `EVAL_ADMIN_USERNAME` / `EVAL_ADMIN_PASSWORD` | Demo admin account |
| `EVAL_AUDITOR_USERNAME` / `EVAL_AUDITOR_PASSWORD` | Demo auditor account |
| `EVAL_TECHNICIAN_USERNAME` / `EVAL_TECHNICIAN_PASSWORD` | Demo technician account |

See `.env.example` for example values. The file is not loaded automatically. Never commit real secrets or passwords.

## Tests

```bash
python manage.py test
```

Last verified local run (2026-11-28): 5 tests passed. The end-to-end Playwright suite lives in the UI repository.

## API summary

Routes below are under `/api/` and use `Authorization: Token <key>` unless marked public. `/health/` is public.

| Route | Roles |
|---|---|
| `POST /api/auth/login/` | Public |
| `POST /api/auth/logout/`, `GET /api/auth/me/` | Any authenticated role |
| `GET /api/warehouse/map/`, `GET /api/pallets/`, `GET /api/pallets/<id>/`, `GET /api/shuttle/` | Any authenticated role |
| `POST /api/pallets/load/`, `POST /api/locations/<code>/unload/` | technician, admin |
| `GET /api/dashboard/summary/`, `GET /api/dashboard/history/`, `GET /api/dashboard/events/` | auditor, admin |
| `/api/users/` and `/api/users/<id>/` (list, create, update, set-password, soft-deactivate) | admin |

Handled API errors return JSON with `code`, `message` and `fields`. Common responses include 400 (validation or invalid credentials), 401 (authentication), 403 (permission), 404 (not found) and 409 (business conflict). Unexpected server errors are not guaranteed to use this JSON shape.

## Local vs hosted

Locally the API uses SQLite and `runserver`. The deployment is configured for gunicorn with WhiteNoise on Render and Neon Postgres through `DATABASE_URL`; in code, `DATABASE_URL` selects the configured database and otherwise SQLite is used. Row locking (`select_for_update`) is effective on PostgreSQL; SQLite ignores row locks, so the partial unique location constraint is the final guard against two active pallets at one location. The free Render service may sleep when idle and delay the first request.

## Layout

`accounts/` (user model, auth, user admin) · `warehouse/` (models, services, views, `seed_demo`) · `config/` (settings, urls) · `evaluation.json` (evaluator setup).