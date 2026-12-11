# 🧪 Тестування застосунку (Лабораторна робота №7, оновлено в ЛР9)

Документ описує автоматизовані тести Flask-застосунку «Outerwear Shop»: модульні
(unit) та інтеграційні (integration) тести, тестові дані, граничні випадки й
покриття коду.

---

## 👥 Розподіл роботи (50% / 50%)

| Учасник | Частина | Що зроблено |
| :--- | :--- | :--- |
| **Олександр** | **50% (виконано)** | Винесення логіки валідації та розрахунків у `services/validation.py`, 64 unit-тести, налаштування `pytest.ini`, фікстури з тимчасовою тестовою БД, звіт про покриття, цей документ. |
| **Матвій** | **50% (виконано)** | 31 integration-тест API (`tests/test_integration_api.py`), повне покриття REST API (GET, POST, PUT, PATCH, DELETE), перевірка статус-кодів 200, 201, 204, 400, 404, CI/CD конфігурація GitHub Actions (`.github/workflows/tests.yml`), фінальне вимірювання покриття та генерація звіту. |

---

## 1. 🚀 Як запустити тести

```powershell
# 1. Встановити залежності (pytest, pytest-cov)
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# 2. Запустити всі тести
.\.venv\Scripts\python.exe -m pytest

# 3. Запустити лише unit-тести
.\.venv\Scripts\python.exe -m pytest -m unit

# 4. Запустити лише integration-тести (після частини Матвія)
.\.venv\Scripts\python.exe -m pytest -m integration

# 5. Перевірити покриття коду
.\.venv\Scripts\python.exe -m pytest --cov=services --cov=app --cov=routes --cov=models --cov-report=term-missing

# 6. Згенерувати HTML-звіт покриття
.\.venv\Scripts\python.exe -m pytest --cov=services --cov=app --cov=routes --cov=models --cov-report=html
```

Після команди №6 звіт відкривається у файлі `htmlcov/index.html`.

---

## 2. 📁 Структура тестів

```text
pytest.ini                      # testpaths, markers unit/integration, pythonpath
services/
└── validation.py               # чисті функції: валідація, розрахунок, пагінація
tests/
├── conftest.py                 # фікстури app/client з тимчасовою БД
├── test_unit_validation.py     # unit: валідація товарів, відгуків, замовлень
├── test_unit_calculations.py   # unit: сума замовлення, промокоди, пагінація
└── test_integration_api.py     # integration: API-ендпоінти (частина Матвія)
```

---

## 3. 🧠 Unit та integration: у чому різниця

| | **Unit-тести** | **Integration-тести** |
| :--- | :--- | :--- |
| Що перевіряють | Окрему функцію або невеликий модуль | Взаємодію компонентів: HTTP-маршрут → валідація → БД → JSON-відповідь |
| Залежності | Ізольовані: без Flask, без SQLite, без мережі | Реальні Flask `test_client` і тимчасова SQLite |
| Швидкість | Дуже швидкі (усі 64 тести — близько 0,2 с) | Повільніші (створення БД і запити) |
| Що показує | Чи правильно працює логіка сама по собі | Чи правильно зібрані маршрути, коди відповідей і формат JSON |
| Приклад у проєкті | `calculate_order_totals()` | `POST /api/v1/orders` → 201 + розрахована ціна |

---

## 4. ✅ Unit-тести (виконано, 64 тести)

Усі unit-тести не запускають Flask і не звертаються до бази даних: вони імпортують
чисті функції з `services/validation.py`. Логіку валідації винесено з маршрутів
`routes/api_v1.py` і `routes/api_v2.py` саме для того, щоб її можна було тестувати
окремо.

### 4.1 Валідація товару — `validate_product_payload()`

| Тест | Що перевіряє |
| :--- | :--- |
| `test_valid_payload_is_cleaned` | Коректні дані проходять; пробіли обрізаються, ціна `"2800.5"` стає числом `2800.5` |
| `test_invalid_payload_returns_error` (8 наборів) | Порожній об'єкт, порожня/коротка назва, порожня категорія, відсутня ціна, ціна `0`, `-10`, `"abc"` — повертають відповідні повідомлення |
| `test_non_dict_payload_is_rejected` | Тіло запиту не словник (наприклад, список) — помилка формату JSON |
| `test_empty_description_is_allowed` | Порожній опис допустимий і нормалізується у `''` |

