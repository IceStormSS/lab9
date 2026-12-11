# Лабораторна робота №9 — завершення розробки та презентація проєкту

**Проєкт:** інтернет-магазин верхнього одягу «Теплий Сезон»
**Стек:** Python 3.12+, Flask 3.1, SQLite, Pillow, pytest, Docker
**Автор частини 1:** Биков Олександр, група Іпз-22

---

## 1. Мета та обсяг роботи

Лабораторна робота №9 завершує цикл розробки: потрібно довести застосунок до
стану готового продукту — виправити помилки, додати щонайменше п'ять нових
функцій, відшліфувати інтерфейс, розширити документацію й тести, підготувати
презентацію та (за можливості) публічне розгортання.

Робота поділена 50/50:

| Частина | Виконавець | Зміст |
| :--- | :--- | :--- |
| **1 (50%)** | Олександр | Функції застосунку: фото товарів, склад, обране, каталог, UI/UX, API, тести, документація, презентація |
| **2 (50%)** | Мазурик Матвій | Інфраструктура: публічний деплой, CI/CD, моніторинг, безпека Nginx, навантажувальні тести, backup/restore, звіт |

Інструкція для другої частини — [`lab-reports/TODO_LAB09_FOR_TEAMMATE.md`](../lab-reports/TODO_LAB09_FOR_TEAMMATE.md).

---

## 2. Архітектура застосунку

```mermaid
flowchart LR
    B["Браузер<br/>HTML + Tailwind"] -->|HTTP| F

    subgraph Flask["Flask application"]
        F["app.py<br/>маршрути, помилки,<br/>security headers"]
        F --> S["routes/shop.py<br/>каталог, товар, замовлення,<br/>/product/id/image"]
        F --> A["routes/admin.py<br/>CRUD, фото, склад"]
        F --> W["routes/wishlist.py<br/>обране (session)"]
        F --> V1["routes/api_v1.py"]
        F --> V2["routes/api_v2.py"]
        S --> M["models.py<br/>SQLite CRUD"]
        A --> M
        W --> M
        V1 --> M
        V2 --> M
        A --> I["services/images.py<br/>Pillow: валідація,<br/>стиснення, демо-постери"]
        S --> C["services/catalog.py<br/>іконки, бейджі складу"]
        V1 --> SV["services/serializers.py<br/>stock / image_url"]
        M --> DB[("SQLite<br/>db.sqlite<br/>WAL + індекси")]
        M --> IMG[("product_images<br/>BLOB")]
    end
```

**Потік запиту каталогу:**

1. `GET /shop?category=Куртки&sort=price_asc&page=2`
2. `routes/shop.py` валідовує параметри через `services.validation.parse_pagination`.
3. `models.get_all_products()` робить один `SELECT` із `LEFT JOIN product_images`
   (ознака `has_image`) та `ORDER BY` із білого списку.
4. `paginate()` нарізає список, шаблон `shop.html` рендерить картки.
5. Зображення запитуються окремо (`/product/<id>/image`), браузер кешує їх за
   ETag на 7 днів.

**Потік завантаження фото:**

1. Адмін надсилає `multipart/form-data` на `/admin/products/<id>/image`.
2. `services/images.process_product_image()` перевіряє розмір (≤ 5 МБ),
   формат (JPEG/PNG/WebP/GIF/BMP), мінімальні розміри та `verify()`.
3. Pillow застосовує EXIF-поворот, прибирає прозорість, зменшує до 1200 px і
   стискає у JPEG (quality 82).
4. Байти пишуться в `product_images` (UPSERT). Оригінальний файл на диск не
   зберігається — резервна копія SQLite автоматично містить і фото.

---

## 3. Структура проєкту (нові файли ЛР9)

```text
routes/
├── shop.py              # + image endpoint, сортування, пагінація, stock-aware замовлення
├── admin.py             # + редагування товару, фото, статистика складу
├── wishlist.py          # NEW: обране на сесії
services/
├── images.py            # NEW: валідація/стиснення фото + генератор демо-постерів
├── catalog.py           # NEW: іконки категорій, бейджі складу, підписи сортування
├── serializers.py       # NEW: єдина серіалізація товару для API v1/v2
└── validation.py        # + валідація stock
templates/
├── _macros.html         # NEW: картка товару, серце, бейдж складу
├── 404.html             # NEW: кастомна сторінка помилки
├── wishlist.html        # NEW: сторінка обраного
├── shop.html            # + фільтри, сортування, пагінація, картки з фото
├── product_detail.html  # + фото, хлібні крихти, схожі товари, блокування замовлення
├── home.html            # + статистика, категорії, картки
├── base.html            # + обране, активна навігація, футер ЛР9
└── admin/
    ├── products.html    # + фото, склад, акордеон редагування
    └── dashboard.html   # + вартість складу, низькі залишки
tests/test_lab09_features.py  # NEW: 30 тестів
docs/LAB09.md, docs/PRESENTATION.md
```

