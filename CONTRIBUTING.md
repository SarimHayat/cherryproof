# Contributing

1. Follow the installation steps in [README.md](README.md).
2. Create a branch for your change.
3. Write a failing test first, then the code that makes it pass.
4. Before committing, run `uv run ruff check .`, `uv run ruff format .`, `uv run pytest`, `npm --prefix frontend run lint` and `npm --prefix frontend test`.
5. Open a pull request that explains what changed and why.

## Rules

- Never commit real resumes, personal data, passwords or API keys. Use synthetic data. Real resumes for testing belong in `private/`, which Git ignores.
- `nlp/` must not import FastAPI, SQLAlchemy or `app`. A test enforces this.
- Every schema change needs an Alembic migration. A test fails if one is missing.
- Every new endpoint must require sign-in. A test fails if one does not.
- The page is a tinted ground with white sheets on it (`sheet` in `frontend/src/styles/index.css`). Put content on a sheet, not straight on the ground.
- Green marks what can be pressed, what is chosen, how full a bar is and what was found in the resume. Marigold means Maybe. Colour is never the only sign: there is always a word or a shape as well.
- Every page works in light and dark. Use the named colours from `frontend/src/styles/index.css`, never a colour code in a component. A new colour gets its light and dark value there: `light-dark(#ffffff, #17211c)`. A test fails when a component has a fixed colour.
- Never use names, photos, age, gender, nationality or other protected characteristics in matching.
- Do not report a metric that was not measured, and never change `evaluation/first_run.json`. After changing how documents are read or scored, run `uv run --group evaluation python evaluation/run.py`.
- GitHub Actions also builds the Docker images and uses the running app. After changing the `Dockerfile`, a `compose` file or `deploy/`, wait for that check.

By contributing, you agree that your work is licensed under AGPL-3.0.