### 4.2 Валідація відгуку — `validate_feedback_payload()`

| Тест | Що перевіряє |
| :--- | :--- |
| `test_valid_feedback_is_cleaned` | Ім'я, email і повідомлення обрізаються від пробілів |
| `test_invalid_email_is_rejected` (6 наборів) | Порожній email, `not-an-email`, `user@`, `@example.com`, `user@example`, email з пробілом — усі відхиляються |
| `test_short_name_and_message_are_rejected` | Ім'я з 1 символу та повідомлення з 2 символів дають дві помилки |
| `test_non_dict_payload_is_rejected` | Рядок замість JSON-об'єкта відхиляється |

### 4.3 Валідація замовлення — `validate_order_payload()`

| Тест | Що перевіряє |
| :--- | :--- |
| `test_valid_order_is_cleaned` | Контактні дані обрізаються, промокод `" sale10 "` стає `"SALE10"`, ціна позиції — числом |
| `test_missing_coupon_becomes_none` | Порожній промокод перетворюється на `None` |
| `test_invalid_contact_fields_are_rejected` (3 набори) | Занадто короткі ім'я, телефон, адреса |
| `test_empty_or_invalid_items_are_rejected` (3 набори) | `items` = `None`, `[]`, рядок |
| `test_item_must_be_object` | Позиція у вигляді рядка замість об'єкта |
| `test_invalid_item_fields_are_rejected` (4 набори) | `product_id` рядком, `quantity = 0`, `price = 0`, `price` рядком |
| `test_non_dict_payload_is_rejected` | Число замість JSON-об'єкта |

### 4.4 Розрахунок вартості — `calculate_order_totals()`

| Тест | Що перевіряє |
| :--- | :--- |
| `test_totals_without_discount` | `100×2 + 50.5×1 = 250.5`, знижка `0` |
| `test_totals_with_ten_percent_discount` | `3200` зі знижкою 10 % → знижка `320`, підсумок `2880` |
| `test_empty_items_give_zero` | Порожній кошик → усі суми `0` |
| `test_discount_percent_boundaries` (6 наборів) | `0`, `100`, `150`, `-20`, `None`, `"bad"`: відсоток обмежується діапазоном 0–100 |
| `test_result_is_rounded_to_kopecks` | `1999.99` зі знижкою 15 % → `300.0` і `1699.99` (округлення до копійок) |

### 4.5 Нормалізація промокоду — `normalize_coupon_code()`

| Тест | Що перевіряє |
| :--- | :--- |
| `test_normalize_coupon_code` (7 наборів) | `" sale10 "` → `"SALE10"`, `"Warm20"` → `"WARM20"`; порожній рядок, пробіли, `None`, число → `None` |

### 4.6 Пагінація — `parse_pagination()` і `paginate()`

| Тест | Що перевіряє |
| :--- | :--- |
| `test_defaults` | За замовчуванням `page=1`, `per_page=6` |
| `test_custom_values` | `page=3`, `per_page=10` коректно перетворюються на числа |
| `test_invalid_pagination_is_rejected` (6 наборів) | `page=0`, `page=-5`, `page=abc`, `per_page=0`, `per_page=51`, `per_page=abc` → `ValueError` |
| `test_first_page` | 10 елементів, 3 на сторінку: перша сторінка `[1, 2, 3]`, `total_pages=4`, `has_next=True` |
| `test_last_page` | Остання сторінка містить 1 елемент, `has_next=False` |
| `test_page_out_of_range_returns_empty_list` | Сторінка за межами діапазону → порожній список, `has_prev=True` |
| `test_empty_list` | Порожній список → `total_pages=1`, `total_items=0` |
| `test_exact_multiple_has_no_extra_page` | 6 елементів по 3 → рівно 2 сторінки, зайвої немає |

