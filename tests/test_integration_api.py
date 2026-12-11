"""Integration-тести REST API з тимчасовою тестовою базою даних.

Частина 2 лабораторної роботи №7 (Матвій).
Кожен тест перевіряє повний цикл виконання HTTP-запиту через Flask test_client:
маршрутизація -> валідація -> робота з SQLite -> формування JSON-відповіді.
Усі тести ізольовані завдяки фікстурам conftest.py і не зачіпають робочу базу.
"""
import pytest

pytestmark = pytest.mark.integration


# ============================================================================
# 1. ТОВАРИ (PRODUCTS API /api/v1/products)
# ============================================================================

def test_get_products_returns_seeded_list(client):
    """GET /api/v1/products повертає початковий список з 20 товарів."""
    # Act
    response = client.get('/api/v1/products')

    # Assert
    assert response.status_code == 200
    data = response.get_json()
    assert isinstance(data, list)
    assert len(data) == 20
    first = data[0]
    assert 'id' in first
    assert 'name' in first
    assert 'price' in first
    assert 'category' in first


def test_get_products_with_filter(client):
    """GET /api/v1/products з фільтром за категорією повертає лише відповідні товари."""
    # Act
    response = client.get('/api/v1/products?category=Куртки')

    # Assert
    assert response.status_code == 200
    data = response.get_json()
    assert len(data) > 0
    assert all(p['category'] == 'Куртки' for p in data)


def test_get_product_by_id_success(client):
    """GET /api/v1/products/<id> успішно повертає конкретний товар."""
    # Act
    response = client.get('/api/v1/products/1')

    # Assert
    assert response.status_code == 200
    data = response.get_json()
    assert data['id'] == 1
    assert data['name'] == 'Зимова куртка-пуховик'
    assert data['price'] == 3200.0


def test_get_product_not_found(client):
    """GET /api/v1/products/99999 повертає 404 Not Found."""
    # Arrange
    missing_id = 99999

    # Act
    response = client.get(f'/api/v1/products/{missing_id}')

    # Assert
    assert response.status_code == 404
    data = response.get_json()
    assert data['status'] == 404
    assert 'error' in data


def test_create_product_success(client):
    """POST /api/v1/products успішно створює новий товар і повертає 201."""
    # Arrange
    payload = {
        'name': 'Стьобане зимове пальто',
        'category': 'Пальта',
        'price': 4500.0,
        'description': 'Елегантне тепле пальто для холодних днів.',
    }

    # Act
    response = client.post('/api/v1/products', json=payload)

    # Assert
    assert response.status_code == 201
    data = response.get_json()
    assert 'id' in data
    assert data['name'] == payload['name']
    assert data['price'] == payload['price']
    assert data['category'] == payload['category']


def test_create_product_validation_error(client):
    """POST /api/v1/products з некоректними даними повертає 400 Bad Request."""
    # Arrange
    invalid_payload = {
        'name': '',
        'category': '',
        'price': -100.0,
    }

    # Act
    response = client.post('/api/v1/products', json=invalid_payload)

    # Assert
    assert response.status_code == 400
    data = response.get_json()
    assert data['status'] == 400
    assert 'details' in data
    assert len(data['details']) >= 2


def test_update_product_success(client):
    """PUT /api/v1/products/1 успішно оновлює товар і повертає 200."""
    # Arrange
    update_payload = {
        'name': 'Оновлений пуховик Преміум',
        'category': 'Куртки',
        'price': 3999.0,
        'description': 'Оновлений опис товару.',
    }

    # Act
    response = client.put('/api/v1/products/1', json=update_payload)

    # Assert
    assert response.status_code == 200
    data = response.get_json()
    assert data['id'] == 1
    assert data['name'] == update_payload['name']
    assert data['price'] == update_payload['price']


def test_update_product_not_found(client):
    """PUT /api/v1/products/99999 повертає 404 для неіснуючого товару."""
    # Arrange
    update_payload = {
        'name': 'Товар-фантом',
        'category': 'Куртки',
        'price': 1000.0,
    }

    # Act
    response = client.put('/api/v1/products/99999', json=update_payload)

    # Assert
    assert response.status_code == 404
    data = response.get_json()
    assert data['status'] == 404


def test_delete_product_success(client):
    """DELETE /api/v1/products/<id> повертає 204 і видаляє товар з БД."""
    # Arrange: створюємо товар для видалення
    create_res = client.post('/api/v1/products', json={
        'name': 'Тимчасовий товар',
        'category': 'Жилети',
        'price': 999.0,
        'description': 'Для тесту видалення',
    })
    created_id = create_res.get_json()['id']

    # Act
    delete_res = client.delete(f'/api/v1/products/{created_id}')

    # Assert
    assert delete_res.status_code == 204
    # Повторний GET має повернути 404
    get_res = client.get(f'/api/v1/products/{created_id}')
    assert get_res.status_code == 404


