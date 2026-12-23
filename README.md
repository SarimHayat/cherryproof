# TalentMatch

An explainable recruitment intelligence platform. TalentMatch turns resumes and job descriptions into structured data, then shows how relevant each candidate is to a job and why.

> **In development.** Phases 1 to 9 of 10 are built: the database, accounts and sign-in, turning resumes and job descriptions into structured details you can check and correct, matching candidates to jobs with an explained score, finding and comparing candidates, charts about them, an assistant that answers questions from your records, and an evaluation. How well documents are read has been [measured](evaluation/report.md). How well candidates are ranked has not: that needs 200 judgements by hand. See [DEVELOPMENT_STATUS.md](DEVELOPMENT_STATUS.md).

Scores describe relevance to a job description. They are not hiring recommendations, and the system never rejects a candidate.

## Architecture

```mermaid
flowchart LR
    UI[React app] -->|REST| API[FastAPI backend]
    API --> DB[(PostgreSQL)]
    API --> Files[Private file storage]
    API --> Worker[Background worker]
    API -.->|question only, optional| Ollama[Ollama]
    Worker --> NLP[talentmatch_nlp<br/>pure Python engine]
    Worker --> DB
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

4. Download the English language file for OCR (4 MB). It lets TalentMatch read scanned resumes. The Tesseract OCR engine itself is already inside PyMuPDF, so there is no separate installer:

   ```powershell
   New-Item -ItemType Directory -Force .local\tessdata | Out-Null
   curl.exe -L -o .local\tessdata\eng.traineddata https://github.com/tesseract-ocr/tessdata_fast/raw/4.1.0/eng.traineddata
   ```

   Without this file everything else works, and scanned resumes are reported as needing OCR.

5. Download the language model that compares meanings (90 MB). It runs on your own computer:

   ```powershell
   uv run python scripts/download_model.py
   ```

6. Start the database and create the tables. Run the second command again after every update:

   ```powershell
   .\scripts\db.ps1 start
   uv run alembic -c backend/alembic.ini upgrade head
   ```

7. Start the API:

   ```powershell
   uv run uvicorn app.main:app
   ```

   Press Ctrl+C to stop it. While changing backend code you can add `--reload`, but on Windows uvicorn sometimes stops at "Reloading...". If it does, press Ctrl+C and start it again.

8. In a second terminal, start the user interface, then open <http://localhost:5173>:

   ```powershell
   Set-ExecutionPolicy -Scope Process Bypass -Force
   . .\scripts\env.ps1
   npm --prefix frontend run dev
   ```

The API documentation is at <http://127.0.0.1:8000/docs>.

Stop the database with `.\scripts\db.ps1 stop`.

To try the app without real personal data, create four invented resumes and two invented job descriptions in `samples/`:

```powershell
uv run python scripts/make_samples.py
```

Upload the resumes on the Resumes page. For a job, open its `.txt` file, copy the text and paste it on the Add a job page.

## Configuration

| Variable | Purpose |
|---|---|
| `TALENTMATCH_ENVIRONMENT` | `development`, `test` or `production` |
| `TALENTMATCH_DATABASE_URL` | Database used by the app |
| `TALENTMATCH_TEST_DATABASE_URL` | Database the tests erase. Its name must end in `_test` |
| `TALENTMATCH_JWT_SECRET` | Signs access tokens. Required, at least 32 characters |
| `TALENTMATCH_ACCESS_TOKEN_MINUTES` | Access token lifetime. Default 15 |
| `TALENTMATCH_SESSION_DAYS` | Days until a user must sign in again. Default 7 |
| `TALENTMATCH_ALLOW_REGISTRATION` | Set to `false` to stop new accounts. Default `true` |
| `TALENTMATCH_STORAGE_DIR` | Where uploaded files are kept. Default `storage`, which Git ignores |
| `TALENTMATCH_TESSDATA_DIR` | Folder with the OCR language file. Default `.local/tessdata` |
| `TALENTMATCH_MODEL_DIR` | Folder with the language model. Default `.local/models/all-MiniLM-L6-v2` |
| `TALENTMATCH_OLLAMA_MODEL` | Optional. A model in Ollama that helps the assistant to understand questions. Off by default |
| `TALENTMATCH_OLLAMA_URL` | Address of Ollama. Default `http://127.0.0.1:11434` |
| `TALENTMATCH_MAX_UPLOAD_MB` | Largest accepted resume. Default 10 |
| `TALENTMATCH_MAX_FILES_PER_UPLOAD` | Most resumes in one upload. Default 20 |
| `TALENTMATCH_MAX_STORAGE_MB_PER_ACCOUNT` | Room for one account's resumes. Default 2000 |
| `TALENTMATCH_PARSE_TIMEOUT_SECONDS` | Time allowed to read one resume. Default 120 |

## Tests

```powershell
uv run pytest
uv run ruff check .
npm --prefix frontend test
npm --prefix frontend run lint
```

