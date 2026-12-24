# Cherryproof design

Status: approved by the project owner on 2026-12-23.

## Intent

Cherryproof helps recruiters turn resumes and job descriptions into structured, reviewable data and compare candidates against a job with explainable scores. It is a portfolio project for a BS Data Science student, so the matching engine must be real, independently testable Python, and its evaluation must be honest.

**Goals:** resume and job parsing with evidence, five matching strategies, candidate comparison, analytics from real data, a measured evaluation, and code its owner can explain.

**Non-goals:** hiring recommendations, automatic rejection, multi-tenant organisations, large-scale deployment.

**This fails if** scores cannot be explained, any statistic or evaluation result is invented, protected characteristics affect a score, or core matching needs an LLM.

## Constraints

- Everything is stored on D:. Caches, tools, models and the database live in the gitignored `.local/` folder.
- Development machine: Windows 11, 4-core CPU, 16 GB RAM, no NVIDIA GPU, no Docker.
- Python 3.13, PostgreSQL 18, Node 26, TypeScript 5.9 (tooling does not support 7 yet).

## Approaches considered

| Choice | Picked | Alternative and why not |
|---|---|---|
| App shape | One FastAPI app plus a separate NLP package | Microservices: more moving parts, no benefit at this size |
| Background work | In-process worker, status in PostgreSQL | Celery and Redis: another service to run |
| Vector storage | Ordinary PostgreSQL columns, compared with NumPy | pgvector: unnecessary for a few thousand vectors |
| Local database | Portable PostgreSQL on D: | Docker Desktop: C: is nearly full. Docker is built and tested in GitHub Actions |
| Screens | Basic screens built within each phase | All in Phase 7: phases 2 to 6 would only be testable through API docs |
| License | AGPL-3.0 | MIT: not compatible with PyMuPDF's AGPL terms |
| Assistant | Built-in query handling, optional Ollama | Cloud LLM: costs money and sends candidate data off the machine |

## Architecture

```
React SPA --REST/JSON--> FastAPI routes --> services --> PostgreSQL
                                              |  +-----> private file storage
                                              v
                             cherryproof_nlp (pure Python)
                             parsing, extraction, matching, evaluation
```

`cherryproof_nlp` never imports FastAPI, SQLAlchemy or `app`. The same code therefore runs in the API, in tests, in notebooks and in the evaluation.

## Matching

| Component | Default weight | Method |
|---|---|---|
| Skills | 40% | 75% required coverage + 25% preferred coverage after alias normalisation |
| Semantic | 35% | Chunk both texts, take the best resume match for the job title and each requirement, average the cosines |
| Experience | 25% | Relevant years / required years, capped at 1. Roles count by relevance; overlapping dates count once |
| TF-IDF | 0% | Cosine against a fixed, versioned vocabulary. Reported as a baseline |

- Weights are editable and are a starting point, not validated hiring criteria.
- A component with no requirement to measure is "not applicable" and the remaining weights are rescaled.
- A role counts in full when it shows the requested skill or its title is close to it, for half when only the job title is related, and otherwise not at all. The similarity limits (0.50 and 0.65) come from looking at examples and are not validated.
- TF-IDF word weights come from the O*NET 31.1 database (CC BY 4.0), not from uploaded resumes, so one resume cannot change another's score.
- Names, contact details, photos, nationality, locations, employers, schools and education dates are left out of scoring. Proxies may remain and are documented as a limitation.
- Confidence is high, medium or low by rule. It is not a probability.
- Embedding model: all-MiniLM-L6-v2, cached by content hash and model name.

## Database

| Table | Key contents |
|---|---|
| users | email (unique, lower case), password hash, name |
| refresh_tokens | user, token hash, expiry, revoked time |
| jobs | owner, title, description, status, whether the requirements are out of date |
| job_requirements | job, position, type, text, importance, minimum years, evidence, confidence |
| job_requirement_skills | requirement, skill; several skills on one requirement are alternatives |
| candidates | owner, name, contact, location, summary |
| resumes | owner, candidate, storage key, SHA-256, type, size, status, error, text |
| skills, skill_aliases | canonical name and category; alias to skill |
| candidate_skills | candidate, skill, evidence, confidence, source |
| education | candidate, degree, field, institution, dates, evidence |
| work_experience | candidate, title, company, dates, description, evidence |
| applications | candidate, job, applied time |
| embeddings | candidate or job, content hash and model (unique per owner), vector |
| match_results | job, candidate, final score, weights, engine version, confidence and reasons, current flag, stale flag |
| match_components | match, component, score (null if not applicable), weight, explanation |
| scoring_settings | user, four weights that add up to 100 |
| message_texts | user, kind of message, subject, text. Only the ones a recruiter changed |
| audit_logs | user, action, entity, time; never resume content |

Every table has a UUID primary key and timestamps. Foreign keys are indexed. A resume hash is unique per owner. Deleting a candidate removes dependent rows in the database, including cached embeddings; the service layer removes files.

## API (under `/api/v1`)

| Area | Endpoints |
|---|---|
| Auth | POST register, login, refresh, logout, password, delete-account; GET and PATCH me |
| Jobs | CRUD; POST analyze; GET and PUT requirements |
| Resumes | POST upload; GET detail, file and page pictures; POST reprocess |
| Candidates | GET list with search and filters; GET skills; GET, PATCH, DELETE one; GET matches (jobs and score history) |
| Applications | POST `/jobs/{id}/applicants`; DELETE `/jobs/{id}/applicants/{candidateId}` |
| Matching | POST and GET `/jobs/{id}/matches`; GET `/jobs/{id}/comparison`; GET `/matches/{id}`; GET and PUT `/settings/scoring` |
| Analytics | GET `/analytics` (totals, skills, experience, applicants per job, trend); GET `/analytics/matching` (score spread and skill coverage, for all jobs or one) |
| Assistant | POST `/assistant/query` (question, and the job and candidates the conversation is about) |

Every query is scoped to the signed-in recruiter. Another user's record returns 404.

## Security

Argon2 password hashing, short-lived JWT access tokens, revocable refresh tokens in an HttpOnly cookie, content-based file type checks, size and page limits, random storage names outside any public folder, secrets only from environment variables, and resume text always treated as data rather than instructions.

## Evaluation

Precision@K, Recall@K, MRR and NDCG@K compare TF-IDF, semantic, skill and combined matching. Skill extraction precision and recall and parsing accuracy are measured separately. The benchmark is about 10 jobs by 20 synthetic resumes. The project owner labels it by hand, before seeing any scores. Synthetic data is likely to flatter results, and the report must say so.

## Phases

1. Setup and schema. 2. Auth. 3. Resumes. 4. Jobs. 5. Matching. 6. Candidates. 7. Dashboard and analytics. 8. Assistant. 9. Evaluation and security review. 10. Docker, deployment and documentation.

Each phase ends with passing tests, an updated DEVELOPMENT_STATUS.md and instructions for checking the work.

## Left to the builder

File-level structure, naming, screen layout within the agreed visual identity, and thresholds that the evaluation will later justify.
