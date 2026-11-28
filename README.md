# WMS API

Django 5 REST API for the warehouse management system.

## Requirements

- Python 3.11+ (Python 3.12 recommended)
- SQLite for local evaluation

## Setup

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python manage.py migrate --noinput
$env:EVAL_ADMIN_USERNAME="demo_admin"
$env:EVAL_ADMIN_PASSWORD="<placeholder-password>"
$env:EVAL_AUDITOR_USERNAME="demo_auditor"
$env:EVAL_AUDITOR_PASSWORD="<placeholder-password>"
$env:EVAL_TECHNICIAN_USERNAME="demo_technician"
$env:EVAL_TECHNICIAN_PASSWORD="<placeholder-password>"
python manage.py seed_demo
python manage.py runserver 127.0.0.1:8001 --noreload
```

macOS/Linux:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate --noinput
EVAL_ADMIN_USERNAME=demo_admin EVAL_ADMIN_PASSWORD='<placeholder>' \
EVAL_AUDITOR_USERNAME=demo_auditor EVAL_AUDITOR_PASSWORD='<placeholder>' \
EVAL_TECHNICIAN_USERNAME=demo_technician EVAL_TECHNICIAN_PASSWORD='<placeholder>' \
python manage.py seed_demo
python manage.py runserver 127.0.0.1:8001 --noreload
```

## Environment

`DJANGO_SECRET_KEY`, `DEBUG`, `DJANGO_ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS`, `SQLITE_PATH`, `DATABASE_URL`, and `EVAL_ADMIN_USERNAME/PASSWORD`, `EVAL_AUDITOR_USERNAME/PASSWORD`, `EVAL_TECHNICIAN_USERNAME/PASSWORD`.

Use `DATABASE_URL` for hosted Postgres. Hosted operation uses persistent Postgres and the same API behavior as SQLite; SQLite has weaker row locking.

## Test

```bash
python manage.py test
```

## Endpoints

`GET /health/`, `POST /api/auth/login/`, `POST /api/auth/logout/`, `GET /api/auth/me/`, map/pallet/load/unload/shuttle/dashboard endpoints, and admin user administration. See `evaluation.json` for setup and readiness configuration.
