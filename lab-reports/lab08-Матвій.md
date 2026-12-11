# Звіт з лабораторної роботи №8
**Тема:** Контейнеризація проєкту  
**Студент:** Мазурик Матвій Сергійович  
**Група:** Іпз-22  
**Предметна область:** Інтернет-магазин верхнього одягу «Теплий Сезон»  
**Форма виконання:** Командна (Частина 2 — 50%)  
*(Робилось з Участю ШІ)*

---

## 1. Мета роботи
Опанувати практичні навички побудови production-інфраструктури для контейнеризованого вебзастосунку Flask із SQLite: налаштувати Nginx як reverse proxy з проксіюванням заголовків клієнта, стисненням і заголовками безпеки, реалізувати безпечну стратегію автоматичного резервного копіювання та відновлення бази даних SQLite через online backup API, організувати централізоване логування з ротацією та підготувати документацію з troubleshooting.

---

## 2. Особистий внесок у командну роботу (Частина 2 — 50%)

У рамках командного розподілу завдань (50% / 50%) після виконання напарником (Биков Олександр) базової контейнеризації (`Dockerfile`, `.dockerignore`, `compose.yaml`, `compose.override.yaml`, `GET /health`, `ProxyFix`), мною було реалізовано другу половину проєкту — **production-інфраструктуру, Nginx reverse proxy та систему резервного копіювання**:

