# 🐳 Outerwear Shop у Docker (Лабораторна робота №8)

Контейнеризація Flask-застосунку «Теплий Сезон»: багатоетапна збірка, SQLite у
volume, health check, окремі development/production конфігурації, Nginx reverse
proxy, автоматичний backup/restore та ротація логів.

---

## 1. Архітектура

```mermaid
flowchart LR
    U[Браузер / Postman] -->|"dev :5000"| A
    U -->|"prod :8080"| N

    subgraph Docker Host
        subgraph Compose["Docker Compose"]
            N["nginx<br/>nginx:1.27-alpine<br/>reverse proxy"] -->|":80 → app:5000"| A["app<br/>python:3.12-slim<br/>Gunicorn + Flask<br/>uid 1001"]
            V[("volume shop-data<br/>/app/data/db.sqlite")]
            B["backup<br/>scripts/backup.py<br/>gzip + retention 14"]
        end
        A --- V
        B --- V
        B --> F[("./backups<br/>db-*.sqlite.gz")]
    end

    A -.->|"GET /health"| H[HEALTHCHECK<br/>кожні 30 с]
```

**Ключові рішення:**

| Рішення | Навіщо |
| :--- | :--- |
| Багатоетапна збірка (`builder` → `runtime`) | у фінальний образ не потрапляють компілятори, кеш pip і тимчасові файли |
| `python:3.12-slim` | мінімальний Debian-образ, сумісний з усіма wheel-пакетами |
| Окремий шар `requirements.txt` | зміна коду не інвалідує кеш встановлення залежностей |
| Непривілейований користувач `app` (uid 1001) | контейнер не працює від root |
| Gunicorn `--preload` | `init_db()` виконується один раз до старту worker-процесів |
| Named volume `shop-data` | SQLite-файл переживає `down`, перезбирання та оновлення образу |
| `HEALTHCHECK` + `/health` | Docker сам знає, чи застосунок живий, і може перезапустити його |
| `json-file` з `max-size` / `max-file` | логи не «з'їдають» диск |

---

## 2. Структура файлів

| Файл | Призначення |
| :--- | :--- |
| `Dockerfile` | двоетапна збірка образу застосунку |
| `.dockerignore` | виключає з build context тести, `.venv`, БД, секрети, звіти |
| `compose.yaml` | базовий сервіс `app`, volume, healthcheck, ліміти логів |
| `compose.override.yaml` | **development**: Flask dev-сервер, bind mount коду, debug |
| `compose.prod.yaml` | **production**: Gunicorn, Nginx, backup, `restart: always`, read-only ФС, логи 20 МБ × 5 |
| `nginx/default.conf` | конфігурація Nginx reverse proxy, gzip та security headers |
| `scripts/backup.py` | online-резервне копіювання SQLite (`sqlite3.backup()` + gzip + retention) |
| `scripts/restore.py` | відновлення SQLite з `.sqlite.gz` із перевіркою `PRAGMA integrity_check` |
| `.env.example` | шаблон змінних середовища (копіюється у `.env`) |
| `requirements.txt` | продакшн-залежності (Flask, Flasgger, Gunicorn) |
| `requirements-dev.txt` | продакшн-залежності + pytest/coverage |
| `app.py` | конфігурація з env, endpoint `/health`, `ProxyFix` для Nginx |

---

## 3. Швидкий старт (development)

Потрібен **Docker Desktop** (Windows/macOS) або Docker Engine + Compose v2.

```powershell
# 1. (необов'язково) створити .env зі своїми значеннями
Copy-Item .env.example .env

# 2. Зібрати образ і підняти контейнер
docker compose up --build

# 3. Відкрити застосунок
#    Магазин:      http://localhost:5000/
#    Swagger UI:   http://localhost:5000/apidocs/
#    Health check: http://localhost:5000/health
```

`docker compose up` автоматично застосовує `compose.override.yaml`:
Flask запускається в debug-режимі, а папка проєкту монтується в `/app`,
тому зміни в коді підхоплюються без перезбирання.

Зупинка:

```powershell
docker compose down          # контейнер зупинено, БД у volume збережена
docker compose down -v       # УВАГА: видаляє volume разом з усіма даними
```

---

## 4. Production

```powershell
# Секретний ключ обов'язково змініть у .env
docker compose -f compose.yaml -f compose.prod.yaml up -d --build

# Перевірка стану (має бути healthy)
docker compose -f compose.yaml -f compose.prod.yaml ps

# Логи
docker compose -f compose.yaml -f compose.prod.yaml logs -f app
```

Явна передача `-f` **вимикає** автопідхоплення `compose.override.yaml`,
тому production-конфігурація не містить dev-сервера та bind mount.

| Параметр | Development (`compose up`) | Production (`compose.prod.yaml`) |
| :--- | :--- | :--- |
| Сервер | `flask run --debug` | Gunicorn, `WEB_CONCURRENCY` воркерів |
| Код | bind mount з хоста | копія в образі |
| Перезапуск | `unless-stopped` | `always` |
| Файлова система | read-write | `read_only` + tmpfs `/tmp` |
| Логи | 10 МБ × 3 | 20 МБ × 5 |
| Порт | `${APP_PORT}:5000` | Nginx на `${NGINX_PORT:-8080}:80`, `app` лише на `127.0.0.1:${APP_PORT:-5000}` |

