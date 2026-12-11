# TODO для напарника — Лабораторна робота №9 (Частина 2, 50%)

**Кому:** Мазурик Матвій Сергійович
**Від:** Биков Олександр (Частина 1 — функції застосунку)
**Репозиторій:** `lab9` (та сама кодова база, що й ЛР8)
**Дедлайн:** до захисту ЛР9

---

## 0. Що вже готово з мого боку (не переробляй)

- [x] 7 нових функцій: фото товарів, склад, обране, сортування/пагінація,
      іконки категорій, редагування товарів, статистика складу.
- [x] REST API: `stock`, `in_stock`, `has_image`, `image_url`; `409` при нестачі.
- [x] Міграції SQLite, індекси, WAL.
- [x] 121 тест проходить (`pytest -q`).
- [x] Docker-конфігурація з ЛР8 не зламана; фото лежать у тій самій БД.
- [x] Документація `docs/LAB09.md`, презентація `docs/PRESENTATION.md`.

**Твоя частина — інфраструктура, деплой і презентаційні матеріали.**
Не змінюй `models.py`, `routes/`, `templates/`, `services/` без потреби —
якщо потрібна правка застосунку, напиши мені.

### Перед початком

```powershell
git clone https://github.com/IceStormSS/lab9.git
cd lab9
git checkout -b feature/lab09-infra
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q      # має бути 121 passed
```

---

## 1. Публічне розгортання на Render (обов'язково, ~1–2 год)

**Мета:** сайт доступний за HTTPS-посиланням, дані й фото не зникають після
перезапуску.

### 1.1. Створи `render.yaml`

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
    disk:
      name: shop-data
      mountPath: /var/data
      sizeGB: 1
```

### 1.2. Дії в Render

1. New → **Blueprint** → підключи GitHub-репозиторій `lab9`.
2. Render прочитає `render.yaml`; підтверди створення сервісу й диска.
3. Дочекайся статусу **Live**.
4. Перевір:

```powershell
curl.exe -i https://<твій-сервіс>.onrender.com/health
curl.exe -i https://<твій-сервіс>.onrender.com/
curl.exe -i https://<твій-сервіс>.onrender.com/api/v1/products/1
curl.exe -i https://<твій-сервіс>.onrender.com/product/1/image
```

Очікується: `200`, `database: ok`, `image/jpeg`, у товарі `stock` і `image_url`.

### 1.3. Перевірка персистентності

1. Завантаж фото товару в адмінці.
2. Render Dashboard → **Manual Deploy → Restart**.
3. Переконайся, що фото й товар на місці (SQLite на диску `/var/data`).

> ⚠️ На безкоштовному тарифі Render сервіс «засинає». Для захисту це нормально,
> але попередь викладача, що перший запит може тривати 30–60 с. Альтернатива —
> PythonAnywhere (інструкція в `docs/LAB09.md`, розділ 12.2).

### 1.4. Скріншоти для звіту

- [ ] головна сторінка з HTTPS;
- [ ] `/health` з `database: ok`;
- [ ] Swagger UI на публічному домені;
- [ ] фото товару після рестарту.

---

## 2. CI/CD: GitHub Actions (обов'язково, ~40 хв)

Файл `.github/workflows/tests.yml` уже запускає тести. Додай окрему job
збірки Docker-образу, щоб зламаний `Dockerfile` не потрапив у main.

```yaml
name: Tests & Docker

on:
  push:
    branches: [main]
  pull_request:

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: '3.12'
      - name: Install dependencies
        run: pip install -r requirements-dev.txt
      - name: Run tests
        run: pytest -q --cov=services --cov=app --cov=routes --cov=models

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
            if curl -fsS http://127.0.0.1:5000/health; then exit 0; fi
            sleep 2
          done
          docker logs shop-ci
          exit 1
```

**Перевірка:** зроби коміт → GitHub → Actions → обидві job зелені.

---

## 3. Безпека production (Nginx) (обов'язково, ~1 год)

Додай `deploy/nginx/security.conf` і підключи його в `compose.prod.yaml`
(файл `nginx/default.conf` уже існує — не видаляй його, а додай `include`).

```nginx
# deploy/nginx/security.conf
add_header X-Content-Type-Options nosniff always;
add_header X-Frame-Options SAMEORIGIN always;
add_header Referrer-Policy strict-origin-when-cross-origin always;
add_header Permissions-Policy "geolocation=(), microphone=(), camera=()" always;

# Стиснення
gzip on;
gzip_types text/css application/json application/javascript image/svg+xml;
gzip_min_length 1024;

# Обмеження частоти для форм
limit_req_zone $binary_remote_addr zone=forms:10m rate=10r/m;

location ~ ^/(product/.*/order|admin/.*)$ {
    limit_req zone=forms burst=5 nodelay;
    proxy_pass http://app:5000;
}
```

У `compose.prod.yaml` змонтуй файл:

```yaml
  nginx:
    volumes:
      - ./nginx/default.conf:/etc/nginx/conf.d/default.conf:ro
      - ./deploy/nginx/security.conf:/etc/nginx/conf.d/security.conf:ro
```

Перевірка:

```powershell
docker compose -f compose.yaml -f compose.prod.yaml up -d --build
curl.exe -I http://localhost:8080/
```

Очікується `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`,
`Content-Encoding: gzip` для HTML/JSON.

> ⚠️ Не додавай CSP із `unsafe-eval`, поки Tailwind підключений через CDN —
> спочатку перевір, що стилі не зламалися.

---

## 4. Моніторинг і логи (обов'язково, ~30 хв)

1. Переконайся, що `/health` перевіряє БД (це вже зроблено).
2. Налаштуй безкоштовний uptime-монітор (UptimeRobot / Better Stack):
   URL `https://<сервіс>/health`, інтервал 5 хв, alert на email.
