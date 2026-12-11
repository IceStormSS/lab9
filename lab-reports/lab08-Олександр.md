# Звіт з лабораторної роботи №8
**Тема:** Контейнеризація проєкту  
**Студент:** Биков Олександр  
**Група:** Іпз-22  
**Предметна область:** Інтернет-магазин верхнього одягу «Теплий Сезон»  
**Форма виконання:** Командна (Частина 1 — 50%)  
*(Робилось з Участю ШІ)*

---

## 1. Мета роботи

Набути практичних навичок контейнеризації вебзастосунку Flask із файловою
базою SQLite за допомогою Docker, навчитися писати оптимізований
багатоетапний `Dockerfile`, організовувати збереження даних через volumes,
керувати конфігурацією через змінні середовища та готувати застосунок до
розгортання в production-середовищі.

---

## 2. Особистий внесок у командну роботу (Частина 1 — 50%)

У рамках командного розподілу (50 % / 50 %) мною реалізовано **контейнеризацію
самого застосунку та базову оркестрацію**:

1. **Багатоетапний `Dockerfile`:**
   - Stage `builder` на базі `python:3.12-slim` створює ізольоване
     віртуальне середовище `/opt/venv` та встановлює залежності.
   - Stage `runtime` копіює **лише готовий venv** і код застосунку, тому в
     фінальний образ не потрапляють компілятори, кеш `pip` і тимчасові файли.
   - `requirements.txt` копіюється окремим шаром **до** коду — зміна будь-якого
     `.py`-файлу не інвалідує кеш встановлення залежностей.
   - Створено непривілейованого користувача `app` (uid/gid 1001); застосунок
     не працює від root.
   - `Gunicorn` запускається з `--preload`, тому `models.init_db()` виконується
     один раз у master-процесі, а не в кожному worker-і.
   - Вбудований `HEALTHCHECK` перевіряє `/health` засобами стандартної
     бібліотеки Python (у `slim`-образі немає `curl`).

2. **Конфігурація через змінні середовища (`app.py`):**
   - `SECRET_KEY`, `DATABASE_PATH`, `FLASK_ENV`, `TRUST_PROXY`,
     `WEB_CONCURRENCY`, `GUNICORN_THREADS` читаються з `os.environ`.
   - Збережено сумісність із локальним запуском: без змінних використовуються
     значення за замовчуванням (`db.sqlite` у корені проєкту).
   - Додано `ProxyFix` (вмикається `TRUST_PROXY=1`), щоб за Nginx коректно
     визначалися IP клієнта та схема запиту.
   - Каталог для БД створюється автоматично, тому шлях можна змінити без
     ручного `mkdir`.

3. **Endpoint `GET /health`:**
   - перевіряє не лише відповідь Flask, а й доступність SQLite
     (`SELECT 1 FROM products LIMIT 1`);
   - повертає `200` та `{"status":"ok","database":"ok","environment":"..."}`
     або `503`, якщо БД недоступна.

4. **Розділення залежностей:**
   - `requirements.txt` — тільки production (Flask, Flasgger, Gunicorn);
   - `requirements-dev.txt` — production + pytest, pytest-cov, coverage.
   Це зменшує образ і прибирає тестові пакети з runtime.

5. **`.dockerignore`:**
   - виключає `.git`, `.venv`, `__pycache__`, `.env`, `*.sqlite`, логи,
     тести, звіти та файли самого Docker;
   - зменшує build context і не дає секретам потрапити в образ.

6. **Docker Compose (dev + prod):**
   - `compose.yaml` — сервіс `app`, іменований volume `shop-data`,
     healthcheck, `restart: unless-stopped`, `init: true`,
     `security_opt: no-new-privileges`, ротація логів `json-file`;
   - `compose.override.yaml` — development: `flask run --debug`, bind mount
     коду, швидший healthcheck; застосовується автоматично;
   - `compose.prod.yaml` — production: Gunicorn, `restart: always`,
     read-only коренева ФС + tmpfs `/tmp`, збільшений retention логів.

7. **Документація `DOCKER.md`:**
   - архітектурна схема (mermaid), таблиця файлів і рішень;
   - інструкції dev/prod-запуску, таблиця змінних середовища;
   - робота з volume, ручний backup через `sqlite3.backup()`;
   - healthcheck, логи, корисні команди, troubleshooting.

8. **Матеріали для напарника:**
   - `lab-reports/TODO_LAB08_FOR_TEAMMATE.md` — покрокова інструкція на другу
     половину: Nginx reverse proxy, backup/restore, логування, troubleshooting,
     звіт і питання на захист.

---

## 3. Таблиця сценаріїв перевірки (Частина 1)

