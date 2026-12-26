<div align="center">

<img src="docs/images/logo.svg" alt="" width="84">

# Cherryproof

**Shortlist candidates and see the proof: every score points to the lines in the resume behind it.**

[![CI](https://github.com/SarimHayat/cherryproof/actions/workflows/ci.yml/badge.svg)](https://github.com/SarimHayat/cherryproof/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/SarimHayat/cherryproof?color=557a2b)](https://github.com/SarimHayat/cherryproof/releases)
[![License: AGPL-3.0](https://img.shields.io/badge/license-AGPL--3.0-557a2b)](LICENSE)
![Python 3.13](https://img.shields.io/badge/Python-3.13-3776ab?logo=python&logoColor=white)
![React 19](https://img.shields.io/badge/React-19-20232a?logo=react)

[Features](#key-features) · [How matching works](#how-matching-works) · [Results](#evaluation-results) · [Installation](#installation) · [Limitations](#limitations)

Made by [Sarim Hayat](https://github.com/SarimHayat)

</div>

An explainable recruitment intelligence platform. Cherryproof turns resumes and job descriptions into structured data, then shows how relevant each candidate is to a job, and why.

![The dashboard: interviews this week, people to follow up with, totals and how well everyone fits one job](docs/images/dashboard.png)

![Candidates ranked for a job, with the chosen person's resume lines and the buttons Shortlist, Maybe and No](docs/images/ranking.png)

*All people and companies in the pictures are invented.*

> **Status:** every feature below works. The ranking was measured against 200 pairs of a job and a resume, judged by hand. See [Evaluation results](#evaluation-results).

## The problem

Recruiters read many resumes for each job. Keyword filters miss people who describe the same skill in other words, and many ranking tools give a number without a reason.

Cherryproof keeps the recruiter in charge. Every score is split into parts, and every part points to the line in the resume behind it. Scores describe relevance to a job description. They are not hiring recommendations, and the system never rejects a candidate.

## Key features

- **Reads resumes:** PDF, Word and scanned files become contact details, jobs, education and skills. A small model trained for this project marks job titles, employers, degrees and schools. The source line and a confidence level are kept, and everything can be corrected.
- **Reads job descriptions:** required and preferred skills, experience and education. Lines about personal characteristics are left out.
- **Explains its scores:** four parts with adjustable weights. Names, contact details, location, employers and schools are not used.
- **Shortlist:** sort people into Shortlist, Maybe or No for each job. Previous and Next take you from person to person, and the Jobs page shows how far each review is. Only you decide, and a decision never changes a score.
- **Hiring board:** everyone on a shortlist moves from Contacted to Interview, Offer and Hired. Drag a card or press a button, set the interview date, and keep notes. People who have waited more than five days stand out.
- **Your day on one page:** the dashboard lists the interviews of the next seven days and the people to follow up with, from all jobs together. One click opens the person on their board.
- **Ready-made messages:** a first contact, interview invitation, offer or rejection with the name, job and interview time filled in. It opens in your own email or WhatsApp, and you press send. Each text can be changed in Settings.
- **Share a shortlist:** one button makes a PDF to read or an Excel file to sort and comment on, for a hiring manager who does not use Cherryproof. Contact details and notes stay out unless you tick them.
- **Search and comparison:** filters, two to four candidates side by side, and a record of who applied.
- **Analytics:** skills, experience, applications and scores, counted from your own data.
- **Assistant:** answers questions such as "Who knows Python and SQL?" from your records, with links. No language model writes the answers.
- **Light and dark:** choose one, or let it follow your device.
- **Privacy:** everything runs on your own computer or server. Each recruiter sees only their own data, and can delete all of it.

![The hiring board of a job: five stages, with notes and interview dates](docs/images/hiring.png)

| One score in full | Analytics |
|---|---|
| ![A candidate's score for a job, with the resume lines behind it](docs/images/score.png) | ![Charts about candidates and jobs](docs/images/analytics.png) |

![The assistant answering a question with links and resume lines](docs/images/assistant.png)

![The same list of candidates in dark mode](docs/images/dark.png)

## Architecture

```mermaid
flowchart LR
    Browser[React app in the browser] -->|HTTPS| Web[Caddy web server]
    Web -->|/api| API[FastAPI backend]
    API --> DB[(PostgreSQL)]
    API --> Files[Private file storage]
    API --> Worker[Background worker]
    API --> NLP[cherryproof_nlp<br/>pure Python engine]
    Worker --> NLP
    Worker --> DB
    API -.->|question only, optional| Ollama[Ollama]
    Bench[Evaluation] --> NLP
```

The engine knows nothing about the web app, so the app and the evaluation run exactly the same code. During development, Vite takes the place of Caddy.

| Folder | Purpose |
|---|---|
| `backend/` | REST API, database models and migrations |
| `nlp/` | Parsing, extraction, matching and evaluation engine |
| `frontend/` | React user interface |
| `evaluation/` | Benchmark, labelling page, results |
| `deploy/` | Web server configuration |
| `scripts/` | Development helpers |
| `docs/` | Guides, security review and design |

## Technology

| Part | Used |
|---|---|
| Frontend | React 19, TypeScript, Vite, Tailwind CSS, TanStack Query, Recharts |
| Backend | Python 3.13, FastAPI, SQLAlchemy, Alembic, PostgreSQL 18 |
| Documents | PyMuPDF with Tesseract OCR, python-docx, XlsxWriter |
| Reading | Own rules, and a small language model trained for this project (PyTorch, Transformers) |
| Matching | Sentence Transformers (all-MiniLM-L6-v2), scikit-learn, own rules |
| Quality | pytest, Vitest, Ruff, ESLint, GitHub Actions |
| Deployment | Docker Compose, Caddy |

## Installation

### With Docker

This works on Windows, macOS and Linux:

1. Copy `.env.example` to `.env`, and set `CHERRYPROOF_JWT_SECRET` and `CHERRYPROOF_DB_PASSWORD`. The [deployment guide](docs/deployment.md) shows how to make good values.
2. Run `docker compose up --build --wait`, then open <http://localhost:8080>.

The same guide covers public servers, updates and backups.

### Without Docker, on Windows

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

   Paste the printed value after `CHERRYPROOF_JWT_SECRET=` in `.env`.

3. Download the PostgreSQL 18 Windows x64 **zip archive** from [EDB](https://www.enterprisedb.com/download-postgresql-binaries), and extract its `pgsql` folder to `.local\pgsql`.

4. Download the English language file for OCR (4 MB). It lets Cherryproof read scanned resumes. The Tesseract OCR engine itself is already inside PyMuPDF, so there is no separate installer:

   ```powershell
   New-Item -ItemType Directory -Force .local\tessdata | Out-Null
   curl.exe -L -o .local\tessdata\eng.traineddata https://github.com/tesseract-ocr/tessdata_fast/raw/4.1.0/eng.traineddata
   ```

   Without this file everything else works, and scanned resumes are reported as needing OCR.

5. Download the language model that compares meanings (90 MB). It runs on your own computer:

   ```powershell
   uv run python scripts/download_model.py
   ```

The trained model for reading resumes is not part of the download, because it learned from [public resumes that are not published here](evaluation/README.md#a-model-trained-for-this-project). Without it, the app reads resumes with its rules. The Docker setup does the same.

The installation is now complete. Double-click **`Start Cherryproof.bat`** in the project folder. It starts the database, updates the tables, starts the API and the user interface, and opens <http://localhost:5173> in your browser. Keep its window open while you use the app, and press Q in it to stop everything. If you close the window with the X instead, the database keeps running, which does no harm. If something fails, the window says why, and the details are in `.local\logs`.

#### Starting the parts by hand

This is useful while changing the code, because each part shows its messages in its own terminal. Load the environment as in step 1 first.

1. Start the database and create the tables. Run the second command again after every update:

   ```powershell
   .\scripts\db.ps1 start
   uv run alembic -c backend/alembic.ini upgrade head
   ```

2. Start the API:

   ```powershell
   uv run uvicorn app.main:app
   ```

   Press Ctrl+C to stop it. While changing backend code you can add `--reload`, but on Windows uvicorn sometimes stops at "Reloading...". If it does, press Ctrl+C and start it again.

3. In a second terminal, start the user interface, then open <http://localhost:5173>:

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
| `CHERRYPROOF_ENVIRONMENT` | `development`, `test` or `production` |
| `CHERRYPROOF_DATABASE_URL` | Database used by the app |
| `CHERRYPROOF_TEST_DATABASE_URL` | Database the tests erase. Its name must end in `_test` |
| `CHERRYPROOF_JWT_SECRET` | Signs access tokens. Required, at least 32 characters |
| `CHERRYPROOF_ACCESS_TOKEN_MINUTES` | Access token lifetime. Default 15 |
| `CHERRYPROOF_SESSION_DAYS` | Days until a user must sign in again. Default 7 |
| `CHERRYPROOF_ALLOW_REGISTRATION` | Set to `false` to stop new accounts. Default `true` |
| `CHERRYPROOF_STORAGE_DIR` | Where uploaded files are kept. Default `storage`, which Git ignores |
| `CHERRYPROOF_TESSDATA_DIR` | Folder with the OCR language file. Default `.local/tessdata` |
| `CHERRYPROOF_MODEL_DIR` | Folder with the language model. Default `.local/models/all-MiniLM-L6-v2` |
| `CHERRYPROOF_READER_MODEL_DIR` | Folder with the trained model for reading resumes. Default `.local/models/resume-reader`. Without it, only the rules are used |
| `CHERRYPROOF_OLLAMA_MODEL` | Optional. A model in Ollama that helps the assistant to understand questions. Off by default |
| `CHERRYPROOF_OLLAMA_URL` | Address of Ollama. Default `http://127.0.0.1:11434` |
| `CHERRYPROOF_MAX_UPLOAD_MB` | Largest accepted resume. Default 10 |
| `CHERRYPROOF_MAX_FILES_PER_UPLOAD` | Most resumes in one upload. Default 20 |
| `CHERRYPROOF_MAX_STORAGE_MB_PER_ACCOUNT` | Room for one account's resumes. Default 2000 |
| `CHERRYPROOF_PARSE_TIMEOUT_SECONDS` | Time allowed to read one resume. Default 120 |
| `CHERRYPROOF_DB_PASSWORD` | Docker only. Password of the database |
| `CHERRYPROOF_PORT` | Docker only. Port on your computer. Default 8080 |
| `CHERRYPROOF_DOMAIN` | Docker only. Your domain name, on a public server |

## API

All addresses start with `/api/v1`. Everything except `/health` and signing in needs an access token. The full documentation is at <http://127.0.0.1:8000/docs> while the API runs in development.

| Address | What it does |
|---|---|
| `/health` | Says whether the API and database work |
| `/auth/...` | Register, sign in and out, change name and password, delete the account |
| `/resumes` | Upload, list, download, read again and delete resumes |
| `/candidates` | Search, correct and delete candidates, and see their scores |
| `/jobs` | Add, change and delete jobs, and read their requirements |
| `/jobs/{id}/matches` | Score and rank candidates |
| `/jobs/{id}/decisions/{candidate_id}` | Put a candidate on Shortlist, Maybe or No, or take it back |
| `/jobs/{id}/decisions` | The same decision for several candidates at once |
| `/jobs/{id}/hiring` | Everyone on the shortlist, and the stage they are at |
| `/jobs/{id}/hiring/{candidate_id}` | One person's contact details, stage, interview date and notes |
| `/jobs/{id}/hiring/file` | The shortlist as a PDF or Excel file, with or without contact details and notes |
| `/agenda` | From all jobs: interviews that are near or over, and people who have waited for days |
| `/jobs/{id}/comparison` | Compare two to four candidates |
| `/jobs/{id}/applicants` | Record who applied |
| `/matches/{id}` | One score with all its evidence |
| `/settings/scoring` | The weights |
| `/settings/messages` | The texts for messages to candidates |
| `/analytics` | Numbers for the charts |
| `/assistant/query` | Ask the assistant |

## How matching works

Open a job, choose **Open the ranking**, then **Match candidates**. Each score is made up of four parts, and every part is shown with its evidence:

| Part | Default weight | How it is calculated |
|---|---|---|
| Skills | 40% | The share of requested skills the resume shows. When a job has both kinds, required skills decide 75% and preferred skills 25% |
| Meaning | 35% | A small language model (all-MiniLM-L6-v2) finds the closest resume text for the job title and each requirement. The similarities are averaged |
| Relevant experience | 25% | Years in relevant jobs, divided by the years asked for. A job counts in full, for half, or not at all, with the reason shown. Months in two jobs at once count once. The result counts only as far as the skills match, so a long career cannot make up for missing skills |
| Shared words | 0% | TF-IDF, a classic method, shown for comparison |

- **The weights are a starting point, not validated hiring criteria.** Each recruiter can change them under Settings.
- When a job gives a part nothing to measure, its weight is shared among the others. It is never shown as zero.
- Names, contact details, location, employers, schools and education dates are not used. A test changes all of them and checks that the score stays exactly the same.
- A change to a job, candidate or weight marks the affected scores as out of date. Only those are calculated again, and earlier results are kept in the database.
- The language model runs locally. No resume text leaves your computer.

[How the rest works](docs/how-it-works.md): signing in, reading documents, comparing, analytics and the assistant.

## Data science methodology

1. **Structure before scoring.** Rules, a skill dictionary and a trained model turn documents into fields. Each result can be traced to a line of text.
2. **Two views of similarity.** Exact skills are precise but miss other wordings. Sentence embeddings catch those, but are vague. The score combines both and shows them separately.
3. **A simple baseline.** TF-IDF is calculated too, so it is visible whether the language model adds anything.
4. **Measuring fairly.** The benchmark, the answer key and the measuring rules were committed before the software was run on them. The first result is kept, also after improvements.
5. **A trained model, compared fairly.** A small language model was trained on 1,382 public resumes to mark job titles, employers, degrees and schools. It was compared with the rules and with a classic model (logistic regression) on 300 resumes that none of them had seen. It is used because it won there.
6. **Uncertainty.** Ranking results come with 95% intervals. The method was checked with random labels: with only 10 jobs, the intervals are somewhat too narrow, and the report says so.

## Evaluation results

The benchmark has 20 invented resumes and 10 invented jobs.

**Reading documents.** The first run is the fair estimate for new documents of this kind. The rules were then improved using its mistakes, so "Now" is too optimistic. Two job titles are now wrong because the rules keep the whole title, such as "Staff Nurse, Surgical Ward". Real resumes need that.

| Correct | First run | Now |
|---|---|---|
| Words of the text | 100% | 100% |
| Job titles | 79% | 95% |
| Employers | 58% | 100% |
| Job dates | 84% | 100% |
| Degrees | 73% | 91% |
| Resume skills found | 76% | 95% |
| Skills correctly marked required or preferred | 77% | 98% |

**The trained model on real resumes.** 300 public resumes that were kept apart until the end, measured once.

| Correct | Rules | Classic model | Trained small model |
|---|---|---|---|
| Job titles | 91% | 85% | 93% |
| Employers (names filled in, see below) | 92% | 88% | 95% |
| Degrees | 78% | 80% | 87% |
| Schools | 82% | 79% | 93% |

It also did better than the rules when the same details were written in layouts it had not been trained on. [How it was trained, and where it is not better](evaluation/README.md#a-model-trained-for-this-project)

**The rules on real resumes, earlier.** 300 public resumes, whose mistakes were never looked at, were read before and after the rules were improved. Another 300 were used for finding the mistakes.

| Correct in the final group | Before | After |
|---|---|---|
| Job titles | 75% | 90% |
| Employers (names filled in, see below) | 33% | 90% |
| Start and end dates | 95%, 96% | 96%, 96% |
| Degrees | 68% | 76% |
| Schools | 64% | 83% |

The words, the dates and the order of the details are real. The page layouts are not: the documents were rebuilt from web pages of one website. The website had removed names and employers, so names, emails and phone numbers are not measured, and employers were filled in with invented names. [How this was done](evaluation/README.md#measuring-with-public-resumes)

**Ranking candidates.** Sarim Hayat judged all 200 pairs of 10 invented jobs and 20 invented resumes by hand, before seeing any result. Five ways of ranking were then compared with a random order. NDCG@5 says how close an order is to the best possible one, which is 1.

| Way of ranking | NDCG@5 | 95% interval |
|---|---|---|
| Shared words (TF-IDF) | 0.96 | 0.93 to 0.98 |
| Meaning | 0.96 | 0.93 to 0.98 |
| **Combined score, now** | **0.96** | 0.93 to 0.98 |
| Skills | 0.94 | 0.92 to 0.97 |
| **Combined score, first run** | **0.91** | 0.84 to 0.98 |
| Experience, years alone | 0.56 | 0.41 to 0.69 |
| Random order | 0.19 | 0.17 to 0.22 |

- **The first run lost to simple word matching.** The test showed why: someone with enough years could pass a better match who had fewer. In version 1.1 the years count only as far as the skills match.
- **Now the two are level.** A suitable person comes first for all 10 jobs, where it was 9. For 9 of the 10 jobs, every suitable person is in the top five, where it was all 10: a business intelligence developer whose resume shows one of the three required skills went down to seventh place. It lists SQL Server, which the app does not yet count as knowing SQL.
- **The first run is the fair result.** The cause was found with these same 200 pairs, so "now" is too optimistic. New jobs and resumes are needed to know how much of the improvement is real.
- The value of the combined score is that it shows a reason for every number. It has not been shown to order people better than word matching.
- 20 pairs were judged twice, and 19 got the same label.

[Full report](evaluation/report.md) · [Method and limits](evaluation/README.md)

## Limitations

- The ranking was only tested with 10 invented jobs, 20 invented resumes and the judgement of one person who is not a recruiter. The rules for reading had already been improved on these documents. Real resumes will probably give worse results.
- The default weights are a starting point, not validated hiring criteria. On this test, the combined score did not rank better than simple word matching: first slightly worse, and level after a fix that was found with the same test.
- With the trained model, about one in fifteen job titles and one in eight degrees in the public resumes is misread or missed. With only the rules it is about one in ten and one in five. Checking the extracted details is a necessary step.
- The trained model is not included in the repository or the Docker setup. The rules are used there.
- Real page layouts, such as columns and tables, have only been tested with invented resumes.
- English only. Skills outside the built-in dictionary must be added by hand.
- Names and similar details are not used in scoring, but free text can still contain hints about them. This has not been tested for fairness.
- There is no password reset, because there is no email service.
- One API process only. The app was built for a small team, not for thousands of users.
- The Docker setup is tested in GitHub Actions, not on a real public server.

The [status page](DEVELOPMENT_STATUS.md) has the complete list.

## Possible improvements

- Count a database such as SQL Server or PostgreSQL as knowing SQL.
- Test the ranking again on about 30 new jobs, ideally judged by several people. The present 10 are too few to see small differences, and they were used to improve the score.
- Measure original PDF and Word files from people who agreed, to test real layouts. The [form and the measuring script](evaluation/README.md#testing-with-real-resumes) are ready.
- Train the reading model on resumes from more than one source.
- Test for indirect bias.
- Password reset and email verification.
- Shared jobs for teams.
- Job descriptions as files, and more languages.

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

## More documentation

- [Running it with Docker](docs/deployment.md)
- [How it works](docs/how-it-works.md)
- [Security review](docs/security.md), and [how to report a problem](SECURITY.md)
- [Design](docs/design/design.md)
- [Development status](DEVELOPMENT_STATUS.md)
- [Contributing](CONTRIBUTING.md)

## License

Copyright © 2026 Sarim Hayat. [AGPL-3.0](LICENSE), chosen because the PDF library PyMuPDF uses the same license.

The PDF files use the font Plus Jakarta Sans (SIL Open Font License 1.1). See its [license](backend/app/assets/fonts/OFL.txt).

The TF-IDF word list is based on the O*NET 31.1 Database (CC BY 4.0). See the [attribution](nlp/cherryproof_nlp/data/README.md).
