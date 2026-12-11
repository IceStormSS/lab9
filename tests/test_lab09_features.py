"""Тести функціональності Лабораторної роботи №9 (Частина 1).

Покривають: обробку та віддачу зображень, склад, обране, сортування й
пагінацію каталогу, редагування товарів в адмінці та нові поля REST API.
"""
from io import BytesIO

import pytest
from PIL import Image
from werkzeug.datastructures import FileStorage

import models
from services.images import (
    ImageValidationError,
    generate_demo_image,
    process_product_image,
)

pytestmark = pytest.mark.integration


def _image_bytes(size=(800, 600), color=(30, 90, 160), fmt='PNG'):
    buffer = BytesIO()
    Image.new('RGB', size, color).save(buffer, format=fmt)
    buffer.seek(0)
    return buffer


def _post_image(client, product_id, size=(800, 600), color=(30, 90, 160), filename='photo.png'):
    return client.post(
        f'/admin/products/{product_id}/image',
        data={'image': (_image_bytes(size, color), filename)},
        content_type='multipart/form-data',
        follow_redirects=True,
    )


# ============================================================================
# 1. ОБРОБКА ЗОБРАЖЕНЬ (services/images.py)
# ============================================================================

@pytest.mark.unit
def test_generate_demo_image_returns_valid_jpeg():
    data, width, height = generate_demo_image(1, 'Куртки')

    assert data[:2] == b'\xff\xd8'  # JPEG SOI
    assert (width, height) == (640, 480)
    assert len(data) > 2000


@pytest.mark.unit
def test_process_image_reduces_large_photo():
    storage = FileStorage(_image_bytes((2400, 1600)), filename='big.png')

    data, mimetype, width, height = process_product_image(storage)

    assert mimetype == 'image/jpeg'
    assert max(width, height) <= 1200
    assert data[:2] == b'\xff\xd8'


@pytest.mark.unit
def test_process_image_rejects_non_image():
    storage = FileStorage(BytesIO(b'this is definitely not an image'), filename='fake.png')

    with pytest.raises(ImageValidationError):
        process_product_image(storage)


@pytest.mark.unit
def test_process_image_rejects_missing_file():
    with pytest.raises(ImageValidationError):
        process_product_image(None)


# ============================================================================
# 2. ЗОБРАЖЕННЯ ТОВАРІВ: АДМІНКА ТА ВІДДАЧА
# ============================================================================

def test_admin_upload_then_image_endpoint_returns_cached_jpeg(client):
    response = _post_image(client, 1)
    assert response.status_code == 200

    image = client.get('/product/1/image')
    assert image.status_code == 200
    assert image.mimetype == 'image/jpeg'
    assert image.headers['Cache-Control'].startswith('public')

    etag = image.headers['ETag']
    cached = client.get('/product/1/image', headers={'If-None-Match': etag})
    assert cached.status_code == 304


def test_image_endpoint_returns_404_for_product_without_image(client):
    response = client.get('/product/2/image')
    assert response.status_code == 404


def test_admin_add_product_with_image(app, client):
    response = client.post(
        '/admin/products/add',
        data={
            'name': 'Тестова куртка з фото',
            'category': 'Куртки',
            'price': '1234.50',
            'stock': '4',
            'description': 'Опис тестового товару',
            'image': (_image_bytes(), 'new.png'),
        },
        content_type='multipart/form-data',
        follow_redirects=True,
    )
    assert response.status_code == 200

    with app.app_context():
        product = models.get_all_products(search='Тестова куртка з фото')[0]
        assert product['stock'] == 4
        assert product['has_image'] == 1
        assert models.get_product_image(product['id']) is not None


def test_admin_edit_updates_product_and_stock(app, client):
    response = client.post(
        '/admin/products/1/edit',
        data={
            'name': 'Пуховик Оновлений',
            'category': 'Куртки',
            'price': '4100',
            'stock': '2',
            'description': 'Новий опис',
        },
        content_type='multipart/form-data',
        follow_redirects=True,
    )
    assert response.status_code == 200

    with app.app_context():
        product = models.get_product_by_id(1)
        assert product['name'] == 'Пуховик Оновлений'
        assert product['stock'] == 2
        assert product['price'] == 4100.0


