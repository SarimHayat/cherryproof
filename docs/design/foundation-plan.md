# Phase 1 Foundation Implementation Plan

**Goal:** A tested repository with the full database schema on real PostgreSQL, a health endpoint and CI.

**Architecture:** A uv workspace with `backend` (FastAPI, SQLAlchemy, Alembic) and `nlp` (pure Python). Portable PostgreSQL runs from `.local/`.

**Tech Stack:** Python 3.13, FastAPI, SQLAlchemy 2.1, Alembic, psycopg 3, PostgreSQL 18, pytest, ruff, GitHub Actions.

**Spec:** `docs/design/design.md`

## Global Constraints

- Nothing is written to C:. All caches and data go in `D:\Project\.local`.
- No secrets in git. Configuration comes from environment variables prefixed `TALENTMATCH_`.
- `talentmatch_nlp` must not import FastAPI, SQLAlchemy or `app`.
- Tests use a separate database whose name ends in `_test`.

## Review Focus

- Same resume uploaded twice by one owner is rejected; by two owners it is allowed.
- Emails differing only in case cannot both register: mixed case is rejected by the database.
- Deleting a candidate leaves no orphan rows.
- Scores outside 0 to 1, or a "not applicable" component stored as 0, must not pass silently.
- Tests pointed at the development database must refuse to run.

### Task 1: Workspace and local database

**Files:** `pyproject.toml`, `backend/pyproject.toml`, `nlp/pyproject.toml`, `.gitignore`, `.env.example`, `scripts/env.ps1`, `scripts/db.ps1`

**Produces:** `scripts/db.ps1 start|stop|status`; databases `talentmatch` and `talentmatch_test` on 127.0.0.1:5433.

- [x] `uv sync` succeeds and spaCy, PyTorch, scikit-learn and PyMuPDF import
- [x] `db.ps1 start` creates the cluster on first run, and both databases accept connections
- [x] Commit

### Task 2: Configuration, app and health check

**Files:** `backend/app/core/config.py`, `backend/app/core/database.py`, `backend/app/main.py`, `backend/app/api/health.py`; tests `test_config.py`, `test_health.py`

**Produces:** `Settings`, `get_settings()`, `get_db()`, `create_app() -> FastAPI`

- [x] Failing tests: `GET /api/v1/health` returns 200 `{"status":"ok","database":"ok"}`, and 503 without leaking the connection string when the database is down
- [x] Implement, pass, commit

### Task 3: Models and migration

**Files:** `backend/app/models/*.py`, `backend/alembic.ini`, `backend/alembic/env.py`, `backend/alembic/versions/0001_initial_schema.py`; tests `test_migrations.py`, `test_models.py`

**Produces:** the 16 tables in the spec, exported from `app.models`

- [x] Failing tests: upgrade, downgrade to empty, upgrade again; models and migration agree; every foreign key has an index; each Review Focus rule
- [x] Implement, pass, commit

### Task 4: Boundary test, CI and project files

**Files:** `nlp/tests/test_boundary.py`, `.github/workflows/ci.yml`, `LICENSE`, `README.md`, `CONTRIBUTING.md`, `DEVELOPMENT_STATUS.md`

- [x] Boundary test fails if the NLP package imports a web or database library
- [x] CI runs ruff and pytest against PostgreSQL 18
- [x] Full suite and ruff pass; status file updated; commit
