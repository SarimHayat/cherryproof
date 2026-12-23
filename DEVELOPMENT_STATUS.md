# Development status

Last updated: 2026-12-23

| Phase | Status |
|---|---|
| 1. Setup and database schema | Built; CI has not run yet |
| 2. Backend foundation and authentication | Next |
| 3. Resume upload and extraction | Not started |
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
- 38 automated tests: 32 backend, 6 NLP.
- CI workflow for lint and tests.

## Outstanding

- **CI has never run.** It needs the repository to be pushed to GitHub.
- The recruiter's scoring weights need a place in the schema. This will be a small migration in Phase 5.
- The benchmark needs about 200 resume-job pairs labelled by the project owner before Phase 9, without looking at any scores.
- Docker cannot be tested on the development machine. It will be built and tested in CI in Phase 10.

## Known limitations

- The database does not check that a job and candidate in one match belong to the same recruiter. The service layer must check this, with tests, from Phase 3 onwards.
- Embeddings are cached by text, not linked to a candidate, so the service layer must remove them when a candidate is deleted.
- NLP tests are slow the first time after installation because large libraries load from disk.

## Known bugs

None known.