| № | Сценарій | Команда / запит | Очікуваний результат | Фактичний результат |
| :---: | :--- | :--- | :--- | :--- |
| 1 | Валідація Compose | `docker compose config --quiet` | без помилок | ✅ OK |
| 2 | Збірка образу | `docker compose up -d --build` | образ `outerwear-shop:latest` | ✅ 235 МБ |
| 3 | Стан контейнера | `docker compose ps` | `Up (healthy)` | ✅ healthy |
| 4 | Головна сторінка | `GET http://localhost:5000/` | `200` | ✅ `200` |
| 5 | Swagger UI | `GET /apidocs/` | `200` | ✅ `200` |
| 6 | Health check | `GET /health` | `200`, `database: ok` | ✅ `200` |
| 7 | REST API | `GET /api/v1/products` | `200`, 20 товарів | ✅ `200` |
| 8 | Збереження БД | `docker compose restart app` → `SELECT COUNT(*)` | 20 товарів | ✅ 20 |
| 9 | Production-режим | `-f compose.yaml -f compose.prod.yaml up -d` | Gunicorn, `environment: production` | ✅ Gunicorn |
| 10 | Логи | `docker compose logs app` | access/error у stdout | ✅ є |

---

## 4. Архітектура контейнерного середовища

```mermaid
flowchart LR
    U[Браузер / Postman] -->|localhost:5000| A

    subgraph Docker["Docker Compose"]
        A["app<br/>python:3.12-slim<br/>Gunicorn + Flask<br/>uid 1001"]
        V[("volume shop-data<br/>/app/data/db.sqlite")]
        A --- V
    end

    A -.->|"GET /health кожні 30 с"| H[HEALTHCHECK]

    N["Nginx :8080<br/>(Частина 2)"] -.-> A
    B["backup<br/>(Частина 2)"] -.-> V
    B -.-> F[("./backups<br/>db-*.sqlite.gz")]
```

Потік запиту в development: браузер → опублікований порт `5000` → Flask
dev-сервер у контейнері → SQLite у volume. У production (після Частини 2):
браузер → Nginx `:8080` → Gunicorn `app:5000` → SQLite у volume.

**Різниця між development і production:**

| Аспект | `docker compose up` (dev) | `-f compose.yaml -f compose.prod.yaml` |
| :--- | :--- | :--- |
| Сервер | `flask run --debug` | Gunicorn (`WEB_CONCURRENCY` воркерів) |
| Код | bind mount `.:/app` | копія в образі |
| Restart | `unless-stopped` | `always` |
| ФС контейнера | read-write | `read_only` + tmpfs `/tmp` |
| Healthcheck | 15 с, 5 спроб | 30 с, 3 спроби |
| Логи | 10 МБ × 3 | 20 МБ × 5 |
| Призначення | розробка, hot reload | стабільне розгортання |

---

## 5. Ключові фрагменти реалізованого коду

### 5.1. Багатоетапний `Dockerfile`

```dockerfile
ARG PYTHON_VERSION=3.12

# --------------------------- Stage 1: builder --------------------------------
FROM python:${PYTHON_VERSION}-slim AS builder

WORKDIR /build
COPY requirements.txt ./
RUN python -m venv /opt/venv \
    && /opt/venv/bin/pip install --no-cache-dir -r requirements.txt

# --------------------------- Stage 2: runtime --------------------------------
FROM python:${PYTHON_VERSION}-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH" \
    FLASK_ENV=production \
    DATABASE_PATH=/app/data/db.sqlite

RUN groupadd --system --gid 1001 app \
    && useradd --system --uid 1001 --gid app --home-dir /app app \
    && mkdir -p /app/data \
    && chown -R app:app /app

COPY --from=builder /opt/venv /opt/venv
WORKDIR /app
COPY --chown=app:app . .

USER app
EXPOSE 5000

CMD exec gunicorn \
    --bind 0.0.0.0:5000 \
    --workers ${WEB_CONCURRENCY:-2} \
    --threads ${GUNICORN_THREADS:-4} \
    --preload \
    --access-logfile - \
    --error-logfile - \
    app:app
```

### 5.2. Volume, healthcheck і ротація логів у `compose.yaml`

```yaml
services:
  app:
    restart: unless-stopped
    init: true
    security_opt:
      - no-new-privileges:true
    volumes:
      - shop-data:/app/data
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - |
          import sys, urllib.request
          try:
              r = urllib.request.urlopen('http://127.0.0.1:5000/health', timeout=3)
              sys.exit(0 if r.status == 200 else 1)
          except Exception:
              sys.exit(1)
      interval: 30s
      timeout: 5s
      retries: 3
      start_period: 20s
    logging:
      driver: json-file
      options:
        max-size: "10m"
        max-file: "3"

volumes:
  shop-data:
    driver: local
```

### 5.3. Конфігурація застосунку зі змінних середовища

