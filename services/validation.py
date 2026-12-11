"""Чисті функції валідації, розрахунку вартості та пагінації.

Логіку винесено з маршрутів ``routes/api_v1.py`` і ``routes/api_v2.py``,
щоб її можна було перевіряти unit-тестами без запуску Flask та бази даних.
Кожна функція або повертає результат, або список повідомлень про помилки.
"""
import math
import re

EMAIL_RE = re.compile(r'^[\w\.-]+@[\w\.-]+\.\w+$')

VALID_ORDER_STATUSES = ('Нове', 'В обробці', 'Відправлено', 'Доставлено', 'Скасовано')

MAX_PER_PAGE = 50


def _is_text(value, min_length=1):
    """Чи є значення рядком, що містить щонайменше ``min_length`` символів."""
    return isinstance(value, str) and len(value.strip()) >= min_length


def normalize_coupon_code(code):
    """Нормалізує промокод: прибирає пробіли та переводить у верхній регістр.

    Повертає ``None``, якщо код не є непорожнім рядком.
    """
    if not isinstance(code, str):
        return None
    normalized = code.strip().upper()
    return normalized or None


def validate_product_payload(data):
    """Валідує тіло запиту для створення/оновлення товару.

    Повертає кортеж ``(errors, cleaned)``:
    * ``errors`` — список повідомлень (порожній, якщо дані коректні);
    * ``cleaned`` — словник із нормалізованими полями або ``None``.
    """
    if not isinstance(data, dict):
        return ["Тіло запиту має бути JSON-об'єктом."], None

    errors = []
    name = data.get('name')
    category = data.get('category')
    price = data.get('price')
    description = data.get('description', '')
    stock = data.get('stock')

    if not _is_text(name):
        errors.append('Поле "name" обов\'язкове і має бути непорожнім рядком.')
    elif len(name.strip()) < 2:
        errors.append('Поле "name" має містити щонайменше 2 символи.')

    if not _is_text(category):
        errors.append('Поле "category" обов\'язкове і має бути непорожнім рядком.')

    price_value = None
    if price is None:
        errors.append('Поле "price" обов\'язкове.')
    else:
        try:
            price_value = float(price)
        except (TypeError, ValueError):
            errors.append('Поле "price" має бути коректним числом.')
        else:
            if price_value <= 0:
                errors.append('Поле "price" має бути додатним числом більше 0.')

    if errors:
        return errors, None

    stock_value = None
    if stock is not None:
        if isinstance(stock, bool) or not isinstance(stock, int):
            return ['Поле "stock" має бути цілим числом.'], None
        if stock < 0:
            return ['Поле "stock" не може бути від\'ємним.'], None
        stock_value = stock

    cleaned = {
        'name': name.strip(),
        'category': category.strip(),
        'price': price_value,
        'description': description.strip() if isinstance(description, str) else '',
    }
    if stock_value is not None:
        cleaned['stock'] = stock_value
    return [], cleaned


def validate_feedback_payload(data):
    """Валідує тіло запиту для створення відгуку.

    Повертає кортеж ``(errors, cleaned)``, як і ``validate_product_payload``.
    """
    if not isinstance(data, dict):
        return ["Тіло запиту має бути JSON-об'єктом."], None

    errors = []
    name = data.get('name')
    email = data.get('email')
    message = data.get('message')

    if not _is_text(name, 2):
        errors.append('Поле "name" має містити щонайменше 2 символи.')

    if not _is_text(email) or not EMAIL_RE.match(email.strip()):
        errors.append('Поле "email" має містити коректну адресу електронної пошти.')

    if not _is_text(message, 5):
        errors.append('Поле "message" має містити щонайменше 5 символів.')

    if errors:
        return errors, None

    cleaned = {
        'name': name.strip(),
        'email': email.strip(),
        'message': message.strip(),
    }
    return [], cleaned


