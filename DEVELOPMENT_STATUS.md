# Development status

Last updated: 2026-12-23

| Phase | Status |
|---|---|
| 1. Setup and database schema | Built; CI has not run yet |
| 2. Backend foundation and authentication | Built; CI has not run yet |
| 3. Resume upload and extraction | Next |
| 4. Job description processing | Not started |
| 5. Matching engine | Not started |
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
- 93 automated tests in the project: 71 backend, 16 frontend and 6 NLP.
- Checked in a real browser on desktop and phone sizes. Lighthouse accessibility score: 100 on the sign-in page and dashboard.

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
- Embeddings are cached by text, not linked to a candidate, so the service layer must remove them when a candidate is deleted.
- NLP tests are slow the first time after installation because large libraries load from disk.

## Known bugs

None known.