```python
def env_flag(name, default=False):
    value = os.environ.get(name)
    if value is None:
        return default
    return value.strip().lower() in {'1', 'true', 'yes', 'on'}


APP_ENV = os.environ.get('FLASK_ENV', 'production').strip().lower()

app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ.get(
    'SECRET_KEY', 'dev-secret-key-lab05-rest-api'
)
app.config['DATABASE'] = os.environ.get(
    'DATABASE_PATH', os.path.join(app.root_path, 'db.sqlite')
)
app.config['ENV_NAME'] = APP_ENV

_database_dir = os.path.dirname(os.path.abspath(app.config['DATABASE']))
os.makedirs(_database_dir, exist_ok=True)

if env_flag('TRUST_PROXY'):
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)
```

### 5.4. Endpoint `GET /health`

```python
@app.route('/health')
def health():
    """Health check для Docker / оркестратора."""
    try:
        db = models.get_db()
        db.execute('SELECT 1 FROM products LIMIT 1;').fetchone()
        return jsonify({
            'status': 'ok',
            'database': 'ok',
            'environment': app.config['ENV_NAME'],
        }), 200
    except Exception:
        app.logger.exception('Health check failed: database is unavailable')
        return jsonify({
            'status': 'error',
            'database': 'error',
            'environment': app.config['ENV_NAME'],
        }), 503
```

### 5.5. Розділення залежностей

```text
requirements.txt          requirements-dev.txt
├── Flask               ├── -r requirements.txt
├── flasgger            ├── pytest
├── gunicorn            ├── pytest-cov
└── ...                 └── coverage
```

---

## 6. Результати перевірки

### 6.1. Збірка та стан контейнера

Команда:
```powershell
docker compose up -d --build
docker compose ps
```

Результат:
```text
NAME                 IMAGE                   STATUS                    PORTS
outerwear-shop-app   outerwear-shop:latest   Up (healthy)   0.0.0.0:5000->5000/tcp
```

Образ `outerwear-shop:latest` — **235 МБ** (база `python:3.12-slim` + venv,
без компіляторів і кешу pip).

### 6.2. Перевірка HTTP

```text
GET /                     → 200 OK
GET /apidocs/             → 200 OK
GET /api/v1/products      → 200 OK
GET /health               → 200
```

Відповідь `/health`:
```json
{
  "database": "ok",
  "environment": "development",
  "status": "ok"
}
```

### 6.3. Збереження SQLite у volume

```powershell
docker compose restart app
docker compose exec -T app python -c "import sqlite3; print(sqlite3.connect('/app/data/db.sqlite').execute('SELECT COUNT(*) FROM products').fetchone()[0])"
```

Результат:
```text
20
```

Дані збереглися після перезапуску контейнера — volume `shop-data`
змонтований у `/app/data` і не залежить від життєвого циклу контейнера.

### 6.4. Production-конфігурація

Команда:
```powershell
docker compose -f compose.yaml -f compose.prod.yaml up -d
docker compose -f compose.yaml -f compose.prod.yaml ps
```

Результат:
```text
NAME                 STATUS
outerwear-shop-app   Up (healthy)
```

Перевірка процесу всередині контейнера:
```text
/sbin/docker-init -- /bin/sh -c exec gunicorn --bind 0.0.0.0:5000 \
  --workers 4 --threads 4 --timeout 60 --preload ...
```

`/health` у production повертає `"environment": "production"`.
Отже, `compose.prod.yaml` дійсно запускає Gunicorn, а не Flask dev-сервер.

### 6.5. Автоматичні тести застосунку

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

Результат:
```text
95 passed in 2.33s
```

(64 unit-тести Частини 1 ЛР7 + 31 integration-тест напарника.)

### 6.6. Друга частина роботи

Nginx reverse proxy (порт `8080`), автоматичний backup/restore SQLite,
розширене логування та troubleshooting-документація виконуються напарником
за інструкцією `lab-reports/TODO_LAB08_FOR_TEAMMATE.md`. Базові файли
(`compose.yaml`, `compose.prod.yaml`, `compose.override.yaml`) підготовлені
так, щоб його сервіси додавалися без переписування моєї частини.

---

## 7. Висновки

У ході роботи застосунок повністю контейнеризовано: створено оптимізований
багатоетапний образ на `slim`-базі, налаштовано non-root користувача,
healthcheck, ротацію логів і збереження SQLite у volume. Конфігурація
винесена у змінні середовища, а Compose розділено на development та
production. Перевірено, що сайт, Swagger UI та REST API доступні з
контейнера, дані переживають перезапуск, а production-конфігурація запускає
Gunicorn. Це забезпечує відтворюваність середовища, швидкий старт
(`docker compose up`) та готовність до production-розгортання. Друга половина
роботи (Nginx, автоматичний backup/restore) реалізується напарником за
інструкцією `TODO_LAB08_FOR_TEAMMATE.md`.