def validate_order_payload(data):
    """Валідує тіло запиту для створення замовлення.

    Перевіряє контактні дані, наявність позицій та кожну позицію окремо.
    Повертає кортеж ``(errors, cleaned)``.
    """
    if not isinstance(data, dict):
        return ["Тіло запиту має бути JSON-об'єктом."], None

    errors = []
    name = data.get('name')
    phone = data.get('phone')
    address = data.get('address')
    items = data.get('items')

    if not _is_text(name, 2):
        errors.append('Поле "name" має містити щонайменше 2 символи.')
    if not _is_text(phone, 7):
        errors.append('Поле "phone" обов\'язкове (мінімум 7 символів).')
    if not _is_text(address, 5):
        errors.append('Поле "address" обов\'язкове (мінімум 5 символів).')

    cleaned_items = []
    if not isinstance(items, list) or len(items) == 0:
        errors.append('Список "items" має містити хоча б один товар.')
    else:
        for idx, item in enumerate(items, start=1):
            if not isinstance(item, dict):
                errors.append(f'Позиція #{idx} у списку items має бути об\'єктом.')
                continue

            errors_before = len(errors)
            product_id = item.get('product_id')
            quantity = item.get('quantity')
            price = item.get('price')

            if not isinstance(product_id, int) or isinstance(product_id, bool):
                errors.append(f'Позиція #{idx}: "product_id" має бути цілим числом.')
            if not isinstance(quantity, int) or isinstance(quantity, bool) or quantity <= 0:
                errors.append(f'Позиція #{idx}: "quantity" має бути додатним цілим числом.')
            if not isinstance(price, (int, float)) or isinstance(price, bool) or float(price) <= 0:
                errors.append(f'Позиція #{idx}: "price" має бути додатним числом.')

            if len(errors) == errors_before:
                cleaned_items.append({
                    'product_id': product_id,
                    'quantity': quantity,
                    'price': float(price),
                })

    if errors:
        return errors, None

    cleaned = {
        'name': name.strip(),
        'phone': phone.strip(),
        'address': address.strip(),
        'items': cleaned_items,
        'coupon_code': normalize_coupon_code(data.get('coupon_code')),
    }
    return [], cleaned


def calculate_order_totals(items, discount_percent=0):
    """Розраховує вартість замовлення з урахуванням відсоткової знижки.

    Повертає словник із сумою без знижки, розміром знижки та підсумком.
    Від'ємний або завеликий відсоток обмежується діапазоном 0..100.
    """
    raw_total = round(sum(float(item['price']) * int(item['quantity']) for item in items), 2)

    try:
        percent = float(discount_percent or 0)
    except (TypeError, ValueError):
        percent = 0.0
    percent = min(max(percent, 0.0), 100.0)

    discount_amount = round(raw_total * percent / 100.0, 2)
    total_price = max(0.0, round(raw_total - discount_amount, 2))

    return {
        'raw_total': raw_total,
        'discount_amount': discount_amount,
        'total_price': total_price,
    }


def parse_pagination(page_param='1', per_page_param='6', max_per_page=MAX_PER_PAGE):
    """Перевіряє та перетворює параметри пагінації у цілі числа.

    Піднімає ``ValueError`` з описом проблеми, якщо параметри некоректні.
    """
    try:
        page = int(page_param)
        per_page = int(per_page_param)
    except (TypeError, ValueError):
        raise ValueError('Параметри "page" та "per_page" мають бути цілими числами.')

    if page < 1:
        raise ValueError('Номер сторінки "page" має бути >= 1.')
    if per_page < 1 or per_page > max_per_page:
        raise ValueError(f'Параметр "per_page" має бути в діапазоні від 1 до {max_per_page}.')

    return page, per_page


def paginate(items, page, per_page):
    """Нарізає список на сторінку та повертає метадані пагінації.

    Результат відповідає конверту (envelope) API v2.
    """
    total_items = len(items)
    total_pages = max(1, math.ceil(total_items / per_page)) if total_items > 0 else 1

    start_idx = (page - 1) * per_page
    end_idx = start_idx + per_page

    return {
        'pagination': {
            'page': page,
            'per_page': per_page,
            'total_items': total_items,
            'total_pages': total_pages,
            'has_next': page < total_pages,
            'has_prev': page > 1,
        },
        'items': items[start_idx:end_idx],
    }