1. **Налаштування Nginx як reverse proxy (`nginx/default.conf`):**
   - Описано `upstream flask_app` з `keepalive 32` для ефективного повторного використання з'єднань до `app:5000`.
   - Налаштовано проксіювання маршрутів `/` та `/health` із передачею заголовків `Host`, `X-Real-IP`, `X-Forwarded-For`, `X-Forwarded-Proto`.
   - Увімкнено `gzip`-стиснення для текстових ресурсів та JSON API, приховано версію сервера (`server_tokens off`), обмежено максимальний розмір тіла запиту (`client_max_body_size 8m`) та додано базові заголовки безпеки (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`).

2. **Інтеграція production-сервісів у `compose.prod.yaml`:**
   - Додано сервіс `nginx` (`nginx:1.27-alpine`) на порту `${NGINX_PORT:-8080}:80` із `depends_on: app (condition: service_healthy)`, власним `healthcheck` та ротацією логів (`10m` × 3).
   - Увімкнено `TRUST_PROXY: ${TRUST_PROXY:-1}` у сервісі `app`, щоб `ProxyFix` коректно визначав IP-адресу клієнта та схему за Nginx.
   - Обмежено прямий доступ до порту `5000` сервісу `app` локальним інтерфейсом (`127.0.0.1:${APP_PORT:-5000}:5000` через `ports: !override`), залишивши Nginx єдиною точкою входу.

3. **Система резервного копіювання та відновлення SQLite (`scripts/backup.py`, `scripts/restore.py`):**
   - Розроблено скрипт `scripts/backup.py`, що виконує консистентне копіювання через `sqlite3.Connection.backup()`, перевіряє цілісність `PRAGMA integrity_check`, стискає файл у `.sqlite.gz` і підтримує політику ротації (retention — останні 14 копій).
   - Розроблено скрипт `scripts/restore.py`, який розпаковує архів у тимчасовий файл, перевіряє цілісність через `PRAGMA integrity_check`, створює страхову копію поточної БД `.before-restore` та відновлює цільовий файл.
   - Додано сервіс `backup` у `compose.prod.yaml` із щоденним циклом (`--loop 86400`), монтуванням volume `shop-data` та локальної теки `./backups`.

4. **Логування та оновлення документації (`DOCKER.md`, `.env.example`):**
   - Перевірено налаштування stdout/stderr-логування та ротації логів (`json-file`) для сервісів `app`, `nginx`, `backup`.
   - Оновлено `DOCKER.md`: актуалізовано архітектурну схему, додано розділи «Nginx reverse proxy», «Автоматичне резервне копіювання та відновлення», підрозділ «Логи Nginx та перевірка ротації», розширено таблицю troubleshooting та чекліст перевірки.

---

## 3. Архітектура production-стеку

```mermaid
flowchart LR
    C[Клієнт / Браузер] -->|"HTTP :8080"| N

    subgraph Docker["Docker Compose (Production)"]
        N["nginx<br/>nginx:1.27-alpine<br/>reverse proxy :80"] -->|":80 → app:5000"| A["app<br/>Gunicorn + Flask<br/>uid 1001, read_only"]
        V[("volume shop-data<br/>/app/data/db.sqlite")]
        B["backup<br/>scripts/backup.py<br/>--loop 86400"]
        A --- V
        B --- V
    end

    B -->|"gzip + retention 14"| F[("./backups<br/>db-*.sqlite.gz")]
```

---

## 4. Опис конфігурації `nginx/default.conf`

| Директива | Значення | Призначення |
| :--- | :--- | :--- |
| `upstream flask_app` | `server app:5000; keepalive 32;` | Пул постійних з'єднань до Gunicorn-контейнера `app` |
| `server_tokens` | `off` | Приховує версію Nginx у відповідях та сторінках помилок |
| `client_max_body_size` | `8m` | Захищає бекенд від надто великих HTTP-запитів |
| `gzip` / `gzip_types` | `on` (`min_length 1024`) | Стискає HTML, CSS, JSON та JS-відповіді |
| `X-Content-Type-Options` | `nosniff` | Забороняє браузеру MIME-sniffing |
| `X-Frame-Options` | `SAMEORIGIN` | Захист від clickjacking (вбудовування в сторонні iframe) |
| `Referrer-Policy` | `strict-origin-when-cross-origin` | Обмежує передачу Referer на зовнішні домени |
| `proxy_pass` | `http://flask_app` | Перенаправляє запити на внутрішній порт `5000` сервісу `app` |
| `X-Real-IP` / `X-Forwarded-For` | `$remote_addr` / `$proxy_add_x_forwarded_for` | Передає справжню IP-адресу клієнта для `ProxyFix` у Flask |
| `X-Forwarded-Proto` | `$scheme` | Передає вихідний протокол (`http` / `https`) |
| `proxy_connect_timeout` / `read` / `send` | `5s` / `60s` / `60s` | Таймаути очікування відповіді від Gunicorn |

---

## 5. Backup стратегія для SQLite

### Чому `sqlite3.Connection.backup()`, а не `cp`
Звичайне копіювання файлу (`cp`) під час роботи застосунку може захопити неповний або неузгоджений стан бази даних (у момент активної транзакції чи запису журналу), що призведе до пошкодження резервної копії. Вбудований online backup API Python (`sqlite3.Connection.backup()`) блокує сторінки коректно на рівні SQLite і гарантує консистентний знімок без зупинки сервісу.

### Політика зберігання (Retention) та розклад
- **Розклад у контейнері:** сервіс `backup` запускається з параметром `--loop 86400` (одна копія одразу після старту, далі — раз на добу).
- **Альтернатива на хості:** може запускатися через Windows Task Scheduler (`schtasks`) або Linux `cron` (наприклад, щодня о `03:00`).
- **Retention (`--keep 14`):** зберігаються останні 14 добових копій у форматі `db-YYYYmmdd-HHMMSS.sqlite.gz`, старіші видаляються автоматично. Це дозволяє відновити стан за останні два тижні без переповнення диска.

### Процедура відновлення (`restore`)
1. Обов'язково зупинити контейнер `app`, щоб закрити активні з'єднання з `db.sqlite`:
   ```powershell
   docker compose -f compose.yaml -f compose.prod.yaml stop app
   ```
2. Запустити `scripts/restore.py` із перевіркою `PRAGMA integrity_check`:
   ```powershell
   docker compose -f compose.yaml -f compose.prod.yaml run --rm backup python /app/scripts/restore.py --backup /backups/db-YYYYmmdd-HHMMSS.sqlite.gz --target /data/db.sqlite
   ```
3. Запустити `app` знову:
   ```powershell
   docker compose -f compose.yaml -f compose.prod.yaml start app
   ```

---

## 6. Ключові фрагменти реалізованого коду

### 6.1. Production-сервіси у `compose.prod.yaml`
```yaml
  nginx:
    image: nginx:1.27-alpine
    container_name: outerwear-shop-nginx
    restart: always
    depends_on:
      app:
        condition: service_healthy
    ports:
      - "${NGINX_PORT:-8080}:80"
    volumes:
      - ./nginx/default.conf:/etc/nginx/conf.d/default.conf:ro
    healthcheck:
      test: ["CMD", "wget", "-q", "--spider", "http://127.0.0.1/health"]
      interval: 30s
      timeout: 5s
      retries: 3
      start_period: 10s
```

### 6.2. Функція створення бекапу (`scripts/backup.py`)
```python
src = sqlite3.connect(f"file:{source}?mode=ro", uri=True, timeout=10)
dst = sqlite3.connect(tmp_path, timeout=10)
try:
    src.backup(dst)
    dst.commit()
    check = dst.execute("PRAGMA integrity_check;").fetchone()[0]
    if check != "ok":
        sys.exit(f"[backup] integrity check failed: {check}")
finally:
    dst.close()
    src.close()
```

---

## 7. Сценарії та команди перевірки

Для повної перевірки production-стеку на машині з встановленим Docker Desktop виконуються такі кроки:

1. **Запуск та перевірка стану контейнерів (`app` і `nginx` — `healthy`, `backup` — `Up`):**
   ```powershell
   docker compose -f compose.yaml -f compose.prod.yaml up -d --build
   docker compose -f compose.yaml -f compose.prod.yaml ps
   ```
2. **Перевірка Nginx та заголовків безпеки:**
   ```powershell
   curl.exe -I http://localhost:8080/
   curl.exe http://localhost:8080/health
   curl.exe http://localhost:8080/api/v1/products | Select-Object -First 1
   ```
3. **Перевірка логів та ротації:**
   ```powershell
   docker compose -f compose.yaml -f compose.prod.yaml logs -f nginx
   docker inspect outerwear-shop-app --format "{{json .HostConfig.LogConfig}}"
   ```
4. **Перевірка backup та restore на реальних даних:**
   ```powershell
   # Ручний backup
   docker compose -f compose.yaml -f compose.prod.yaml run --rm backup python /app/scripts/backup.py --source /data/db.sqlite --dest /backups --keep 14
   Get-ChildItem backups | Sort-Object LastWriteTime -Descending | Select-Object -First 5

   # Відновлення після docker compose down -v
   docker compose -f compose.yaml -f compose.prod.yaml stop app
   docker compose -f compose.yaml -f compose.prod.yaml run --rm backup python /app/scripts/restore.py --backup /backups/db-YYYYmmdd-HHMMSS.sqlite.gz --target /data/db.sqlite
   docker compose -f compose.yaml -f compose.prod.yaml start app
   ```

> **Примітка для здачі:** після запуску на ПК з Docker Desktop сюди необхідно додати скріншоти `docker compose ps`, виводу `curl -I http://localhost:8080/`, вмісту `./backups` та результату відновлення БД.

---

## 8. Висновки
У ході виконання другої частини лабораторної роботи №8 було побудовано повноцінну production-інфраструктуру для контейнеризованого Flask-застосунку. Налаштовано Nginx reverse proxy як єдину точку входу на порт `8080` із передачею проксі-заголовків (`TRUST_PROXY=1` / `ProxyFix`), стисненням трафіку та базовими заголовками безпеки.

Реалізовано автоматичне резервне копіювання SQLite через online backup API (`sqlite3.Connection.backup()`) із перевіркою цілісності, стисненням у gzip та політикою зберігання останніх 14 копій, а також окремий скрипт відновлення `scripts/restore.py`. Усю архітектуру, команди експлуатації, логування та сценарії troubleshooting задокументовано в `DOCKER.md`.
