# SYTYCC Backend

Django REST API and PostgreSQL queue for accounts, problems, test cases, and submissions. The worker sends source and inputs to a separate judge service. Django retains expected outputs and records verdicts.

Clone the three repositories as siblings:

```text
sytycc-backend/
sytycc-frontend/
sytycc-judge/
```

Run from this directory with Docker using Linux containers:

```bash
docker compose up --build
```

The frontend runs at http://localhost:5173. Django admin is at http://localhost:8000/admin/. Startup applies migrations and seeds **Sum Two Integers**.

To create a local administrator from standalone Git Bash on Windows:

```bash
winpty docker compose exec backend python manage.py createsuperuser
```

From a terminal with Docker TTY support, use the same command without `winpty`. To run the backend tests and check migrations:

```bash
docker compose exec -T backend python manage.py test
docker compose exec -T backend python manage.py makemigrations --check --dry-run
```

Use `docker compose up --build db backend frontend` to work on the site and API while the judge is offline. The current judge is a development prototype with significant per-case overhead.
