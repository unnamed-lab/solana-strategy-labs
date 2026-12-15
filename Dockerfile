# The API and the paper worker, in one image.
#
# Two processes ship from here and neither one can place an order: the API serves
# stored rows and runs the engine, and the worker ticks paper sessions. Both open
# the same SQLite database on a mounted volume, which is why this image is built
# for one replica rather than a fleet.
FROM python:3.12-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    DB_PATH=/data/strategy-lab.sqlite

WORKDIR /app

# Install the package first, so a code change does not reinstall the dependencies.
COPY backend/pyproject.toml backend/README.md /app/backend/
COPY backend/src /app/backend/src
RUN python -m pip install --no-cache-dir /app/backend

# The rest of the repository: the fixtures a demo run needs, and the scripts the
# check task uses. No .env, no data directory, no cache.
COPY fixtures /app/fixtures
COPY scripts /app/scripts
COPY package.json /app/package.json
# Supabase root CA (public certificate, fingerprint in DECISIONS). Hosted
# DATABASE_URL values select it with sslrootcert=/app/certs/prod-ca-2021.crt;
# verify-full has no usable default root file inside this image.
COPY certs/prod-ca-2021.crt /app/certs/prod-ca-2021.crt

RUN useradd --create-home --uid 10001 lab \
    && mkdir -p /data \
    && chown -R lab:lab /data /app
USER lab

EXPOSE 8000
VOLUME ["/data"]

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import os,urllib.request,sys; port=os.environ.get('PORT','8000'); sys.exit(0 if urllib.request.urlopen(f'http://127.0.0.1:{port}/api/health', timeout=4).status == 200 else 1)"

# One worker process on purpose: the rate limiter is per process and SQLite has a
# single writer, so a second uvicorn worker would double every limit.
# Shell form so hosts that inject $PORT (Render) are honoured; local Docker
# and Compose set no PORT and keep the historical 8000.
CMD python -m uvicorn strategy_lab.api.app:app --host 0.0.0.0 --port ${PORT:-8000} --workers 1 --no-proxy-headers --limit-concurrency 24
