FROM python:3.14.10-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app/backend

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        ca-certificates \
        libgomp1 \
    && rm -rf /var/lib/apt/lists/*

RUN groupadd --gid 10001 ragcite \
    && useradd \
        --uid 10001 \
        --gid 10001 \
        --create-home \
        --shell /usr/sbin/nologin \
        ragcite

COPY requirements.txt ./

RUN python -m pip install \
        --only-binary=:all: \
        -r requirements.txt \
    && python -m pip check

COPY --chown=ragcite:ragcite app ./app
COPY --chown=ragcite:ragcite migrations ./migrations
COPY --chown=ragcite:ragcite alembic.ini ./

RUN mkdir -p /app/backend/.model_cache \
    && chown -R ragcite:ragcite /app/backend

USER ragcite

EXPOSE 8000

CMD ["python", "-m", "uvicorn", "app.main:app", \
     "--host", "0.0.0.0", "--port", "8000", \
     "--workers", "1"]