---

## 5. 🧩 Схема AAA (Arrange – Act – Assert)

Кожен тест побудований за трьома кроками. Приклад із
`tests/test_unit_calculations.py`:

```python
def test_totals_with_ten_percent_discount(self):
    # Arrange — готуємо вхідні дані
    items = [{'price': 3200.0, 'quantity': 1}]

    # Act — викликаємо функцію, яку тестуємо
    totals = calculate_order_totals(items, discount_percent=10)

    # Assert — перевіряємо очікуваний результат
    assert totals['discount_amount'] == 320.0
    assert totals['total_price'] == 2880.0
```

---

## 6. 🔍 Перевірені граничні випадки

- **Порожні рядки та пробіли:** назва `"   "`, email `""`, промокод `"   "`.
- **Нуль і від'ємні значення:** ціна `0` і `-10`, кількість `0`, знижка `-20 %`.
- **Завеликі значення:** знижка `150 %` обмежується 100 %, `per_page=51` відхиляється.
- **Неправильні типи:** ціна `"abc"`, `product_id` рядком, `items` не список,
  тіло запиту не словник.
- **Межі пагінації:** перша сторінка, остання сторінка, сторінка за межами,
  порожній список, точний кратний поділ.
- **Округлення:** сума `1999.99` зі знижкою 15 % округлюється до копійок.
- **Регістр промокоду:** `sale10`, `Sale10`, `SALE10` — усі нормалізуються до `SALE10`.

---

## 7. 📊 Покриття коду (pytest-cov)

Команда:

```powershell
.\.venv\Scripts\python.exe -m pytest --cov=services --cov-report=term-missing --cov-report=html:htmlcov
```

Результат для сервісного шару (частина Олександра):

```text
=============================== tests coverage ================================
_______________ coverage: platform win32, python 3.14.7-final-0 _______________

Name                     Stmts   Miss  Cover   Missing
------------------------------------------------------
services\__init__.py         0      0   100%
services\validation.py     120      0   100%
------------------------------------------------------
TOTAL                      120      0   100%
Coverage HTML written to dir htmlcov
```

**64 passed** — усі unit-тести проходять, сервісний шар покритий на 100 %.
Фінальний звіт покриття всього застосунку (`app.py`, `routes/`, `models.py`)
генерується після додавання integration-тестів і додається Матвієм у розділ 8.

---

## 8. 🔗 Integration-тести API (виконано Матвієм — 31 тест)

Розділ реалізовано в рамках другої частини лабораторної роботи. Написано **31 інтеграційний тест** у файлі `tests/test_integration_api.py`. Тести позначені маркером `pytestmark = pytest.mark.integration` та перевіряють роботу REST API наскрізно через фікстуру `client` (Flask `test_client` з окремою ізольованою SQLite-базою даних для кожного тесту).

### 8.1. Таблиця integration-тестів

