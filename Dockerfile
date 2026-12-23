# syntax=docker/dockerfile:1

# Two images: "api" (Python) and "web" (the pages, and the only part visitors can reach).

FROM python:3.13.18-slim-trixie AS api-build
COPY --from=ghcr.io/astral-sh/uv:0.14.0 /uv /bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
WORKDIR /app
# Libraries first: they rarely change, so later builds reuse this step.
COPY pyproject.toml uv.lock ./
COPY backend/pyproject.toml backend/
COPY nlp/pyproject.toml nlp/
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev --no-install-workspace
COPY backend/ backend/
COPY nlp/ nlp/
COPY scripts/download_model.py scripts/
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-dev
# The language model becomes part of the image, so the running app needs no internet. The script
# reads the app's settings, which refuse to load without these two values. Neither is kept.
RUN TALENTMATCH_DATABASE_URL=unused TALENTMATCH_JWT_SECRET=only-to-load-settings-while-building \
    TALENTMATCH_MODEL_DIR=/opt/talentmatch/model \
    .venv/bin/python scripts/download_model.py \
    && chmod -R a+rX /opt/talentmatch/model

FROM python:3.13.18-slim-trixie AS api
RUN useradd --system --uid 10001 --home-dir /nonexistent talentmatch \
    && install -d -o talentmatch -m 700 /data/resumes \
    && install -d /opt/talentmatch/tessdata
ADD --checksum=sha256:7d4322bd2a7749724879683fc3912cb542f19906c83bcc1a52132556427170b2 --chmod=644 \
    https://github.com/tesseract-ocr/tessdata_fast/raw/4.1.0/eng.traineddata \
    /opt/talentmatch/tessdata/eng.traineddata
COPY --from=api-build /opt/talentmatch/model /opt/talentmatch/model
COPY --from=api-build /app /app
# FORWARDED_ALLOW_IPS: the visitor's address comes from the web server. Nothing else can reach the API.
ENV PATH=/app/.venv/bin:$PATH \
    PYTHONUNBUFFERED=1 \
    FORWARDED_ALLOW_IPS="*" \
    HF_HUB_OFFLINE=1 \
    TALENTMATCH_ENVIRONMENT=production \
    TALENTMATCH_STORAGE_DIR=/data/resumes \
    TALENTMATCH_TESSDATA_DIR=/opt/talentmatch/tessdata \
    TALENTMATCH_MODEL_DIR=/opt/talentmatch/model
WORKDIR /app/backend
USER talentmatch
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=5s --start-period=90s --retries=5 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/v1/health', timeout=4)"]
# One process: sign-in limits and the resume worker live in its memory.
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers"]

FROM node:26-alpine AS web-build
WORKDIR /app
COPY frontend/package.json frontend/package-lock.json ./
RUN --mount=type=cache,target=/root/.npm npm ci
COPY frontend/ ./
RUN npm run build

FROM caddy:2.11.9-alpine AS web
COPY deploy/Caddyfile /etc/caddy/Caddyfile
COPY --from=web-build /app/dist /srv
