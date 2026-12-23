# TalentMatch

An explainable recruitment intelligence platform. TalentMatch turns resumes and job descriptions into structured data, then shows how relevant each candidate is to a job and why.

> **In development.** Phase 1 of 10 (repository, database schema and API skeleton) is built. Resume processing, matching and the user interface do not exist yet. See [DEVELOPMENT_STATUS.md](DEVELOPMENT_STATUS.md).

Scores describe relevance to a job description. They are not hiring recommendations, and the system never rejects a candidate.

## Architecture

```mermaid
flowchart LR
    UI[React app<br/>planned] -->|REST| API[FastAPI backend]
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
| `scripts/` | Local development helpers |
| `docs/` | Design and implementation plans |

## Installation (Windows)

You need [Python 3.13](https://www.python.org/downloads/), [uv](https://docs.astral.sh/uv/) and Git. Everything else is stored inside the project folder.

1. In the project folder, load the environment. Do this in every new terminal:

   ```powershell
   . .\scripts\env.ps1
   ```

2. Install the Python packages and create your settings file:

   ```powershell
   uv sync
   Copy-Item .env.example .env
   ```

3. Download the PostgreSQL 18 Windows x64 **zip archive** from [EDB](https://www.enterprisedb.com/download-postgresql-binaries), and extract its `pgsql` folder to `.local\pgsql`.

4. Start the database and create the tables:

   ```powershell
   .\scripts\db.ps1 start
   uv run alembic -c backend/alembic.ini upgrade head
   ```

5. Start the API, then open <http://127.0.0.1:8000/docs>:

   ```powershell
   uv run uvicorn app.main:app --reload
   ```

Stop the database with `.\scripts\db.ps1 stop`.

## Configuration

| Variable | Purpose |
|---|---|
| `TALENTMATCH_ENVIRONMENT` | `development`, `test` or `production` |
| `TALENTMATCH_DATABASE_URL` | Database used by the app |
| `TALENTMATCH_TEST_DATABASE_URL` | Database the tests erase. Its name must end in `_test` |

## Tests

```powershell
uv run pytest
uv run ruff check .
```

The database must be running.

## Documentation

- [Design](docs/design/design.md): matching method, schema, API and limitations
- [Contributing](CONTRIBUTING.md)

## License

[AGPL-3.0](LICENSE), chosen because the PDF library PyMuPDF uses the same license.