---

## 4. База даних

```mermaid
erDiagram
    PRODUCTS ||--o| PRODUCT_IMAGES : "1:1 (BLOB)"
    PRODUCTS ||--o{ ORDER_ITEMS : "1:N"
    ORDERS ||--o{ ORDER_ITEMS : "1:N"
    CUSTOMERS ||--o{ ORDERS : "1:N"

    PRODUCTS {
        int id PK
        string name
        string category
        real price
        text description
        int stock
        timestamp created_at
    }
    PRODUCT_IMAGES {
        int product_id PK,FK
        blob data
        string mimetype
        int width
        int height
        timestamp updated_at
    }
    ORDERS {
        int id PK
        int customer_id FK
        string customer_name
        string customer_phone
        string customer_address
        string status
        real total_price
        string coupon_code
        real discount_amount
        timestamp created_at
    }
```

### Міграції без ORM

Застосунок не використовує Alembic, тому `models.init_db()` виконує
ідемпотентні міграції:

```python
cursor.execute('PRAGMA table_info(products);')
product_columns = {row[1] for row in cursor.fetchall()}
if 'stock' not in product_columns:
    cursor.execute(
        'ALTER TABLE products ADD COLUMN stock INTEGER NOT NULL DEFAULT 10;'
    )
```

Нові таблиці створюються через `CREATE TABLE IF NOT EXISTS`, індекси — через
`CREATE INDEX IF NOT EXISTS`. Це дозволяє оновлювати застосунок поверх бази
ЛР8 без втрати даних.

### Індекси та режим WAL

```sql
CREATE INDEX IF NOT EXISTS idx_products_category ON products(category);
CREATE INDEX IF NOT EXISTS idx_products_price ON products(price);
CREATE INDEX IF NOT EXISTS idx_products_stock ON products(stock);
CREATE INDEX IF NOT EXISTS idx_order_items_order ON order_items(order_id);
CREATE INDEX IF NOT EXISTS idx_orders_status ON orders(status);
```

Кожне з'єднання вмикає `journal_mode = WAL` та `busy_timeout = 5000`:
читання не блокує запис, а короткі піки конкурентних запитів не призводять до
`database is locked`.

---

## 5. Нові функції (7 основних)

### 5.1. Фото товарів

- завантаження під час створення товару та окремо з таблиці адмінки;
- перевірка реального вмісту файлу (а не MIME від клієнта), ліміт 5 МБ,
  мінімум 64×64 px, захист від decompression bomb;
- EXIF-поворот, flatten прозорості, стиснення у JPEG, максимум 1200 px;
- зберігання BLOB у SQLite → фото потрапляють у backup і Docker volume;
- віддача `/product/<id>/image` з `ETag`, `If-None-Match → 304` та
  `Cache-Control: public, max-age=604800, immutable`;
- URL фото версіонується (`?v=<updated_at>`), тому після заміни зображення
  браузер одразу завантажує нове, а не показує старе з кешу;
- демонстраційні градієнтні постери генеруються для товарів без фото
  (тільки поза тестами), тому каталог наповнений одразу.

### 5.2. Облік складу

- колонка `stock`, поля у формах створення/редагування;
- бейджі «В наявності: N», «Залишилось N», «Немає в наявності»;
- замовлення понад залишок відхиляється з поясненням;
- залишок зменшується в тій самій транзакції, що й створення замовлення;
- скасування замовлення повертає товар на склад, повторна активація — знову
  списує (з перевіркою);
- для товару без залишку форма замовлення не показується.

### 5.3. Обране (wishlist)

- серце на кожній картці та сторінці товару;
- список ID у підписаній сесії Flask, без реєстрації;
- лічильник у навігації (десктоп і мобільний);
- окрема сторінка `/wishlist` з можливістю очистити;
- видалені з каталогу товари автоматично зникають зі списку.

### 5.4. Каталог: сортування, пагінація, фільтри

- сортування: новинки, ціна ↑/↓, назва А–Я, за наявністю (білий список SQL);
- пагінація по 12 товарів із збереженням усіх фільтрів;
- фільтр «лише в наявності»;
- швидкі категорії з іконками та кількістю товарів;
- порожній стан із підказкою, як скинути фільтри.

### 5.5. UI/UX

- єдиний макрос картки товару (немає дублювання розмітки);
- sticky-навігація з підсвіткою активного розділу;
- хлібні крихти в каталозі та на сторінці товару;
- адаптивні сітки 1/2/3/4 колонки, `line-clamp`, `aspect-ratio`;
- хлібні крихти, порожні стани, `aria-label`, `role="status"` для flash;
- кастомна сторінка 404 замість повернення головної з кодом 404.

