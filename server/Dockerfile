# Goes in the repo at: server/Dockerfile
# Build context is ./server (see the workflow), so paths below are relative to server/.

# ---------- build stage: resolve deps from the Pipfile ----------
FROM python:3.13-slim AS builder

RUN apt-get update \
    && apt-get install -y --no-install-recommends build-essential libpq-dev \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir pipenv

WORKDIR /build
COPY Pipfile Pipfile.lock ./

# Export the locked deps to a plain requirements file and install into a venv
RUN pipenv requirements > requirements.txt \
    && python -m venv /opt/venv \
    && /opt/venv/bin/pip install --no-cache-dir -r requirements.txt

# ---------- runtime stage ----------
FROM python:3.13-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends libpq5 curl \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home --uid 1001 appuser

COPY --from=builder /opt/venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /app
COPY --chown=appuser:appuser . .
USER appuser

# IMPORTANT: set this to whatever your Railway "Start Command" uses,
# e.g. "app:app", "wsgi:app", or "app:create_app()".
ENV GUNICORN_APP="app:app" \
    PORT=5000 \
    WEB_CONCURRENCY=3

EXPOSE 5000

CMD ["sh", "-c", "exec gunicorn --bind 0.0.0.0:${PORT} --workers ${WEB_CONCURRENCY} --timeout 60 --access-logfile - ${GUNICORN_APP}"]