| № | Метод і URL | Тест | Сценарій | Очікуваний код |
| :---: | :--- | :--- | :--- | :---: |
| 1 | `GET /api/v1/products` | `test_get_products_returns_seeded_list` | Отримання списку з 20 товарів, наявність полів `id`, `name`, `price`, `category` | `200` |
| 2 | `GET /api/v1/products?category=...` | `test_get_products_with_filter` | Фільтрація каталогу за категорією «Куртки» | `200` |
| 3 | `GET /api/v1/products/1` | `test_get_product_by_id_success` | Отримання конкретного товару за ідентифікатором | `200` |
| 4 | `GET /api/v1/products/99999` | `test_get_product_not_found` | Запит неіснуючого товару (повідомлення про помилку) | `404` |
| 5 | `POST /api/v1/products` | `test_create_product_success` | Створення нового товару з валідними даними | `201` |
| 6 | `POST /api/v1/products` | `test_create_product_validation_error` | Некоректні дані (порожня назва, від'ємна ціна) | `400` |
| 7 | `PUT /api/v1/products/1` | `test_update_product_success` | Повне оновлення даних товару | `200` |
| 8 | `PUT /api/v1/products/99999` | `test_update_product_not_found` | Спроба оновлення неіснуючого товару | `404` |
| 9 | `DELETE /api/v1/products/<id>` | `test_delete_product_success` | Видалення товару та перевірка його відсутності (204 -> 404) | `204` |
| 10 | `DELETE /api/v1/products/99999` | `test_delete_product_not_found` | Видалення неіснуючого товару | `404` |
| 11 | `GET /api/v1/feedbacks` | `test_get_feedbacks_list` | Отримання списку відгуків клієнтів | `200` |
| 12 | `POST /api/v1/feedbacks` | `test_create_feedback_success` | Додавання нового відгуку | `201` |
| 13 | `POST /api/v1/feedbacks` | `test_create_feedback_invalid_email` | Відхилення відгуку з невалідним email | `400` |
| 14 | `GET /api/v1/orders` | `test_get_orders_list` | Отримання списку замовлень магазину | `200` |
| 15 | `GET /api/v1/orders/1` | `test_get_order_by_id_success` | Отримання деталей замовлення з переліком позицій | `200` |
| 16 | `GET /api/v1/orders/99999` | `test_get_order_not_found` | Запит неіснуючого замовлення | `404` |
| 17 | `POST /api/v1/orders` | `test_create_order_with_coupon` | Оформлення замовлення із застосуванням промокоду `SALE10` | `201` |
| 18 | `POST /api/v1/orders` | `test_create_order_validation_error` | Валідація замовлення з порожнім кошиком | `400` |
| 19 | `PATCH /api/v1/orders/1/status` | `test_patch_order_status_success` | Оновлення статусу замовлення на «Відправлено» | `200` |
| 20 | `PATCH /api/v1/orders/1/status` | `test_patch_order_status_invalid` | Спроба встановлення неприпустимого статусу | `400` |
| 21 | `PATCH /api/v1/orders/99999/status` | `test_patch_order_status_not_found` | Оновлення статусу неіснуючого замовлення | `404` |
| 22 | `DELETE /api/v1/orders/1` | `test_delete_order_success` | Видалення замовлення (204 No Content -> наступний 404) | `204` |
| 23 | `DELETE /api/v1/orders/99999` | `test_delete_order_not_found` | Спроба видалення неіснуючого замовлення | `404` |
| 24 | `GET /api/v1/coupons` | `test_get_coupons_list` | Отримання списку 4 активних промокодів | `200` |
| 25 | `POST /api/v1/coupons/validate` | `test_validate_coupon_case_insensitive` | Перевірка купона в нижньому регістрі (`sale10` -> `SALE10`) | `200` |
| 30 | `POST /api/v1/coupons/validate` | `test_validate_coupon_invalid` | Перевірка недійсного промокоду (`valid: false`) | `200` |
| 27 | `POST /api/v1/coupons/validate` | `test_validate_coupon_missing_code` | Запит валідації без передачі коду купона | `400` |
| 28 | `GET /api/v1/customers` | `test_get_customers_list` | Отримання списку клієнтів | `200` |
| 29 | `GET /api/v2/products` | `test_api_v2_products_pagination` | Перевірка envelope-структури пагінації v2 (`page=1&per_page=4`) | `200` |
| 30 | `GET /api/v2/products` | `test_api_v2_invalid_page` | Відхилення некоректного номера сторінки (`page=0`) | `400` |
| 31 | `GET /api/v2/orders/stats` | `test_api_v2_orders_stats` | Агрегована статистика: виторг, кількість замовлень, розподіл статусів | `200` |

### 8.2. Приклад integration-тесту за схемою AAA

```python
def test_create_order_with_coupon(client):
    # Arrange — готуємо вхідне тіло замовлення із промокодом
    payload = {
        'name': 'Матвій Мазурик',
        'phone': '+380509998877',
        'address': 'м. Київ, вул. Хрещатик, 1',
        'coupon_code': 'SALE10',
        'items': [{'product_id': 1, 'quantity': 1, 'price': 3200.0}],
    }

    # Act — відправляємо POST-запит через тестовий клієнт Flask
    response = client.post('/api/v1/orders', json=payload)

    # Assert — перевіряємо статус створення та правильність фінансових розрахунків
    assert response.status_code == 201
    data = response.get_json()
    assert data['customer_name'] == payload['name']
    assert data['total_price'] == 2880.0
    assert data['discount_amount'] == 320.0
    assert data['coupon_code'] == 'SALE10'
    assert len(data['items']) == 1
```

### 8.3. Результати повного прогону тестів

Команда:
```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

Результат:
```text
============================= test session starts =============================
platform win32 -- Python 3.14.0, pytest-9.2.0, pluggy-1.7.0
rootdir: C:\Users\sasko\Downloads\lab8-main
configfile: pytest.ini
testpaths: tests
collected 125 items

tests/test_integration_api.py ...............................            [ 24%]
tests/test_lab09_features.py ..............................              [ 48%]
tests/test_unit_calculations.py ..............................           [ 72%]
tests/test_unit_validation.py ..................................         [100%]

============================ 125 passed in 5.02s ==============================
```

> 🆕 **ЛР9:** додано 30 integration-тестів у `tests/test_lab09_features.py` —
> фото товарів (завантаження, валідація, версіонування URL), облік складу,
> обране, сортування/пагінація каталогу, нові поля API, кастомна 404 та
> security-заголовки.

### 8.4. Фінальний звіт покриття коду (Full Application Coverage)

Команда:
```powershell
.\.venv\Scripts\python.exe -m pytest --cov=app --cov=routes --cov=models --cov=services --cov-report=term-missing --cov-report=html:htmlcov
```

Консольний вивід покриття (ЛР9):
```text
Name                      Stmts   Miss  Cover   Missing
-------------------------------------------------------
app.py                      124     37    70%   20, 44, 128-131, 136, 141-143, 147-149, 180, 190-200, 210, 215-222, 228-233, 240
models.py                   248     40    84%   76, 176-178, 261-263, 362-363, 394-397, 405-411, 414-416, 439, 443-444, 446, 461, 467, 541, 545, 565, 588-590, 599, 610-616, 620-622
routes\__init__.py            0      0   100%
routes\admin.py             194    105    46%   22, 24, 29-31, 36-38, 45-46, 52-53, 59-71, 89-90, 95-97, 116-117, 126, 135-136, 140-141, 149, 151, 161-162, 178-180, 185-187, 193-194, 199-210, 215-217, 227-235, 247-252, 263-279, 285-287, 294-295, 301-319, 325-327
routes\api_v1.py            151     12    92%   17, 88, 90, 168, 246, 254, 375, 460, 466, 563, 637-638
routes\api_v2.py             62     24    61%   10, 105, 107, 109, 215-246
routes\feedback.py           16     11    31%   8-22
routes\shop.py               95     26    73%   19, 30, 35-36, 48-49, 92-93, 102-103, 107-108, 113-117, 147-151, 156-160
routes\wishlist.py           48      4    92%   17, 22-23, 43
services\__init__.py          0      0   100%
services\catalog.py          16      2    88%   62-63
services\images.py           84     12    86%   30-33, 49, 51, 68, 73, 78, 94-97
services\serializers.py      13      1    92%   12, 17
services\validation.py      130      2    98%   76, 78
-------------------------------------------------------
TOTAL                      1181    276    77%
```

Покриття зросло з 69 % (ЛР7) до **77 %** завдяки integration-тестам нових
маршрутів (`shop.py` 22 % → 73 %, додано `wishlist.py` 92 %, `images.py` 86 %).
Адмінські та службові гілки (`flash`, службові повідомлення) покриваються
ручними сценаріями, наведеними у звіті ЛР9.

![Звіт про покриття](docs/coverage-report.png)

### 8.5. Неперервна інтеграція (CI/CD GitHub Actions)

Для проєкту налаштовано автоматичний запуск тестів на кожному пуші в гілку `main` або Pull Request у файлі `.github/workflows/tests.yml`. Пайплайн розгортає середовище Ubuntu, встановлює залежності Python та виконує `pytest` з перевіркою покриття.
