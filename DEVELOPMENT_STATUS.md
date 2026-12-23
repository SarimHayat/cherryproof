# Development status

Last updated: 2026-12-23

| Phase | Status |
|---|---|
| 1. Setup and database schema | Built; CI has not run yet |
| 2. Backend foundation and authentication | Built; CI has not run yet |
| 3. Resume upload and extraction | Built; CI has not run yet |
| 4. Job description processing | Built; CI has not run yet |
| 5. Matching engine | Next |
| 6. Candidate management | Not started |
| 7. Dashboard and analytics | Not started |
| 8. AI assistant | Not started |
| 9. Evaluation and security review | Not started |
| 10. Docker, deployment and documentation | Not started |

## Completed in Phase 1

- Python workspace with separate `backend` and `nlp` packages and one lock file.
- Portable PostgreSQL 18.7 with start, stop and status commands.
- 16-table schema and its first migration, tested forward, back and forward again.
- Health endpoint, checked against a real database being stopped and restarted.
- CI workflow for lint and tests.

## Completed in Phase 2

- Registration, login, session refresh, logout and "who am I" endpoints.
- Argon2id password hashing, 15-minute access tokens and sessions that end immediately on logout.
- Sign-in attempts limited after repeated failures; account events recorded in the audit log.
- A test that fails if any new endpoint is left open to signed-out visitors.
- React app: sign-in, registration, protected dashboard, not-found page, and a retry screen for when the API is down.
- TypeScript types generated from the API, with checks that they stay up to date.
- Checked in a real browser on desktop and phone sizes. Lighthouse accessibility score: 100 on the sign-in page and dashboard.

## Completed in Phase 3

- Upload of PDF and Word resumes, up to 20 at a time, with a separate result for each file. Empty, oversized, unsupported, damaged, password-protected and duplicate files are refused or reported with a reason.
- Private file storage under random names. Only the recruiter who uploaded a file can download it, and deleting a candidate deletes the file.
- Text extraction with column detection, tables and page headers. Scanned PDFs are read with Tesseract OCR.
- A background worker that reads each file in a separate process with a time limit, and picks up interrupted files after a restart.
- Extraction of contact details, jobs, dates, education and skills. Each detail keeps the line it came from and a confidence level. Missing details stay empty.
- Total experience that counts overlapping jobs once and is marked "About" when dates give only a year.
- Screens for uploading, the candidate list, the profile, editing and deleting.
- 265 automated tests in the project: 125 backend, 30 frontend and 110 NLP.
- Checked in a real browser on desktop and phone sizes with the four sample resumes, including the scan. Lighthouse accessibility score: 100 on the candidate list and profile.

## Completed in Phase 4

- Extraction of the job title, required and preferred skills, experience, education, responsibilities and other requirements from pasted job descriptions. Each one keeps the sentence it came from and a confidence level.
- Alternatives such as "React or Angular" are one requirement that either skill meets. Migration 0003 adds this and carries existing data over in both directions.
- Lines about personal characteristics are left out and shown to the recruiter. The API also refuses them when typed in by hand.
- Requirements the rules do not understand are kept under "Technical and other requirements" instead of being dropped.
- Screens for the job list, adding a job, checking and editing requirements, editing the description, opening, closing and deleting. The dashboard shows recent jobs and candidates.
- Changing a description marks the requirements as possibly out of date. They are replaced only when the recruiter confirms it.
- 452 automated tests in the project: 155 backend, 46 frontend and 251 NLP.
- Checked in a real browser on desktop and phone sizes. Lighthouse accessibility score: 100 on the job page and the requirements editor.

## Outstanding

- **CI has never run.** It needs the repository to be pushed to GitHub.
- The recruiter's scoring weights need a place in the schema. This will be a small migration in Phase 5.
- The benchmark needs about 200 resume-job pairs labelled by the project owner before Phase 9, without looking at any scores.
- Docker cannot be tested on the development machine. It will be built and tested in CI in Phase 10.

- There is no password reset, email verification or change-password screen. Reset and verification need an email service.

## Known limitations

- Failed sign-in counts are kept in memory: they reset when the API restarts and are not shared between several API processes.
- Registration reveals whether an email already has an account, and is not rate limited. Fixing the first needs email verification.
- Behind a proxy (Phase 10), the API must be told to trust it, or all visitors will share one address for sign-in limits.

- The database does not check that a job and candidate in one match belong to the same recruiter. The service layer must check this, with tests, from Phase 3 onwards.
- **Extraction accuracy has not been measured.** The sample resumes and the rules have the same author, so good results on the samples say little about real resumes. Measuring it is part of Phase 9.
- The same is true of job descriptions: the rules were tested on postings written for this project, so their accuracy on real ones is unknown. The recruiter's review is a necessary step, not a formality.
- Job descriptions are English only and must be pasted as text. Files cannot be uploaded.
- Descriptions written as paragraphs without headings give less certain results than ones with a requirements section.
- The rules for personal characteristics cannot catch every wording, so the recruiter should still read the requirements.
- Editing the wording of a responsibility removes the quoted sentence it came from.
- Only skills in the built-in dictionary (`nlp/talentmatch_nlp/data/skills.json`) are found automatically. Others can be added by hand.
- "R", "C" and "Go" are only recognised inside a skills list, because they are also ordinary letters and words.
- Dates such as "Summer 2023" are not recognised.
- OCR is English only, and can misread letters. In the sample scan it reads `daniel.osei` as `daniel.ocsei`, so contact details from scans are always marked "Check this".
- Word files that contain only pictures are not read with OCR.
- A "Check this" mark stays until the value is changed. There is no way to confirm that a value is already right.
- The background worker assumes one API process. Running several needs a different way to recover interrupted files.
- Download managers such as Internet Download Manager take over PDF downloads in the browser. The app detects this and says so.
- `uvicorn --reload` can stop at "Reloading..." on Windows. This also happens with an empty app, so it is not caused by TalentMatch.
- Embeddings are cached by text, not linked to a candidate, so the service layer must remove them when a candidate is deleted.
- NLP tests are slow the first time after installation because large libraries load from disk.

## Known bugs

None known.
