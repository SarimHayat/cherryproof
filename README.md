# TalentMatch

An explainable recruitment intelligence platform. TalentMatch turns resumes and job descriptions into structured data, then shows how relevant each candidate is to a job and why.

> **In development.** Phases 1 and 2 of 10 are built: the database, accounts and sign-in, and the first screens. Resume processing and matching do not exist yet. See [DEVELOPMENT_STATUS.md](DEVELOPMENT_STATUS.md).

Scores describe relevance to a job description. They are not hiring recommendations, and the system never rejects a candidate.

## Architecture

```mermaid
flowchart LR
    UI[React app] -->|REST| API[FastAPI backend]
    API --> DB[(PostgreSQL)]
    API --> Files[Private file storage<br/>planned]
    API --> NLP[talentmatch_nlp<br/>pure Python engine]
    Bench[Evaluation<br/>planned] --> NLP
```

The NLP engine knows nothing about the web app, so the API and the evaluation run exactly the same matching code.

| Folder | Purpose |
|---|---|
| `backend/` | REST API, database models and migrations |
| `nlp/` | Parsing, extraction, matching and evaluation engine |
| `frontend/` | React user interface |
| `scripts/` | Local development helpers |
| `docs/` | Design and implementation plans |

## Installation (Windows)

You need [Python 3.13](https://www.python.org/downloads/), [uv](https://docs.astral.sh/uv/), [Node.js 26](https://nodejs.org/) and Git. Everything else is stored inside the project folder.

1. In the project folder, load the environment. Do this in every new terminal:

   ```powershell
   Set-ExecutionPolicy -Scope Process Bypass -Force
   . .\scripts\env.ps1
   ```

   The first line allows scripts in this terminal only. Windows blocks them by default.

2. Install the packages and create your settings file:

   ```powershell
   uv sync
   npm --prefix frontend ci
   Copy-Item .env.example .env
   uv run python -c "import secrets; print(secrets.token_urlsafe(48))"
   ```

   Paste the printed value after `TALENTMATCH_JWT_SECRET=` in `.env`.

3. Download the PostgreSQL 18 Windows x64 **zip archive** from [EDB](https://www.enterprisedb.com/download-postgresql-binaries), and extract its `pgsql` folder to `.local\pgsql`.

4. Start the database and create the tables:

   ```powershell
   .\scripts\db.ps1 start
   uv run alembic -c backend/alembic.ini upgrade head
   ```

5. Start the API:

   ```powershell
   uv run uvicorn app.main:app --reload
   ```

6. In a second terminal, start the user interface, then open <http://localhost:5173>:

   ```powershell
   Set-ExecutionPolicy -Scope Process Bypass -Force
   . .\scripts\env.ps1
   npm --prefix frontend run dev
   ```

The API documentation is at <http://127.0.0.1:8000/docs>.

Stop the database with `.\scripts\db.ps1 stop`.

## Configuration

| Variable | Purpose |
|---|---|
| `TALENTMATCH_ENVIRONMENT` | `development`, `test` or `production` |
| `TALENTMATCH_DATABASE_URL` | Database used by the app |
| `TALENTMATCH_TEST_DATABASE_URL` | Database the tests erase. Its name must end in `_test` |
| `TALENTMATCH_JWT_SECRET` | Signs access tokens. Required, at least 32 characters |
| `TALENTMATCH_ACCESS_TOKEN_MINUTES` | Access token lifetime. Default 15 |
| `TALENTMATCH_SESSION_DAYS` | Days until a user must sign in again. Default 7 |

## Tests

```powershell
uv run pytest
uv run ruff check .
npm --prefix frontend test
npm --prefix frontend run lint
```

The database must be running for `pytest`.

After changing an API endpoint, update the frontend's types:

```powershell
uv run python scripts/export_openapi.py
npm --prefix frontend run api:types
```

## How sign-in works

1. Passwords are hashed with Argon2id. The original is never stored.
2. Signing in returns a 15-minute access token, which the page keeps in memory only, and a session cookie that page scripts cannot read.
3. When the access token expires, the page uses the cookie to get another one.
4. Every request checks that the session is still active, so signing out takes effect immediately.
5. After 10 failed attempts on one account from one address, sign-in is blocked for up to 15 minutes.

## Documentation

- [Design](docs/design/design.md): matching method, schema, API and limitations
- [Contributing](CONTRIBUTING.md)

## License

[AGPL-3.0](LICENSE), chosen because the PDF library PyMuPDF uses the same license.
