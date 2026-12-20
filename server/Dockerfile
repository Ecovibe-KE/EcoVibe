# Repo path: server/Dockerfile   (build context: ./server)

# ---------- build stage: resolve deps from the Pipfile ----------
FROM python:3.12-slim AS builder

RUN apt-get update \
    && apt-get install -y --no-install-recommends build-essential libpq-dev \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir pipenv

WORKDIR /build
# Pipfile.lock is gitignored in this repo, so it is generated here from the Pipfile
# (runtime packages only; dev packages like pytest/black are left out).
COPY Pipfile ./
RUN pipenv lock \
    && pipenv requirements > requirements.txt \
    && python -m venv /opt/venv \
    && /opt/venv/bin/pip install --no-cache-dir -r requirements.txt

# ---------- runtime stage ----------
FROM python:3.12-slim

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

# wsgi.py does `app = create_app()`
ENV GUNICORN_APP="wsgi:app" \
    PORT=5000 \
    WEB_CONCURRENCY=3

EXPOSE 5000

CMD ["sh", "-c", "exec gunicorn --bind 0.0.0.0:${PORT} --workers ${WEB_CONCURRENCY} --timeout 60 --access-logfile - ${GUNICORN_APP}"]