The database must be running for `pytest`, and the language model must be downloaded.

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
6. Changing the password in Settings signs out all other devices. Deleting the account removes every job, candidate, score and file.

## How resumes are read

1. An upload is checked by its content, not its name. Exact duplicates, empty, oversized and unsupported files are refused with a reason.
2. The file is stored under a random name in a private folder. It can only be downloaded through the API by the recruiter who uploaded it.
3. A background worker reads it in a separate process with a time limit, so a damaged or hostile file cannot stop the app.
4. Pages without text go through OCR.
5. Rules find contact details, jobs, dates, education and skills. Each one is saved with the line it came from and a confidence level. Anything not found stays empty.
6. The recruiter can correct every detail. Corrections are marked as edited, and the original evidence is kept.

Resume text is only ever treated as data. No language model is involved.

## How job descriptions are read

1. The recruiter pastes the description. Rules find the job title, skills, experience, education, responsibilities and other requirements, and keep the sentence each one came from.
2. A skill is *required* only when the description asks for it. A skill that is only mentioned, for example in the duties, is listed as *preferred* and marked "Check this".
3. "React or Angular" is kept as one requirement that either skill meets.
4. Lines about personal characteristics such as age, gender or nationality are left out, and the recruiter is told which ones.
5. Every job starts as a draft. The recruiter corrects the requirements, then opens the job.
6. Changing the description later never changes the requirements silently. The app says they may be out of date and offers to read them again.

## How candidates are matched

Open a job, choose **Matches**, then **Match candidates**. Each score is made up of four parts, and every part is shown with its evidence:

| Part | Default weight | How it is calculated |
|---|---|---|
| Skills | 40% | The share of requested skills the resume shows. When a job has both kinds, required skills decide 75% and preferred skills 25% |
| Meaning | 35% | A small language model (all-MiniLM-L6-v2) finds the closest resume text for the job title and each requirement. The similarities are averaged |
| Relevant experience | 25% | Years in relevant jobs, divided by the years asked for. A job counts in full, for half, or not at all, with the reason shown. Months in two jobs at once count once |
| Shared words | 0% | TF-IDF, a classic method, shown for comparison |

- **The weights are a starting point, not validated hiring criteria.** Each recruiter can change them under Settings.
- When a job gives a part nothing to measure, its weight is shared among the others. It is never shown as zero.
- Names, contact details, location, employers, schools and education dates are not used. A test changes all of them and checks that the score stays exactly the same.
- A change to a job, candidate or weight marks the affected scores as out of date. Only those are calculated again, and earlier results are kept in the database.
- The language model runs locally. No resume text leaves your computer.

## How candidates are compared

- Tick two to four candidates, choose **Compare**, and pick a job. Each row is one thing the job asks for, with the resume line that shows it.
- Only up-to-date scores are compared. If one is missing or out of date, the app asks you to update it first, so nobody is measured with older requirements or weights.
- Schools are left out of the comparison, as they are in matching.
- To record who applied, tick candidates and choose **Add to a job**. This does not change any score.

## What the analytics count

- Everything on the Analytics page is counted from your own jobs, candidates, applications and saved scores. If there is nothing to count, the page says so.
- Skill coverage is the share of scored candidates whose resume shows a required skill. "Not found" means the app did not find it, not that nobody has it.
- Candidates without usable job dates are left out of the experience chart, and the page says how many.
- Every chart has a table view with the same numbers.

## How the assistant answers

1. Rules turn the question into a lookup: what is asked, which skills, how many years, which people and which job.
2. The database answers it. The reply is put together from those records, with links and the resume lines behind them.
3. If the rules do not understand the question and you have set `TALENTMATCH_OLLAMA_MODEL`, a local language model chooses the lookup instead. The page says when this happened.

- The model never receives resumes, names or jobs from the database, and never writes an answer. So it cannot invent a qualification, and instructions hidden in a resume cannot reach it. What you type yourself is sent to it.
- To use it, install [Ollama](https://ollama.com), run `ollama pull llama3.2:3b`, and set `TALENTMATCH_OLLAMA_MODEL=llama3.2:3b` in `.env`.

## How it is evaluated

- 20 invented resumes and 10 invented jobs, with an answer key written before the software read them.
- **Reading:** the first run read every word, but only 58% of employers and 76% of skills were right. The rules were improved afterwards, and the [report](evaluation/report.md) shows both runs and every remaining mistake.
- **Ranking:** not measured yet. A person judges all 200 pairs of a job and a resume, and then five ways of ranking are compared with a random order.
- [How it works, and what it cannot show](evaluation/README.md)

## Documentation

- [Security review](docs/security.md)
- [Design](docs/design/design.md): matching method, schema, API and limitations
- [Contributing](CONTRIBUTING.md)

## License

[AGPL-3.0](LICENSE), chosen because the PDF library PyMuPDF uses the same license.

The TF-IDF word list is based on the O*NET 31.1 Database (CC BY 4.0). See the [attribution](nlp/talentmatch_nlp/data/README.md).
