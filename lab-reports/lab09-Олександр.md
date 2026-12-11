# Звіт з лабораторної роботи №9

**Тема:** Завершення розробки та презентація проєкту
**Студент:** Биков Олександр
**Група:** Іпз-22
**Предметна область:** Інтернет-магазин верхнього одягу «Теплий Сезон»
**Форма виконання:** Командна (Частина 1 — 50%)
*(Робилось з участю ШІ)*

---

## 1. Мета роботи

Завершити розробку навчального вебзастосунку: виправити виявлені помилки,
додати щонайменше п'ять нових функцій, відшліфувати адаптивний інтерфейс,
розширити документацію й автоматичні тести, оптимізувати продуктивність та
безпеку, підготувати презентацію і матеріали для публічного розгортання.

---

## 2. Особистий внесок у командну роботу (Частина 1 — 50%)

У рамках поділу 50 % / 50 % мною реалізовано клієнтську та серверну
функціональність «останньої милі» проєкту.

### 2.1. Фото товарів

- нова таблиця `product_images` (1:1 до `products`, BLOB) — фото зберігаються
  в SQLite, тому автоматично потрапляють у backup і Docker volume;
- сервіс `services/images.py`: перевірка розміру (≤ 5 МБ), реального формату
  (JPEG/PNG/WebP/GIF/BMP), мінімальних розмірів, захист від decompression bomb,
  EXIF-поворот, видалення прозорості, зменшення до 1200 px і стиснення JPEG q82;
- маршрут `GET /product/<id>/image` з `ETag`, `If-None-Match → 304` та
  `Cache-Control: public, max-age=604800, immutable`;
- завантаження під час створення товару та окремо з таблиці адмінки; заміна й
  видалення фото;
- генератор демонстраційних градієнтних постерів для товарів без фото (поза
  тестами), щоб каталог був наповнений одразу після першого запуску;
- виправлено кешування після заміни фото: URL зображення містить версію
  (`?v=<updated_at>`), тому нове фото видно одразу, а не через 7 днів.

### 2.2. Облік складу

- колонка `stock` із ідемпотентною міграцією для баз ЛР8;
- бейджі «В наявності: N», «Залишилось N шт.», «Немає в наявності»;
- заборона замовляти більше, ніж є; перевірка й списання в одній транзакції;
- ціна береться з БД, а не з тіла запиту (виправлення вразливості);
- скасування замовлення повертає товар на склад, повторна активація — списує;
- для товару з нульовим залишком форма замовлення не показується.

### 2.3. Обране (wishlist)

- Blueprint `routes/wishlist.py`, список ID у підписаній сесії Flask;
- серце на картці та сторінці товару, лічильник у навігації;
- сторінка `/wishlist` з очищенням; видалені товари зникають автоматично.

### 2.4. Каталог та UI/UX

- сортування (новинки, ціна ↑/↓, назва, наявність) через білий список SQL;
- пагінація по 12 із збереженням фільтрів;
- фільтр «лише в наявності», швидкі категорії з іконками та кількістю;
- єдиний макрос картки `templates/_macros.html`, хлібні крихти, порожні стани,
  sticky-навігація з активною вкладкою, адаптивні сітки;
- кастомна сторінка 404 замість повернення головної з кодом 404.

### 2.5. Адмінка

- додавання товару з фото й залишком;
- акордеон редагування (назва, категорія, ціна, опис, залишок, фото);
- дашборд: вартість складу, позиції без залишку та без фото, низькі залишки;
- узгоджено статуси замовлень (`Доставлено` замість `Виконано`).

### 2.6. API, продуктивність, безпека

- поля `stock`, `in_stock`, `has_image`, `image_url` у `/api/v1` і `/api/v2`;
- `409 Conflict` при нестачі товару; валідація `stock`;
- індекси `category`, `price`, `stock`, `order_items.order_id`, `orders.status`;
- `journal_mode = WAL` і `busy_timeout = 5000`;
- security-заголовки `X-Content-Type-Options`, `X-Frame-Options`,
  `Referrer-Policy`; параметризовані SQL-запити; ліміти завантаження.

### 2.7. Тести й документація

