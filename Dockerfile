# syntax=docker/dockerfile:1.7
# =============================================================================
# Outerwear Shop — багатоетапна збірка Flask-застосунку (Лабораторна робота №8)
#
# Stage 1 (builder) — збирає віртуальне середовище з залежностями.
# Stage 2 (runtime) — полегшений образ лише з venv та кодом застосунку.
#
# Збірка:  docker build -t outerwear-shop:latest .
# Запуск:  docker run -p 5000:5000 -v shop-data:/app/data outerwear-shop:latest
# =============================================================================

ARG PYTHON_VERSION=3.12

# --------------------------- Stage 1: builder --------------------------------
FROM python:${PYTHON_VERSION}-slim AS builder

ENV PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /build

# Окремий шар лише з requirements.txt — кеш pip не інвалідується змінами коду
COPY requirements.txt ./
RUN python -m venv /opt/venv \
    && /opt/venv/bin/pip install --no-cache-dir --upgrade pip \
    && /opt/venv/bin/pip install --no-cache-dir -r requirements.txt

# --------------------------- Stage 2: runtime --------------------------------
FROM python:${PYTHON_VERSION}-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH" \
    FLASK_ENV=production \
    DATABASE_PATH=/app/data/db.sqlite \
    WEB_CONCURRENCY=2 \
    GUNICORN_THREADS=4 \
    GUNICORN_TIMEOUT=60

# Непривілейований користувач + каталог для SQLite (тут буде volume)
RUN groupadd --system --gid 1001 app \
    && useradd --system --uid 1001 --gid app --home-dir /app --shell /usr/sbin/nologin app \
    && mkdir -p /app/data \
    && chown -R app:app /app

# Копіюємо готове віртуальне середовище з builder-стадії
COPY --from=builder /opt/venv /opt/venv

WORKDIR /app
COPY --chown=app:app . .
RUN chown -R app:app /app/data

USER app

EXPOSE 5000

# Health check без curl/wget — тільки стандартна бібліотека Python
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import sys, urllib.request; \
r = urllib.request.urlopen('http://127.0.0.1:5000/health', timeout=3); \
sys.exit(0 if r.status == 200 else 1)"

# --preload: init_db() виконується один раз у master-процесі до fork воркерів
CMD exec gunicorn \
    --bind 0.0.0.0:5000 \
    --workers ${WEB_CONCURRENCY:-2} \
    --threads ${GUNICORN_THREADS:-4} \
    --timeout ${GUNICORN_TIMEOUT:-60} \
    --preload \
    --access-logfile - \
    --error-logfile - \
    app:app