---

## 4.1. Nginx reverse proxy (production)

У production-стеку (`compose.prod.yaml`) трафік проходить за схемою:

```text
Client  →  Nginx (:8080 → :80)  →  Gunicorn app (:5000)
```

- **Єдина точка входу:** клієнти звертаються на `http://localhost:8080/`, а прямий порт `app` (`5000`) обмежений локальним інтерфейсом `127.0.0.1`.
- **`TRUST_PROXY=1`:** у `compose.prod.yaml` увімкнено `ProxyFix` у Flask, щоб застосунок отримував реальний IP клієнта та протокол із заголовків `X-Real-IP`, `X-Forwarded-For`, `X-Forwarded-Proto`.
- **Оптимізація та безпека (`nginx/default.conf`):** увімкнено `gzip`-стиснення, `server_tokens off`, обмеження тіла запиту `client_max_body_size 8m`, таймаути проксі та заголовки `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`.

Перевірка через Nginx:

```powershell
curl.exe -I http://localhost:8080/
curl.exe http://localhost:8080/health
curl.exe http://localhost:8080/api/v1/products | Select-Object -First 1
```

---

## 5. Змінні середовища

Усі змінні мають безпечні значення за замовчуванням, тому проєкт запускається
навіть без `.env`. Для реального розгортання скопіюйте `.env.example` → `.env`.

| Змінна | За замовчуванням | Опис |
| :--- | :--- | :--- |
| `SECRET_KEY` | `dev-secret-key-change-me` | ключ підпису сесій Flask; **змініть у production** |
| `FLASK_ENV` | `production` | `development` / `production`; впливає на `/health` |
| `DATABASE_PATH` | `/app/data/db.sqlite` | шлях до SQLite **усередині** контейнера (заданий у Dockerfile) |
| `TRUST_PROXY` | `0` | `1` — довіряти `X-Forwarded-*` від Nginx (`ProxyFix`) |
| `WEB_CONCURRENCY` | `2` (prod: `4`) | кількість worker-процесів Gunicorn |
| `GUNICORN_THREADS` | `4` | потоків на worker |
| `GUNICORN_TIMEOUT` | `60` | таймаут запиту, секунди |
| `APP_PORT` | `5000` | порт на хості |
| `IMAGE_TAG` | `latest` | тег локального образу |

> SQLite погано переносить велику кількість паралельних записів, тому
> `WEB_CONCURRENCY` краще тримати в межах 2–4. Для навчального проєкту цього
> достатньо; для високого навантаження варто перейти на PostgreSQL.

---

## 6. Збереження SQLite через volume

```text
volume shop-data  →  /app/data  →  db.sqlite
```

- Volume створюється Compose автоматично при першому `up`.
- Каталог `/app/data` у образі належить користувачу `app` (uid 1001), тому
  контейнер може писати в нього без root-прав.
- Дані зберігаються при `docker compose restart`, `down`, `build` і
  `docker compose up --build`.
- Видалити дані можна лише командою `docker compose down -v`.

Перевірити вміст сховища:

```powershell
docker volume ls | Select-String outerwear
docker compose exec app ls -la /app/data
docker compose exec app python -c "import sqlite3; print(sqlite3.connect('/app/data/db.sqlite').execute('SELECT COUNT(*) FROM products').fetchone())"
```

### Ручна резервна копія (безпечно на працюючій БД)

SQLite має online backup API, тому копіюємо не файл «як є», а через
`sqlite3.Connection.backup()`:

```powershell
New-Item -ItemType Directory -Force backups | Out-Null
docker compose exec -T app python -c "import sqlite3; s=sqlite3.connect('/app/data/db.sqlite'); d=sqlite3.connect('/tmp/backup.sqlite'); s.backup(d); d.close(); s.close()"
docker compose cp app:/tmp/backup.sqlite ".\backups\db-$(Get-Date -Format yyyyMMdd-HHmmss).sqlite"
```

### Автоматичне резервне копіювання та відновлення

У `compose.prod.yaml` працює окремий сервіс `backup` (`scripts/backup.py`), який:
- створює першу копію одразу після старту, а далі — раз на добу (`--loop 86400`);
- використовує `sqlite3.Connection.backup()` + `PRAGMA integrity_check` та стискає результат у `./backups/db-YYYYmmdd-HHMMSS.sqlite.gz`;
- зберігає останні **14 копій** (`--keep 14`), автоматично видаляючи старіші.

```powershell
# Позаплановий backup (одноразово)
docker compose -f compose.yaml -f compose.prod.yaml run --rm backup python /app/scripts/backup.py --source /data/db.sqlite --dest /backups --keep 14

# Переглянути копії
Get-ChildItem backups | Sort-Object LastWriteTime -Descending | Select-Object -First 5
```