- 26 нових тестів у `tests/test_lab09_features.py`, разом **125 тестів**;
- `docs/LAB09.md` (архітектура, БД, API, інструкції, деплой);
- `docs/PRESENTATION.md` (16 слайдів + нотатки + питання на захист);
- `lab-reports/TODO_LAB09_FOR_TEAMMATE.md` — інструкція на другу половину.

---

## 3. Таблиця сценаріїв перевірки (Частина 1)

| № | Сценарій | Команда / запит | Очікуваний результат | Фактичний результат |
| :---: | :--- | :--- | :--- | :--- |
| 1 | Компіляція модулів | `python -m py_compile ...` | без помилок | ✅ OK |
| 2 | Автоматичні тести | `pytest -q` | усі тести проходять | ✅ **125 passed** |
| 3 | Головна сторінка | `GET /` | `200`, статистика й категорії | ✅ `200` |
| 4 | Каталог, сортування | `GET /shop?sort=price_asc` | `200`, найдешевші першими | ✅ `200` |
| 5 | Пагінація | `GET /shop?page=2` | `200`, «Сторінка 2 з 2» | ✅ `200` |
| 6 | Фільтр наявності | `GET /shop?in_stock=1` | товар із `stock=0` відсутній | ✅ OK |
| 7 | Сторінка товару | `GET /product/1` | `200`, фото, залишок, ♡ | ✅ `200` |
| 8 | Віддача фото | `GET /product/1/image` | `200 image/jpeg` | ✅ 13–16 КБ |
| 9 | Кешування фото | повтор із `If-None-Match` | `304 Not Modified` | ✅ `304` |
| 10 | Завантаження фото | `POST /admin/products/1/image` | фото в БД, картка оновилась | ✅ `has_image=1` |
| 11 | Некоректний файл | upload `evil.exe` | помилка, файл не збережено | ✅ повідомлення |
| 12 | Замовлення в межах складу | quantity = 2 | залишок 10 → 8 | ✅ 8 |
| 13 | Перевищення складу | quantity = 999 | відмова, залишок не змінено | ✅ повідомлення |
| 14 | Скасування замовлення | статус «Скасовано» | залишок повернуто | ✅ 8 → 10 |
| 15 | Обране | `POST /wishlist/toggle/1` | товар на `/wishlist`, лічильник | ✅ OK |
| 16 | Поля API | `GET /api/v1/products/1` | `stock`, `in_stock`, `has_image`, `image_url` | ✅ усі є |
| 17 | Нестача через API | `POST /api/v1/orders` qty 999 | `409 Conflict` | ✅ `409` |
| 18 | Кастомна 404 | `GET /product/99999` | `404`, сторінка помилки | ✅ `404` |
| 19 | Security-заголовки | `GET /` | `nosniff`, `SAMEORIGIN`, `Referrer-Policy` | ✅ є |
| 20 | Docker-образ | `docker compose build app` | образ збирається | ✅ успішно |
| 21 | Docker health | `GET :5055/health` у контейнері | `200 database: ok` | ✅ `200` |
| 22 | Lighthouse (каталог) | аудит `/shop` | доступність ≥ 90 | ✅ 100 / 100 / 100 |
| 23 | Заміна фото | upload нового JPG у редагуванні товару | нове фото видно одразу, URL містить `?v=` | ✅ перевірено |

---

## 4. Архітектура рішення

```mermaid
flowchart LR
    B["Браузер<br/>Tailwind UI"] --> F["Flask app.py"]

    subgraph App["Blueprint-и"]
        F --> S["shop.py<br/>каталог, товар,<br/>/product/id/image"]
        F --> A["admin.py<br/>CRUD + фото + склад"]
        F --> W["wishlist.py<br/>сесійне обране"]
        F --> V["api_v1 / api_v2"]
    end

    S --> M["models.py"]
    A --> M
    W --> M
    V --> M

    A --> I["services/images.py<br/>Pillow"]
    S --> C["services/catalog.py"]
    V --> SR["services/serializers.py"]
    M --> DB[("SQLite<br/>products, product_images,<br/>orders, order_items")]
```

**Ключові рішення:**

1. **Фото в SQLite (BLOB)** — один артефакт для backup, volume і тестів;
   для великого проєкту це замінюється на S3, але для навчального — оптимально.
2. **Сервісний шар** — валідація (`validation.py`), зображення (`images.py`),
   довідники (`catalog.py`), серіалізація (`serializers.py`) відокремлені від
   маршрутів і тестуються ізольовано.