3. Перевір логи Render: мають бути `GET /health 200`, помилки — з traceback.
4. Додай у звіт:
   - скріншот uptime-графіка за 24 год;
   - скріншот логів;
   - час відповіді `/health` (має бути < 300 мс).

---

## 5. Навантажувальне тестування (обов'язково, ~1 год)

Створи `tests/load/locustfile.py`:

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

Запуск:

```powershell
.\.venv\Scripts\python.exe -m pip install locust
.\.venv\Scripts\python.exe -m locust -f tests/load/locustfile.py `
  --headless -u 50 -r 5 -t 60s --host http://localhost:5000 `
  --csv reports/load/lab09 --only-summary
```

У звіт додай таблицю: RPS, медіана, p95, відсоток помилок. Орієнтир для
локального запуску: **p95 < 500 мс**, помилок **0 %**.

> Якщо p95 високий — перевір, що не запущений debug-режим і що фото кешуються
> (`304`). Не оптимізуй «на око»: спочатку заміряй.

---

## 6. Backup / restore drill (обов'язково, ~30 хв)

Скрипти `scripts/backup.py` і `scripts/restore.py` уже є. Перевір повний цикл
**разом із фото** (вони тепер у SQLite):

```powershell
.\.venv\Scripts\python.exe scripts\backup.py
# зроби тестове замовлення або зміни товар
.\.venv\Scripts\python.exe scripts\restore.py --latest
```

SQL-перевірка:

```sql
SELECT COUNT(*) FROM products;
SELECT COUNT(*) FROM product_images;
SELECT COUNT(*) FROM orders;
```

Очікується: кількість товарів і фото відповідає бекапу, замовлення після
бекапу зникло. Додай у звіт скріншот до/після.

---

## 7. Postman-колекція (обов'язково, ~30 хв)

У `postman_collection.json`:

- [ ] додай у приклад товару поля `stock`, `in_stock`, `has_image`, `image_url`;
- [ ] додай запит `POST /api/v1/products` з `stock: 5`;
- [ ] додай запит `POST /api/v1/orders` з `quantity: 999` → очікуй `409`;
- [ ] додай тест-скрипт:

```javascript
pm.test('stock is present', () => {
  pm.expect(pm.response.json()).to.have.property('stock');
});
pm.test('order rejected', () => {
  pm.response.to.have.status(409);
});
```

- [ ] експортуй колекцію назад у репозиторій і зроби коміт.

---

## 8. Презентація та звіт (обов'язково, ~1.5 год)

### 8.1. Слайди (твоя частина, 4–5 слайдів)

Готуй на основі `docs/PRESENTATION.md`, слайди 14–16:

1. **Деплой:** Render, persistent disk, HTTPS, `/health`.
2. **CI/CD:** дві job, зелені прогони, що саме перевіряється.
3. **Моніторинг:** uptime-графік, логи, час відповіді.
4. **Навантаження:** RPS, p95, 0 % помилок, висновок.
5. **Безпека Nginx:** заголовки, rate limit, HTTPS.

### 8.2. Демо-відео (1–2 хв, за бажанням)

- відкрий публічний URL;
- покажи `/health`;
- завантаж фото товару;
- перезапусти сервіс і покажи, що фото збереглося.

### 8.3. Звіт `lab-reports/lab09-Мазурик.md`

Структура та сама, що в ЛР8:

1. Мета роботи.
2. Особистий внесок (50%).
3. Таблиця сценаріїв перевірки (деплой, CI, моніторинг, навантаження,
   backup, безпека).
4. Архітектура деплою (mermaid: браузер → Render/Nginx → Gunicorn → SQLite).
5. Ключові фрагменти (render.yaml, workflow, nginx, locust).
6. Результати перевірки (скріншоти, цифри).
7. Висновки.

---

## 9. Чекліст готовності (Definition of Done)

- [ ] Публічний HTTPS-URL відкривається, `/health` → `200 database: ok`.
- [ ] Фото й товари переживають рестарт сервісу.
- [ ] GitHub Actions: тести + Docker build зелені.
- [ ] Nginx віддає security-заголовки, rate limit працює.
- [ ] Uptime-монітор активний, є скріншот.
- [ ] Locust-звіт із RPS/p95/помилками додано.
- [ ] Backup/restore перевірено разом із фото.
- [ ] Postman-колекція оновлена й експортована.
- [ ] Слайди й звіт `lab09-Мазурик.md` готові.
- [ ] Усі зміни закомічені та запушені в `main`.

---

## 10. Питання на захист (підготуй відповіді)

1. Чому фото зберігаються в SQLite, а не у файловій системі? Які мінуси?
2. Як Render Persistent Disk впливає на backup і на ліміти безкоштовного тарифу?
3. Що станеться, якщо два запити одночасно купують останній товар?
4. Навіщо `journal_mode = WAL` і `busy_timeout`?
5. Які заголовки безпеки ти додав і від яких атак вони захищають?
6. Як rate limit у Nginx відрізняється від rate limit у Flask?
7. Які метрики Locust найважливіші й чому p95, а не середнє?
8. Як CI/CD захищає main від зламаного Docker-образу?
9. Як відновити базу після видалення volume?
10. Що буде з фото при `DELETE /api/v1/products/<id>`?

---

## 11. Орієнтовний тайм-план

| День | Завдання |
| :--- | :--- |
| 1 | Render + `render.yaml`, перевірка персистентності |
| 2 | CI/CD, Nginx-безпека, моніторинг |
| 3 | Locust, backup/restore, Postman |
| 4 | Слайди, звіт, фінальний прогін чекліста |

Якщо щось заблоковано (немає доступу до Render, падає Docker) — пиши одразу,
не тягни до дедлайну. Успіхів!