### 5.6. Адмінка

- додавання товару з фото та залишком;
- акордеон редагування (назва, категорія, ціна, опис, залишок, фото,
  видалення фото);
- прев’ю фото у списку, позначка «без фото»;
- дашборд: вартість складу, кількість позицій без залишку та без фото,
  таблиця низьких залишків (≤ 3 шт.);
- узгоджений перелік статусів замовлення (`Доставлено` замість `Виконано`).

### 5.7. API та безпека

- `stock`, `in_stock`, `has_image`, `image_url` у відповідях `/api/v1` і `/api/v2`;
- `stock` валідовується під час створення/оновлення товару;
- сервер ігнорує ціну з тіла замовлення й бере її з БД;
- недостатньо товару → `409 Conflict` з поясненням;
- security-заголовки: `X-Content-Type-Options`, `X-Frame-Options`,
  `Referrer-Policy`;
- параметризовані SQL-запити, whitelist сортувань, ліміт розміру завантаження.

---

## 6. REST API: зміни ЛР9

| Метод | URL | Що змінилося |
| :--- | :--- | :--- |
| `GET` | `/api/v1/products` | `stock`, `in_stock`, `has_image`, `image_url` у кожному об'єкті |
| `GET` | `/api/v1/products/<id>` | те саме + `image_url` (абсолютний) |
| `POST` | `/api/v1/products` | необов'язкове поле `stock` (int ≥ 0, за замовчуванням 10) |
| `PUT` | `/api/v1/products/<id>` | `stock` оновлюється, якщо переданий |
| `POST` | `/api/v1/orders` | ціна береться з БД; `409`, якщо товару не вистачає |
| `PATCH` | `/api/v1/orders/<id>/status` | скасування повертає товар на склад; `409` при конфлікті |
| `GET` | `/api/v2/products` | ті самі поля у конверті `items` |

Приклад відповіді:

```json
{
  "id": 1,
  "name": "Зимова куртка-пуховик",
  "category": "Куртки",
  "price": 3200.0,
  "description": "Теплий пуховик з водовідштовхувальної тканини.",
  "stock": 9,
  "created_at": "2026-12-11 17:15:37",
  "has_image": true,
  "in_stock": true,
  "image_url": "http://127.0.0.1:5000/product/1/image"
}
```

---

## 7. Інструкція користувача

### Покупець

1. Відкрийте **Каталог** — товари можна шукати, фільтрувати за категорією,
   сортувати та гортати сторінки.
2. Натисніть **♡** на картці, щоб зберегти товар в **Обране**.
3. Відкрийте товар — побачите фото, ціну, опис і залишок.
4. Заповніть ім'я, телефон, адресу, за потреби промокод і натисніть
   **Оформити замовлення**.
5. Якщо товару немає на складі, кнопка замовлення не показується.
6. Статус замовлення можна перевірити на сторінці **Мої замовлення** за
   номером телефону.

### Адміністратор

1. Відкрийте **Адмін-панель → Товари магазину**.
2. Додайте товар: назва, категорія, ціна, залишок, опис, фото.
3. Розгорніть **✏️ Редагувати товар або фото**, щоб змінити дані, замінити чи
   видалити зображення.
4. На дашборді перегляньте вартість складу та товари, яких залишилось ≤ 3.
5. У розділі **Замовлення** змінюйте статуси; скасування автоматично повертає
   товар на склад.

---

## 8. Інструкція розробника

### Локальний запуск

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe app.py
```

Сайт: <http://127.0.0.1:5000/> · Swagger: <http://127.0.0.1:5000/apidocs/>

### Тести

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m pytest -m unit -q
.\.venv\Scripts\python.exe -m pytest tests/test_lab09_features.py -v
```

### Docker

```powershell
docker compose up -d --build
docker compose -f compose.yaml -f compose.prod.yaml up -d --build
```

Фото зберігаються в тій самій SQLite, що й дані, тому окремий volume не
потрібен — достатньо наявного `shop-data` → `/app/data`.

### Додавання нової категорії

1. Додайте товар із новою категорією в адмінці.
2. За бажанням додайте іконку й кольори в `services/catalog.py`
   (`CATEGORY_META`). Без цього використовується типова іконка 🧣.

---

## 9. Тестування

```text
125 passed in 5.02s
```

| Група | Файл | Кількість |
| :--- | :--- | :---: |
| Unit: валідація | `tests/test_unit_validation.py` | 30 |
| Unit: розрахунки/пагінація | `tests/test_unit_calculations.py` | 34 |
| Integration: REST API | `tests/test_integration_api.py` | 31 |
| **Integration: ЛР9** | `tests/test_lab09_features.py` | **30** |

Нові тести перевіряють:

- генерацію демо-постерів і стиснення великих фото;
- відмову для не-зображень і порожніх файлів;
- завантаження фото через адмінку та віддачу з ETag/304;
- приймання справжнього JPEG та відмову для файлів > 5 МБ;
- зміну версії URL після заміни фото (кеш не показує старе зображення);
- додавання товару з фото, редагування, видалення фото;
- списання складу, відмову при нестачі, повернення при скасуванні;
- ігнорування ціни клієнта;
- обране: додавання, видалення, очищення, 404;
- сортування, пагінацію, фільтр наявності;
- нові поля API та `409` для нестачі товару;
- кастомну 404 та security-заголовки;
- каскадне видалення фото разом із товаром.

---

## 10. Продуктивність

| Захід | Ефект |
| :--- | :--- |
| `LEFT JOIN product_images` одним запитом | немає N+1 запитів для ознаки фото |
| Пагінація по 12 | менший HTML і час рендерингу каталогу |
| Індекси `category`, `price`, `stock` | швидші фільтри та сортування |
| WAL + `busy_timeout` | паралельні читачі не блокують запис |
| ETag + `Cache-Control: immutable` | повторні перегляди фото — `304` без передачі байтів |
| Стиснення до 1200 px / JPEG q82 | 13–16 КБ на демо-постер замість мегабайтів |
| `loading="lazy"` + `decoding="async"` | браузер не вантажить позаекранні фото |
| Один SQL-запит категорій із `COUNT` | замість запиту на кожну категорію |

**Lighthouse для `/shop`:** Accessibility **100**, Best Practices **100**,
SEO **100** (контрастність службових підписів перевірена й виправлена).

---

## 11. Безпека

- **Завантаження файлів:** перевірка сигнатури через Pillow, білий список
  форматів, ліміт 5 МБ і 40 Мпікс, `verify()` перед обробкою.
- **SQL-ін'єкції:** усі значення — параметри `?`; сортування — whitelist.
- **Підміна ціни:** `create_order()` бере ціну та залишок із БД.
- **Надзамовлення:** перевірка `quantity <= stock` у транзакції.
- **XSS:** Jinja автоекранує; `|safe` не використовується.
- **Кліки/фрейми:** `X-Frame-Options: SAMEORIGIN`, `nosniff`,
  `Referrer-Policy`.
- **Секрети:** `SECRET_KEY` і шлях до БД — через змінні середовища, `.env`
  у `.gitignore`.

---

## 12. Розгортання

### 12.1. Render (безкоштовний веб-сервіс)

1. Створіть **Web Service** з GitHub-репозиторію.
2. Build command: `pip install -r requirements.txt`.
3. Start command: `gunicorn --bind 0.0.0.0:$PORT --workers 2 --threads 4 app:app`.
4. Додайте **Persistent Disk** (наприклад, 1 ГБ) із mount path `/var/data`.
5. Environment variables:
   - `SECRET_KEY` — випадковий рядок;
   - `DATABASE_PATH=/var/data/db.sqlite`;
   - `FLASK_ENV=production`.
6. Health check path: `/health`.

### 12.2. PythonAnywhere

1. Upload/Clone репозиторій, створіть virtualenv:
   `mkvirtualenv --python=/usr/bin/python3.12 shop`.
2. `pip install -r requirements.txt`.
3. У WSGI-файлі:

```python
import sys
path = '/home/USERNAME/lab9'
if path not in sys.path:
    sys.path.insert(0, path)

from app import app as application
```

4. Reload web app. SQLite-файл лежить у робочій директорії; для бекапів
   використовуйте `sqlite3 .backup`.

### 12.3. Docker

```powershell
docker compose -f compose.yaml -f compose.prod.yaml up -d --build
```

Nginx термінує HTTPS, Gunicorn обслуговує Flask, SQLite лежить у volume.

---

## 13. Обмеження та напрямки розвитку

- немає автентифікації адмінки — у навчальному проєкті доступ відкритий;
- обране живе в сесії, а не в акаунті;
- SQLite достатньо для навчального навантаження; для великого трафіку —
  PostgreSQL і Redis-кеш;
- зображення зберігаються в БД; за потреби — S3-сумісне сховище.

---

## 14. Чекліст виконання ЛР9 (Частина 1)

- [x] Виправлено помилки (404-сторінка, статуси замовлень, ціни з клієнта).
- [x] Додано 5+ нових функцій (фото, склад, обране, сортування/пагінація,
      іконки категорій, редагування товарів, статистика складу).
- [x] Відшліфовано адаптивний UI та доступність.
- [x] Розширено REST API та валідацію.
- [x] Оптимізовано продуктивність (індекси, WAL, ETag, lazy-load).
- [x] Додано заходи безпеки.
- [x] 125 тестів проходить.
- [x] Оновлено документацію, створено презентацію та звіт.
- [ ] Публічне розгортання та CI/CD — Частина 2 (Матвій).