def test_delete_product_not_found(client):
    """DELETE /api/v1/products/99999 повертає 404."""
    # Act
    response = client.delete('/api/v1/products/99999')

    # Assert
    assert response.status_code == 404
    assert response.get_json()['status'] == 404


# ============================================================================
# 2. ВІДГУКИ (FEEDBACKS API /api/v1/feedbacks)
# ============================================================================

def test_get_feedbacks_list(client):
    """GET /api/v1/feedbacks повертає список відгуків."""
    # Act
    response = client.get('/api/v1/feedbacks')

    # Assert
    assert response.status_code == 200
    data = response.get_json()
    assert isinstance(data, list)
    assert len(data) >= 1
    assert 'name' in data[0]
    assert 'email' in data[0]
    assert 'message' in data[0]


def test_create_feedback_success(client):
    """POST /api/v1/feedbacks успішно додає новий відгук (201 Created)."""
    # Arrange
    payload = {
        'name': 'Олена Петренко',
        'email': 'olena@example.com',
        'message': 'Дуже задоволена якістю куртки, дякую!',
    }

    # Act
    response = client.post('/api/v1/feedbacks', json=payload)

    # Assert
    assert response.status_code == 201
    data = response.get_json()
    assert 'id' in data
    assert data['name'] == payload['name']
    assert data['email'] == payload['email']


def test_create_feedback_invalid_email(client):
    """POST /api/v1/feedbacks з некоректним email повертає 400 Bad Request."""
    # Arrange
    payload = {
        'name': 'Тестовий Користувач',
        'email': 'not-an-email',
        'message': 'Тестове повідомлення довжиною більше трьох символів.',
    }

    # Act
    response = client.post('/api/v1/feedbacks', json=payload)

    # Assert
    assert response.status_code == 400
    data = response.get_json()
    assert data['status'] == 400
    assert 'details' in data
    assert any('email' in err.lower() for err in data['details'])


# ============================================================================
# 3. ЗАМОВЛЕННЯ (ORDERS API /api/v1/orders)
# ============================================================================

def test_get_orders_list(client):
    """GET /api/v1/orders повертає список замовлень із початковими даними."""
    # Act
    response = client.get('/api/v1/orders')

    # Assert
    assert response.status_code == 200
    data = response.get_json()
    assert isinstance(data, list)
    assert len(data) >= 2


def test_get_order_by_id_success(client):
    """GET /api/v1/orders/1 успішно повертає деталі замовлення #1."""
    # Act
    response = client.get('/api/v1/orders/1')

    # Assert
    assert response.status_code == 200
    data = response.get_json()
    assert data['id'] == 1
    assert data['total_price'] == 3200.0
    assert 'customer_name' in data
    assert 'items' in data
    assert len(data['items']) >= 1


def test_get_order_not_found(client):
    """GET /api/v1/orders/99999 повертає 404 Not Found."""
    # Arrange
    missing_id = 99999

    # Act
    response = client.get(f'/api/v1/orders/{missing_id}')

    # Assert
    assert response.status_code == 404
    data = response.get_json()
    assert data['status'] == 404
    assert 'error' in data


def test_create_order_with_coupon(client):
    """POST /api/v1/orders створює замовлення із застосуванням купона SALE10."""
    # Arrange
    payload = {
        'name': 'Матвій Мазурик',
        'phone': '+380509998877',
        'address': 'м. Київ, вул. Хрещатик, 1',
        'coupon_code': 'SALE10',
        'items': [{'product_id': 1, 'quantity': 1, 'price': 3200.0}],
    }

    # Act
    response = client.post('/api/v1/orders', json=payload)

    # Assert
    assert response.status_code == 201
    data = response.get_json()
    assert data['customer_name'] == payload['name']
    assert data['total_price'] == 2880.0
    assert data['discount_amount'] == 320.0
    assert data['coupon_code'] == 'SALE10'
    assert len(data['items']) == 1


def test_create_order_validation_error(client):
    """POST /api/v1/orders з некоректними даними (порожній кошик) повертає 400."""
    # Arrange
    payload = {
        'name': 'Тест',
        'phone': '123',
        'address': 'А',
        'items': [],
    }

    # Act
    response = client.post('/api/v1/orders', json=payload)

    # Assert
    assert response.status_code == 400
    data = response.get_json()
    assert data['status'] == 400
    assert 'details' in data


def test_patch_order_status_success(client):
    """PATCH /api/v1/orders/1/status успішно оновлює статус замовлення."""
    # Arrange
    payload = {'status': 'Відправлено'}

    # Act
    response = client.patch('/api/v1/orders/1/status', json=payload)

    # Assert
    assert response.status_code == 200
    data = response.get_json()
    assert data['id'] == 1
    assert data['status'] == 'Відправлено'

    # Перевіряємо в базі через GET
    check = client.get('/api/v1/orders/1').get_json()
    assert check['status'] == 'Відправлено'


