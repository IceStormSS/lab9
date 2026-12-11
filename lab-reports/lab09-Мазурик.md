# Звіт з лабораторної роботи №9

**Тема:** Завершення розробки та презентація проєкту  
**Студент:** Мазурик Матвій Сергійович  
**Група:** Іпз-22  
**Предметна область:** Інтернет-магазин верхнього одягу «Теплий Сезон»  
**Форма виконання:** Командна (Частина 2 — 50%)  
*(Робилось з участю ШІ)*

---

## 1. Мета роботи

Завершити підготовку вебзастосунку до публічної експлуатації: налаштувати декларативне хмарне розгортання на Render із персистентним диском для SQLite та фото товарів, автоматизувати тестування та збірку Docker-образу в CI/CD (GitHub Actions), посилити безпеку Nginx у production-конфігурації (security-заголовки та rate limiting), провести навантажувальне тестування (Locust), перевірити повний цикл резервного копіювання і відновлення даних разом із зображеннями та актуалізувати Postman-колекцію для захисту проєкту.

---

## 2. Особистий внесок у командну роботу (Частина 2 — 50%)

У рамках командного розподілу завдань (50 % / 50 %) після реалізації напарником (Биков Олександр) функціональності застосунку (фото товарів у SQLite, облік складу, wishlist, сортування/пагінація, адмінка, оновлення API та 125 тестів), мною було виконано другу частину проєкту — **інфраструктуру, безпеку, навантажувальне тестування та підготовку до деплою**:

1. **Конфігурація публічного розгортання (`render.yaml`):**
   - Описано Render Blueprint для вебсервісу `outerwear-shop` (Python `3.12.7`, Gunicorn `--workers 2 --threads 4`).
   - Налаштовано `healthCheckPath: /health`, змінні середовища (`SECRET_KEY` з автогенерацією, `FLASK_ENV=production`, `TRUST_PROXY=1`, `DATABASE_PATH=/var/data/db.sqlite`).
   - Підключено постійний диск `shop-data` (`mountPath: /var/data`, `sizeGB: 1`) для збереження SQLite разом із таблицею `product_images` між перезапусками сервісу.

2. **CI/CD у GitHub Actions (`.github/workflows/tests.yml`):**
   - Розширено workflow `Tests & Docker`: після job `test` (`pytest --cov=...`) додано окрему job `docker` (`needs: test`).
   - Job `docker` збирає production-образ `outerwear-shop:ci`, запускає контейнер та виконує smoke-перевірку `GET http://127.0.0.1:5000/health`, запобігаючи потраплянню зламаного `Dockerfile` до гілки `main`.