3. **Один JOIN для ознаки фото** — каталог не робить N+1 запитів.
4. **Транзакційний склад** — перевірка та списання в одній транзакції;
   WAL дозволяє читачам не блокувати запис.
5. **Єдиний контракт API** — `product_to_dict()` використовується і v1, і v2.

---

## 5. Ключові фрагменти реалізованого коду

### 5.1. Безпечна обробка зображення

```python
def process_product_image(file_storage):
    raw = file_storage.read(MAX_UPLOAD_BYTES + 1)
    if not raw:
        raise ImageValidationError('Завантажений файл порожній.')
    if len(raw) > MAX_UPLOAD_BYTES:
        raise ImageValidationError('Зображення завелике: максимум 5 МБ.')

    try:
        with Image.open(BytesIO(raw)) as probe:
            probe.verify()          # відсіює пошкоджені/несправжні файли
    except (UnidentifiedImageError, OSError):
        raise ImageValidationError('Файл не є коректним зображенням.') from None

    with Image.open(BytesIO(raw)) as image:
        image = ImageOps.exif_transpose(image)
        image = _flatten_to_rgb(image)
        image.thumbnail((MAX_SIDE, MAX_SIDE), Image.LANCZOS)
        output = BytesIO()
        image.save(output, format='JPEG', quality=82, optimize=True)
        return output.getvalue(), 'image/jpeg', image.width, image.height
```

### 5.2. Транзакційне створення замовлення

```python
normalized_items = []
for item in items:
    product = db.execute(
        'SELECT id, name, price, stock FROM products WHERE id = ?;',
        (int(item['product_id']),)
    ).fetchone()
    if not product:
        raise ValueError(f'Товар #{item["product_id"]} не знайдено.')
    quantity = int(item['quantity'])
    if quantity > product['stock']:
        raise ValueError(
            f'Недостатньо товару «{product["name"]}» на складі '
            f'(доступно {product["stock"]} шт.).'
        )
    normalized_items.append({
        'product_id': product['id'],
        'quantity': quantity,
        'price': float(product['price']),   # ціна лише з БД
    })
```

Після вставки замовлення:

```python
cursor.execute(
    'UPDATE products SET stock = stock - ? WHERE id = ?;',
    (item['quantity'], item['product_id'])
)
```

### 5.3. Кешована віддача фото

```python
@shop_bp.route('/product/<int:product_id>/image')
def product_image(product_id):
    image = models.get_product_image(product_id)
    if not image:
        return Response(status=404)

    etag = hashlib.sha1(
        f'{image["product_id"]}:{image["updated_at"]}'.encode('utf-8')
    ).hexdigest()
    response = Response(image['data'], mimetype=image['mimetype'])
    response.set_etag(etag)
    response.headers['Cache-Control'] = 'public, max-age=604800, immutable'

    if request.if_none_match.contains_weak(etag):
        return Response(status=304)
    return response
```

### 5.4. Сортування каталогу без SQL-ін'єкцій

```python
PRODUCT_SORTS = {
    'newest': 'p.id DESC',
    'price_asc': 'p.price ASC, p.id DESC',
    'price_desc': 'p.price DESC, p.id DESC',
    'name_asc': 'p.name COLLATE NOCASE ASC',
    'stock_desc': 'p.stock DESC, p.id DESC',
}

query += ' ORDER BY ' + PRODUCT_SORTS.get(sort, PRODUCT_SORTS['newest']) + ';'
```

### 5.5. Серіалізація API

```python
def product_to_dict(row):
    data = dict(row)
    data['has_image'] = bool(data.get('has_image'))
    data['in_stock'] = int(data.get('stock') or 0) > 0
    updated_at = str(data.get('image_updated_at') or '')
    version = ''.join(ch for ch in updated_at if ch.isdigit()) or '0'
    data['image_url'] = (
        url_for('shop_bp.product_image', product_id=data['id'],
                v=version, _external=True)
        if data['has_image'] else None
    )
    return data
```

### 5.6. Версіонування URL фото (виправлення кешу)

```python
def product_image_url(product):
    """URL фото з версією, щоб заміна не застрягала в immutable-кеші."""
    data = dict(product)
    updated_at = str(data.get('image_updated_at') or '')
    version = ''.join(ch for ch in updated_at if ch.isdigit()) or '0'
    return url_for('shop_bp.product_image', product_id=data['id'], v=version)

app.jinja_env.globals['product_image_url'] = product_image_url
```