def test_admin_rejects_wrong_image_type(client):
    response = client.post(
        '/admin/products/1/image',
        data={'image': (BytesIO(b'not-an-image'), 'evil.exe')},
        content_type='multipart/form-data',
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert 'не є коректним зображенням' in response.get_data(as_text=True).lower()


def test_admin_accepts_real_jpeg(app, client):
    response = client.post(
        '/admin/products/1/image',
        data={'image': (_image_bytes((900, 700), color=(90, 40, 20), fmt='JPEG'), 'photo.jpg')},
        content_type='multipart/form-data',
        follow_redirects=True,
    )
    assert 'Зображення товару оновлено' in response.get_data(as_text=True)

    with app.app_context():
        image = models.get_product_image(1)
        assert image is not None
        assert image['data'][:2] == b'\xff\xd8'


def test_admin_rejects_too_large_photo(client):
    big = BytesIO(b'\xff\xd8' + b'0' * (5 * 1024 * 1024))
    response = client.post(
        '/admin/products/1/image',
        data={'image': (big, 'huge.jpg')},
        content_type='multipart/form-data',
        follow_redirects=True,
    )
    assert 'завелике' in response.get_data(as_text=True).lower()


def test_replacing_photo_changes_cache_version(app, client):
    _post_image(client, 1, color=(200, 30, 30))
    with app.app_context():
        first = models.get_product_by_id(1)['image_updated_at']

    _post_image(client, 1, color=(30, 30, 200))
    with app.app_context():
        second = models.get_product_by_id(1)['image_updated_at']

    assert first != second

    page = client.get('/product/1').get_data(as_text=True)
    version = ''.join(ch for ch in str(second) if ch.isdigit())
    assert f'v={version}' in page


def test_api_image_url_is_versioned(client):
    _post_image(client, 1)
    data = client.get('/api/v1/products/1').get_json()
    assert 'v=' in data['image_url']


# ============================================================================
# 3. СКЛАД: СПИСАННЯ, ВІДМОВА, ПОВЕРНЕННЯ
# ============================================================================

def test_order_decrements_stock(app, client):
    response = client.post(
        '/product/1/order',
        data={
            'customer_name': 'Іван Тестовий',
            'customer_phone': '+380991112233',
            'customer_address': 'м. Київ, вул. Тестова, 1',
            'quantity': '2',
        },
    )
    assert response.status_code == 302

    with app.app_context():
        assert models.get_product_by_id(1)['stock'] == 8


def test_order_cannot_exceed_stock(client):
    response = client.post(
        '/product/1/order',
        data={
            'customer_name': 'Іван Тестовий',
            'customer_phone': '+380991112233',
            'customer_address': 'м. Київ, вул. Тестова, 1',
            'quantity': '999',
        },
        follow_redirects=True,
    )
    assert 'Недостатньо товару' in response.get_data(as_text=True)


def test_cancel_and_reactivate_order_adjusts_stock(app):
    with app.app_context():
        order_id = models.create_order(
            name='Тест', phone='+380991112233', address='Київ',
            items=[{'product_id': 1, 'quantity': 3, 'price': 1.0}],
        )
        assert models.get_product_by_id(1)['stock'] == 7

        models.update_order_status(order_id, 'Скасовано')
        assert models.get_product_by_id(1)['stock'] == 10

        models.update_order_status(order_id, 'Нове')
        assert models.get_product_by_id(1)['stock'] == 7


def test_order_uses_database_price_not_client_price(app):
    with app.app_context():
        order_id = models.create_order(
            name='Тест', phone='+380991112233', address='Київ',
            items=[{'product_id': 1, 'quantity': 1, 'price': 1.0}],
        )
        order, _ = models.get_order_details(order_id)
        assert order['total_price'] == 3200.0


def test_out_of_stock_product_hides_order_form(app, client):
    with app.app_context():
        models.update_product(1, 'Пуховик', 'Куртки', 3200, 'Опис', stock=0)

    page = client.get('/product/1')
    text = page.get_data(as_text=True)
    assert page.status_code == 200
    assert 'Товар тимчасово відсутній' in text
    assert 'Оформити замовлення' not in text


# ============================================================================
# 4. ОБРАНЕ (WISHLIST)
# ============================================================================

def test_wishlist_toggle_adds_and_removes_product(client):
    client.post('/wishlist/toggle/1', follow_redirects=True)
    page = client.get('/wishlist')
    assert 'Зимова куртка-пуховик' in page.get_data(as_text=True)

    client.post('/wishlist/toggle/1', follow_redirects=True)
    page = client.get('/wishlist')
    assert 'Зимова куртка-пуховик' not in page.get_data(as_text=True)


def test_wishlist_toggle_unknown_product_returns_404(client):
    response = client.post('/wishlist/toggle/99999')
    assert response.status_code == 404


def test_wishlist_clear(client):
    client.post('/wishlist/toggle/1')
    client.post('/wishlist/toggle/2')
    assert client.get('/shop').get_data(as_text=True).count('♥ В обраному') >= 0

    client.post('/wishlist/clear', follow_redirects=True)
    page = client.get('/wishlist').get_data(as_text=True)
    assert 'Список обраного порожній' in page


# ============================================================================
# 5. КАТАЛОГ: СОРТУВАННЯ, ПАГІНАЦІЯ, ФІЛЬТР НАЯВНОСТІ
# ============================================================================

def test_catalog_price_sorting(client):
    page = client.get('/shop?sort=price_asc').get_data(as_text=True)
    assert 'Дощовик' in page
    assert 'Дублянка' not in page  # найдорожчий товар — на другій сторінці


def test_catalog_pagination(client):
    page1 = client.get('/shop').get_data(as_text=True)
    page2 = client.get('/shop?page=2').get_data(as_text=True)

    assert 'Сторінка 2 з 2' in page2
    assert 'Зимова куртка-пуховик' in page2
    assert page1 != page2


def test_catalog_in_stock_filter(app, client):
    with app.app_context():
        models.update_product(1, 'Пуховик', 'Куртки', 3200, 'Опис', stock=0)

    page = client.get('/shop?in_stock=1').get_data(as_text=True)
    assert 'Зимова куртка-пуховик' not in page


# ============================================================================
# 6. API: НОВІ ПОЛЯ ТА ЗАХИСТ СКЛАДУ
# ============================================================================

def test_api_product_contains_stock_and_image_fields(client):
    data = client.get('/api/v1/products/1').get_json()

    assert data['stock'] == 10
    assert data['in_stock'] is True
    assert data['has_image'] is False
    assert data['image_url'] is None


def test_api_create_product_with_stock(client):
    response = client.post('/api/v1/products', json={
        'name': 'API товар',
        'category': 'Куртки',
        'price': 999,
        'stock': 5,
    })
    assert response.status_code == 201
    assert response.get_json()['stock'] == 5


def test_api_order_rejects_insufficient_stock(client):
    response = client.post('/api/v1/orders', json={
        'name': 'Тест Тестовий',
        'phone': '+380991112233',
        'address': 'м. Київ, тест',
        'items': [{'product_id': 1, 'quantity': 999, 'price': 3200}],
    })
    assert response.status_code == 409
    assert 'Недостатньо товару' in response.get_json()['details'][0]


# ============================================================================
# 7. ЗАГАЛЬНІ ПОКРАЩЕННЯ
# ============================================================================

def test_unknown_product_returns_custom_404_page(client):
    response = client.get('/product/99999')
    assert response.status_code == 404
    assert 'Такої сторінки не існує' in response.get_data(as_text=True)


def test_security_headers_present(client):
    response = client.get('/')
    assert response.headers['X-Content-Type-Options'] == 'nosniff'
    assert response.headers['X-Frame-Options'] == 'SAMEORIGIN'
    assert response.headers['Referrer-Policy'] == 'strict-origin-when-cross-origin'


def test_product_image_table_has_foreign_key(app):
    with app.app_context():
        db = models.get_db()
        row = db.execute(
            'SELECT sql FROM sqlite_master WHERE name = ?;', ('product_images',)
        ).fetchone()
        assert 'REFERENCES products' in row['sql']

        models.set_product_image(1, b'data', 'image/jpeg', 10, 10)
        models.delete_product(1)
        assert models.get_product_image(1) is None
