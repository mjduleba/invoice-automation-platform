# syntax=docker/dockerfile:1

# Stages: base -> builder (prod deps) -> runtime (Cloud Run image)
#                 base -> dev (all deps, hot reload for docker compose)
# A Node stage building the React app gets added with the frontend.

ARG PYTHON_VERSION=3.15

# uv binary, pinned to the version that wrote uv.lock
FROM ghcr.io/astral-sh/uv:0.13.15 AS uv

FROM python:${PYTHON_VERSION}-slim AS base
# Bytecode compiled at install; venv outside /app so bind mounts don't hide it
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    PATH="/opt/venv/bin:$PATH"
COPY --from=uv /uv /usr/local/bin/uv
WORKDIR /app

# Production dependencies only, from the lock file
FROM base AS builder
COPY backend/pyproject.toml backend/uv.lock backend/.python-version ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev

# Local development: dev tools included, code bind-mounted by compose
FROM base AS dev
COPY backend/pyproject.toml backend/uv.lock backend/.python-version ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen
COPY backend/ ./
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]

# Production image: no uv, no dev tools, non-root
FROM python:${PYTHON_VERSION}-slim AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH" \
    # Fail safe: docs stay hidden unless an environment says otherwise
    ENVIRONMENT=production \
    # Cloud Run's front end is the only caller, so trust its X-Forwarded-* headers
    FORWARDED_ALLOW_IPS="*"
RUN groupadd --system app && useradd --system --gid app --no-create-home app
WORKDIR /app
COPY --from=builder /opt/venv /opt/venv
COPY backend/app ./app
# Migrations ship in the image for the invoicing-migrate job (alembic upgrade head)
COPY backend/alembic.ini ./
COPY backend/alembic ./alembic
USER app
# Cloud Run sets PORT (8080 by default); exec makes uvicorn PID 1 for clean shutdown
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8080} --proxy-headers"]