> **УВАГА перед restore:** спочатку зупиніть `app`, щоб уникнути конфлікту запису у SQLite під час заміни файлу.

```powershell
docker compose -f compose.yaml -f compose.prod.yaml stop app
docker compose -f compose.yaml -f compose.prod.yaml run --rm backup python /app/scripts/restore.py --backup /backups/db-YYYYmmdd-HHMMSS.sqlite.gz --target /data/db.sqlite
docker compose -f compose.yaml -f compose.prod.yaml start app
```

---

## 7. Health check

Ендпоінт `GET /health` (`app.py`) перевіряє не лише відповідь Flask, а й
доступність SQLite:

```json
{ "status": "ok", "database": "ok", "environment": "production" }
```

- `200` — застосунок і БД працюють;
- `503` — БД недоступна (контейнер стане `unhealthy`).

Перевірка:

```powershell
docker compose ps                 # STATUS: Up ... (healthy)
curl.exe http://localhost:5000/health
docker inspect --format "{{json .State.Health}}" outerwear-shop-app
```

Docker сам виконує healthcheck кожні 30 с (`start_period` — 20 с).
`depends_on: condition: service_healthy` у Частині 2 дозволить Nginx чекати,
поки застосунок стане здоровим.

---

## 8. Логи

Gunicorn пише access/error-логи у **stdout/stderr**, тому їх видно через Docker:

```powershell
docker compose logs -f app
docker compose logs --tail 100 app
docker compose exec app sh -c "ls -la /app/data"
```

Драйвер `json-file` з ротацією заданий у `compose.yaml`:

```yaml
logging:
  driver: json-file
  options:
    max-size: "10m"   # один файл
    max-file: "3"     # максимум 3 файли
```

Тобто максимум ~30 МБ логів на контейнер (у production — 100 МБ).

### Логи Nginx та перевірка ротації

```powershell
# Логи доступу та помилок Nginx (production)
docker compose -f compose.yaml -f compose.prod.yaml logs -f nginx

# Перевірити конфігурацію ротації логів контейнера app
docker inspect outerwear-shop-app --format "{{json .HostConfig.LogConfig}}"
```

---

## 9. Корисні команди

```powershell
docker compose build --no-cache          # повна перезбірка
docker compose up -d --build             # dev у фоні
docker compose exec app sh               # shell у контейнері
docker compose exec app pip list         # встановлені пакети
docker compose images                    # розмір образу
docker stats outerwear-shop-app          # CPU/RAM у реальному часі
docker compose config                   # перевірити merge конфігурацій
```

---

## 10. Troubleshooting

| Проблема | Причина / рішення |
| :--- | :--- |
| `Cannot connect to the Docker daemon` | Docker Desktop не запущено — відкрийте його та дочекайтеся статусу Engine running |
| `port is already allocated` (5000) | порт зайнятий; задайте `APP_PORT=5001` у `.env` |
| `unhealthy` після старту | `docker compose logs app`; дочекайтеся `start_period` (20 с), перевірте `/health` |
| БД порожня після перезапуску | перевірте, що не виконано `docker compose down -v`; `docker volume ls` |
| `database is locked` | забагато Gunicorn-воркерів; зменшіть `WEB_CONCURRENCY` до 2 |
| Зміни в коді не видно (dev) | переконайтеся, що запущено без `-f compose.prod.yaml`; перезапустіть `docker compose restart app` |
| `Permission denied` для `/app/data` (Linux) | `docker compose run --rm --user root app chown -R app:app /app/data` |
| `502 Bad Gateway` | `app` не `healthy`: перевірте `docker compose ps` та `docker compose logs app` |
| `413 Request Entity Too Large` | збільште `client_max_body_size` у `nginx/default.conf` |
| Nginx не стартує | `docker compose -f compose.yaml -f compose.prod.yaml logs nginx` (синтаксис конфігу) |
| Backup падає з `Permission denied` | перевірте `user: "0:0"` у сервісі `backup` та права на `./backups` |
| Restore не бачить БД / конфлікт | спочатку `stop app`, потім `restore.py`, потім `start app` |
| `!override` не працює | оновіть Docker Compose до 2.24.4+ або приберіть блок `ports: !override` |

---

## 11. Перевірка перед здачею

- [x] `docker compose up --build` піднімає застосунок (Частина 1)
- [x] Сайт відкривається на `http://localhost:5000/`
- [x] Swagger UI доступний на `/apidocs/`
- [x] `/health` повертає `200` і `{"status":"ok"}`
- [x] `docker compose ps` показує `healthy`
- [x] Після `docker compose restart` дані в БД збережені
- [x] `compose.prod.yaml` запускає Gunicorn, Nginx та сервіс `backup`
- [x] Логи мають обмеження розміру
- [ ] Сайт і Swagger UI відкриваються через Nginx на `http://localhost:8080/`
- [ ] `curl -I http://localhost:8080/` містить заголовки безпеки (`X-Frame-Options`, `X-Content-Type-Options`)
- [ ] `./backups` наповнюється `db-*.sqlite.gz` і restore перевірено на реальних даних