Час оновлення фото пишеться з точністю до мілісекунд
(`strftime('%Y-%m-%d %H:%M:%f', 'now')`), тому кожна заміна дає новий URL.
Це виправляє реальний баг: після завантаження нового фото картка показувала
старе зображення, бо браузер кешував `/product/<id>/image` на 7 днів.

---

## 6. Результати перевірки

### 6.1. Автоматичні тести

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

```text
125 passed in 5.02s
```

Розподіл: 30 unit-тестів валідації, 34 unit-тести розрахунків і пагінації,
31 integration-тест API (ЛР7, Частина 2) та **30 нових integration-тестів ЛР9**.

### 6.2. HTTP-перевірка

```text
GET /                          → 200
GET /shop?sort=price_asc       → 200
GET /shop?page=2               → 200
GET /product/1                 → 200
GET /product/1/image           → 200 image/jpeg (13–16 КБ)
GET /product/1/image (ETag)    → 304 Not Modified
GET /product/99999             → 404 (кастомна сторінка)
GET /api/v1/products/1         → 200 (stock, in_stock, has_image, image_url)
GET /admin/                    → 200
```

### 6.3. Склад і замовлення

```text
Замовлення quantity=2  → stock 10 → 8
Замовлення quantity=999 → відмова «Недостатньо товару…», stock без змін
Статус «Скасовано»      → stock 8 → 10 (повернення)
Повторна активація      → stock 10 → 8 (повторне списання)
```

### 6.4. Docker

```powershell
docker compose build app
docker run -d --name shop-lab09-check -p 5055:5000 -e SECRET_KEY=lab09-check outerwear-shop:latest
```

Образ збирається без помилок (multi-stage, `Pillow` встановлюється з
`requirements.txt`). Перевірка контейнера:

```text
GET :5055/health         → 200 {"status":"ok","database":"ok"}
GET :5055/              → 200
GET :5055/product/1/image → 200 image/jpeg
GET :5055/api/v1/products/1 → 200
```

SQLite разом із фото лежить у volume `shop-data` (`/app/data`), тому дані
переживають перезапуск контейнера.

### 6.5. Візуальна перевірка

Перевірено в браузері: головна (статистика, категорії, постери), каталог
(фільтри, сортування, пагінація, сердечка), сторінка товару (фото, залишок,
схожі товари), обране, адмінка (фото, акордеон редагування), сторінка 404.
Помилок у консолі немає.

### 6.6. Аудит Lighthouse (каталог)

| Категорія | Оцінка |
| :--- | :---: |
| Accessibility | **100** |
| Best Practices | **100** |
| SEO | **100** |

Під час аудиту виправлено контрастність службових підписів: `text-gray-400`
замінено на `text-gray-600` у картках, хлібних крихтах і фільтрах. Після
виправлення зауважень щодо контрасту немає.

### 6.7. Друга частина роботи

Публічне розгортання, CI/CD, моніторинг, Nginx-безпека, навантажувальні тести
та backup/restore drill виконуються напарником за інструкцією
`lab-reports/TODO_LAB09_FOR_TEAMMATE.md`. Контракти (Docker, `/health`,
env-змінні, API) уже готові, тому його зміни не потребують переписування
застосунку.

---

## 7. Висновки

У ході роботи проєкт доведено до стану готового продукту. Додано сім нових
функцій: фото товарів із безпечною обробкою та кешуванням, облік складу із
захистом від oversell, обране, сортування й пагінацію каталогу, іконки
категорій, редагування товарів і статистику складу в адмінці, нові поля та
коди відповіді REST API. Виправлено помилки ціноутворення (ціна більше не
береться від клієнта), неузгоджені статуси замовлень і некоректну 404-сторінку.

Продуктивність підсилено індексами, режимом WAL, пагінацією, ETag-кешуванням
і lazy-load зображень. Безпеку — перевіркою вмісту файлів, лімітами,
параметризованими запитами та security-заголовками. Якість підтверджено 125
автоматичним тестом і ручними сценаріями в браузері. Підготовлено повну
документацію, презентацію та інструкцію для другої частини, яка охоплює
публічний деплой, CI/CD, моніторинг і навантажувальне тестування.