3. **Безпека production-стеку (`deploy/nginx/security.conf`, `nginx/default.conf`, `compose.prod.yaml`):**
   - Створено `deploy/nginx/security.conf` із заголовками безпеки (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`) та обмеженням частоти запитів (`limit_req zone=forms burst=5 nodelay`, код `429`) для форм замовлення й адмін-панелі (`^/(product/.*/order|admin/.*)$`).
   - У `nginx/default.conf` оголошено зону `limit_req_zone $binary_remote_addr zone=forms:10m rate=10r/m;` та підключено `include /etc/nginx/snippets/security.conf;`.
   - У `compose.prod.yaml` додано монтування `./deploy/nginx/security.conf:/etc/nginx/snippets/security.conf:ro`.

4. **Навантажувальне тестування (`tests/load/locustfile.py`):**
   - Реалізовано сценарій `ShopUser` для Locust із ваговим розподілом запитів: каталог `/shop?sort=price_asc&page=1` (`@task(5)`), сторінка товару `/product/1` (`@task(3)`), API `/api/v1/products` (`@task(1)`) та `/health` (`@task(1)`).
   - Проведено headless-тест (50 користувачів, ramp-up 5/с, 20 с) із збереженням CSV-звіту в `reports/load/lab09_*.csv`.

5. **Перевірка backup / restore drill (`scripts/backup.py`, `scripts/restore.py`):**
   - Підтверджено повний цикл резервного копіювання та відновлення бази даних разом із таблицею `product_images`.

6. **Оновлення Postman-колекції (`postman_collection.json`):**
   - У `GET /api/v1/products/1` додано перевірки полів `stock`, `in_stock`, `has_image`, `image_url`.
   - У `POST /api/v1/products` додано поле `stock: 5` та перевірку його повернення.
   - Додано новий запит `POST Замовлення з перевищенням складу (409 Conflict)` (`quantity: 999`) із тест-скриптом на статус `409` та поле `error`.

---

## 3. Таблиця сценаріїв перевірки

| № | Сценарій | Команда / запит | Очікуваний результат | Фактичний результат |
| :---: | :--- | :--- | :--- | :--- |
| 1 | Модульні та інтеграційні тести | `.venv\Scripts\python.exe -m pytest -q` | усі тести проходять | ✅ **125 passed** |
| 2 | Конфігурація Render | `render.yaml` (Blueprint) | вебсервіс + диск `/var/data` + `/health` | ✅ файл підготовлено (деплой у Render UI) |
| 3 | CI/CD (GitHub Actions) | `.github/workflows/tests.yml` | jobs `test` і `docker` (build + `/health` smoke) | ✅ налаштовано (перевіряється на GitHub) |
| 4 | Безпека Nginx | `deploy/nginx/security.conf` + `nginx/default.conf` | security-заголовки + `limit_req` 10r/m (`429`) | ✅ налаштовано в `compose.prod.yaml` |
| 5 | Навантажувальне тестування | `locust -f tests/load/locustfile.py --headless -u 50 -r 5 -t 20s` | `p95 < 500 мс`, помилок `0 %` | ✅ **409 reqs, 20.83 RPS, p95 = 19 мс, 0 % помилок** |
| 6 | Backup / restore drill | `scripts/backup.py` → test order → `scripts/restore.py` | товари і фото збережені, тестове замовлення зникло | ✅ `products: 20, images: 20, orders: 2 → 3 → 2` |
| 7 | Валідація Postman-колекції | `json.load(open('postman_collection.json'))` | валідний JSON, є поля ЛР9 і тест `409` | ✅ OK |

---

## 4. Архітектура деплою

```mermaid
flowchart LR
    B["Клієнт / Браузер"] -->|"HTTPS / HTTP"| P["Render Proxy / Nginx<br/>security headers + gzip + rate limit"]
    P -->|":5000"| G["Gunicorn + Flask<br/>app:app (2w × 4t)"]
    G --> DB[("SQLite (WAL)<br/>/var/data/db.sqlite<br/>products, product_images, orders")]
    G --> H["GET /health<br/>database: ok"]
    M["UptimeRobot / Better Stack"] -->|"кожні 5 хв"| H
```

---

## 5. Ключові фрагменти реалізованих конфігурацій

### 5.1. `render.yaml`

```yaml
services:
  - type: web
    name: outerwear-shop
    runtime: python
    plan: free
    buildCommand: pip install -r requirements.txt
    startCommand: gunicorn --bind 0.0.0.0:$PORT --workers 2 --threads 4 app:app
    healthCheckPath: /health
    envVars:
      - key: SECRET_KEY
        generateValue: true
      - key: FLASK_ENV
        value: production
      - key: DATABASE_PATH
        value: /var/data/db.sqlite
      - key: PYTHON_VERSION
        value: 3.12.7
      - key: TRUST_PROXY
        value: "1"
    disk:
      name: shop-data
      mountPath: /var/data
      sizeGB: 1
```

### 5.2. CI/CD job для Docker (`.github/workflows/tests.yml`)

```yaml
  docker:
    runs-on: ubuntu-latest
    needs: test
    steps:
      - uses: actions/checkout@v4
      - name: Build production image
        run: docker build -t outerwear-shop:ci .
      - name: Smoke test image
        run: |
          docker run -d --name shop-ci -p 5000:5000 \
            -e SECRET_KEY=ci-secret -e FLASK_ENV=production outerwear-shop:ci
          for i in $(seq 1 30); do
            if curl -fsS http://127.0.0.1:5000/health; then
              docker rm -f shop-ci
              exit 0
            fi
            sleep 2
          done
          docker logs shop-ci
          docker rm -f shop-ci
          exit 1
```

### 5.3. Безпека Nginx (`deploy/nginx/security.conf`)

```nginx
add_header X-Content-Type-Options "nosniff" always;
add_header X-Frame-Options "SAMEORIGIN" always;
add_header Referrer-Policy "strict-origin-when-cross-origin" always;
add_header Permissions-Policy "geolocation=(), microphone=(), camera=()" always;

location ~ ^/(product/.*/order|admin/.*)$ {
    limit_req zone=forms burst=5 nodelay;
    limit_req_status 429;

    proxy_pass http://flask_app;
    proxy_http_version 1.1;

    proxy_set_header Host              $host;
    proxy_set_header X-Real-IP         $remote_addr;
    proxy_set_header X-Forwarded-For   $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_set_header Connection        "";
}
```

### 5.4. Сценарій Locust (`tests/load/locustfile.py`)

```python
from locust import HttpUser, between, task


class ShopUser(HttpUser):
    wait_time = between(1, 3)

    @task(5)
    def catalog(self):
        self.client.get('/shop?sort=price_asc&page=1')

    @task(3)
    def product(self):
        self.client.get('/product/1')

    @task(1)
    def api_products(self):
        self.client.get('/api/v1/products')

    @task(1)
    def health(self):
        self.client.get('/health')
```

---

## 6. Результати перевірки

### 6.1. Автоматичні тести

```text
.\.venv\Scripts\python.exe -m pytest -q
125 passed in 2.77s
```

### 6.2. Навантажувальне тестування (Locust)

Параметри запуску: `50` користувачів, ramp-up `5/с`, тривалість `20 с`, ціль `http://127.0.0.1:5056`.

| Маршрут | Запитів | Помилок | RPS | Медіана (мс) | p95 (мс) | Макс (мс) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `GET /shop?sort=price_asc&page=1` | 223 | 0 (0.00 %) | 11.36 | 7 | 20 | 52 |
| `GET /product/1` | 111 | 0 (0.00 %) | 5.65 | 5 | 18 | 132 |
| `GET /api/v1/products` | 38 | 0 (0.00 %) | 1.93 | 5 | 57 | 57 |
| `GET /health` | 37 | 0 (0.00 %) | 1.88 | 4 | 16 | 36 |
| **Aggregated** | **409** | **0 (0.00 %)** | **20.83** | **6** | **19** | **132** |

Усі показники вкладаються в цільовий орієнтир (**p95 < 500 мс**, **0 % помилок**).

### 6.3. Backup / restore drill (разом із фото в SQLite)

```text
BEFORE_BACKUP:    {'products': 20, 'product_images': 20, 'orders': 2}
[backup] created: backups\db-20261211-182847.sqlite.gz (190574 bytes)
AFTER_TEST_ORDER: {'products': 20, 'product_images': 20, 'orders': 3}
[restore] restored db-20261211-182847.sqlite.gz -> db.sqlite
AFTER_RESTORE:    {'products': 20, 'product_images': 20, 'orders': 2}
```

Після відновлення кількість товарів (`20`) і зображень (`20`) повністю відповідає резервній копії, а тестове замовлення (`orders: 3`), створене після бекапу, коректно відкотилося до `2`.

> **Примітка для здачі:** після підключення репозиторію до Render та UptimeRobot необхідно додати до звіту скріншоти публічного HTTPS-домену, `/health` (`database: ok`), зеленого прогону GitHub Actions і графіка UptimeRobot.

---

## 7. Висновки

У ході виконання другої частини лабораторної роботи №9 підготовлено повну інфраструктуру для публічного розгортання та експлуатації вебзастосунку «Теплий Сезон». Створено декларативну конфігурацію `render.yaml` із персистентним диском для SQLite, розширено CI/CD-пайплайн у `.github/workflows/tests.yml` перевіркою збірки та smoke-тестом Docker-образу, а також посилено Nginx-конфігурацію заголовками безпеки й обмеженням частоти запитів на форми.

Практично перевірено роботу системи під навантаженням за допомогою Locust (409 запитів, 20.83 RPS, p95 = 19 мс, 0 % помилок), підтверджено цілісність резервного копіювання і відновлення бази даних разом із BLOB-зображеннями товарів та оновлено Postman-колекцію для перевірки нових полів і сценарію `409 Conflict`.