def test_patch_order_status_invalid(client):
    """PATCH /api/v1/orders/1/status з невідомим статусом повертає 400."""
    # Arrange
    payload = {'status': 'НевідомийСтатус'}

    # Act
    response = client.patch('/api/v1/orders/1/status', json=payload)

    # Assert
    assert response.status_code == 400
    assert response.get_json()['status'] == 400


def test_patch_order_status_not_found(client):
    """PATCH /api/v1/orders/99999/status для неіснуючого замовлення повертає 404."""
    # Act
    response = client.patch('/api/v1/orders/99999/status', json={'status': 'Відправлено'})

    # Assert
    assert response.status_code == 404
    assert response.get_json()['status'] == 404


def test_delete_order_success(client):
    """DELETE /api/v1/orders/1 видаляє замовлення (204 No Content)."""
    # Act
    delete_res = client.delete('/api/v1/orders/1')

    # Assert
    assert delete_res.status_code == 204
    get_res = client.get('/api/v1/orders/1')
    assert get_res.status_code == 404


def test_delete_order_not_found(client):
    """DELETE /api/v1/orders/99999 повертає 404."""
    # Act
    response = client.delete('/api/v1/orders/99999')

    # Assert
    assert response.status_code == 404
    assert response.get_json()['status'] == 404


# ============================================================================
# 4. ПРОМОКОДИ ТА КЛІЄНТИ (COUPONS & CUSTOMERS API)
# ============================================================================

def test_get_coupons_list(client):
    """GET /api/v1/coupons повертає список з 4 активних купонів."""
    # Act
    response = client.get('/api/v1/coupons')

    # Assert
    assert response.status_code == 200
    data = response.get_json()
    assert isinstance(data, list)
    assert len(data) == 4
    codes = [c['code'] for c in data]
    assert 'SALE10' in codes
    assert 'WARM20' in codes


def test_validate_coupon_case_insensitive(client):
    """POST /api/v1/coupons/validate приймає промокод у будь-якому регістрі."""
    # Arrange
    payload = {'code': 'sale10'}

    # Act
    response = client.post('/api/v1/coupons/validate', json=payload)

    # Assert
    assert response.status_code == 200
    data = response.get_json()
    assert data['valid'] is True
    assert data['code'] == 'SALE10'
    assert data['discount_percent'] == 10


def test_validate_coupon_invalid(client):
    """POST /api/v1/coupons/validate повертає valid=False для неіснуючого купона."""
    # Arrange
    payload = {'code': 'NOTREAL99'}

    # Act
    response = client.post('/api/v1/coupons/validate', json=payload)

    # Assert
    assert response.status_code == 200
    data = response.get_json()
    assert data['valid'] is False


def test_validate_coupon_missing_code(client):
    """POST /api/v1/coupons/validate без коду повертає 400 Bad Request."""
    # Act
    response = client.post('/api/v1/coupons/validate', json={})

    # Assert
    assert response.status_code == 400
    assert response.get_json()['status'] == 400


def test_get_customers_list(client):
    """GET /api/v1/customers повертає початковий список з 3 клієнтів."""
    # Act
    response = client.get('/api/v1/customers')

    # Assert
    assert response.status_code == 200
    data = response.get_json()
    assert isinstance(data, list)
    assert len(data) == 3


# ============================================================================
# 5. РОЗШИРЕНЕ API v2 (PAGINATION & STATS)
# ============================================================================

def test_api_v2_products_pagination(client):
    """GET /api/v2/products з параметрами page=1&per_page=4 повертає обгортку."""
    # Act
    response = client.get('/api/v2/products?page=1&per_page=4')

    # Assert
    assert response.status_code == 200
    data = response.get_json()
    assert data['version'] == 'v2'
    assert len(data['items']) == 4
    pagination = data['pagination']
    assert pagination['page'] == 1
    assert pagination['per_page'] == 4
    assert pagination['total_items'] == 20
    assert pagination['total_pages'] == 5
    assert pagination['has_next'] is True


def test_api_v2_invalid_page(client):
    """GET /api/v2/products?page=0 повертає 400 Bad Request."""
    # Act
    response = client.get('/api/v2/products?page=0')

    # Assert
    assert response.status_code == 400
    data = response.get_json()
    assert data['status'] == 400
    assert 'error' in data


def test_api_v2_orders_stats(client):
    """GET /api/v2/orders/stats повертає агреговану статистику замовлень."""
    # Act
    response = client.get('/api/v2/orders/stats')

    # Assert
    assert response.status_code == 200
    data = response.get_json()
    assert data['version'] == 'v2'
    assert data['total_orders'] == 2
    assert data['total_revenue'] > 0
    assert 'by_status' in data
    assert isinstance(data['by_status'], dict)
