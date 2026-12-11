"""Unit-тести валідаторів вхідних даних (services/validation.py).

Кожен тест побудований за схемою AAA: Arrange (підготовка даних),
Act (виклик функції), Assert (перевірка результату).
Flask і база даних тут не використовуються.
"""
import pytest

from services.validation import (
    validate_feedback_payload,
    validate_order_payload,
    validate_product_payload,
)

pytestmark = pytest.mark.unit


class TestValidateProductPayload:
    """Тести валідації товару."""

    def test_valid_payload_is_cleaned(self):
        # Arrange
        payload = {
            'name': '  Парка демісезонна  ',
            'category': ' Парки ',
            'price': '2800.5',
            'description': '  Зручна парка  ',
        }

        # Act
        errors, cleaned = validate_product_payload(payload)

        # Assert
        assert errors == []
        assert cleaned == {
            'name': 'Парка демісезонна',
            'category': 'Парки',
            'price': 2800.5,
            'description': 'Зручна парка',
        }

    @pytest.mark.parametrize(
        'payload, expected_error',
        [
            ({}, 'Поле "name" обов\'язкове'),
            ({'name': '   ', 'category': 'Куртки', 'price': 100}, 'Поле "name" обов\'язкове'),
            ({'name': 'A', 'category': 'Куртки', 'price': 100}, 'щонайменше 2 символи'),
            ({'name': 'Куртка', 'category': '', 'price': 100}, 'Поле "category" обов\'язкове'),
            ({'name': 'Куртка', 'category': 'Куртки'}, 'Поле "price" обов\'язкове'),
            ({'name': 'Куртка', 'category': 'Куртки', 'price': 0}, 'додатним числом'),
            ({'name': 'Куртка', 'category': 'Куртки', 'price': -10}, 'додатним числом'),
            ({'name': 'Куртка', 'category': 'Куртки', 'price': 'abc'}, 'коректним числом'),
        ],
    )
    def test_invalid_payload_returns_error(self, payload, expected_error):
        # Arrange
        # payload передано через parametrize

        # Act
        errors, cleaned = validate_product_payload(payload)

        # Assert
        assert cleaned is None
        assert any(expected_error in error for error in errors)

    def test_non_dict_payload_is_rejected(self):
        # Arrange
        payload = ['не', 'словник']

        # Act
        errors, cleaned = validate_product_payload(payload)

        # Assert
        assert cleaned is None
        assert errors == ["Тіло запиту має бути JSON-об'єктом."]

    def test_empty_description_is_allowed(self):
        # Arrange
        payload = {'name': 'Куртка', 'category': 'Куртки', 'price': 100}

        # Act
        errors, cleaned = validate_product_payload(payload)

        # Assert
        assert errors == []
        assert cleaned['description'] == ''


class TestValidateFeedbackPayload:
    """Тести валідації відгуку."""

    def test_valid_feedback_is_cleaned(self):
        # Arrange
        payload = {
            'name': '  Іван Петренко ',
            'email': '  ivan@example.com ',
            'message': '  Дуже задоволений покупкою!  ',
        }

        # Act
        errors, cleaned = validate_feedback_payload(payload)

        # Assert
        assert errors == []
        assert cleaned == {
            'name': 'Іван Петренко',
            'email': 'ivan@example.com',
            'message': 'Дуже задоволений покупкою!',
        }

    @pytest.mark.parametrize(
        'email',
        [
            '',
            'not-an-email',
            'user@',
            '@example.com',
            'user@example',
            'user example@mail.com',
        ],
    )
    def test_invalid_email_is_rejected(self, email):
        # Arrange
        payload = {'name': 'Іван', 'email': email, 'message': 'Гарний магазин'}

        # Act
        errors, cleaned = validate_feedback_payload(payload)

        # Assert
        assert cleaned is None
        assert any('email' in error for error in errors)

    def test_short_name_and_message_are_rejected(self):
        # Arrange
        payload = {'name': 'І', 'email': 'ivan@example.com', 'message': 'Ок'}

        # Act
        errors, cleaned = validate_feedback_payload(payload)

        # Assert
        assert cleaned is None
        assert len(errors) == 2
        assert any('name' in error for error in errors)
        assert any('message' in error for error in errors)

    def test_non_dict_payload_is_rejected(self):
        # Arrange
        payload = 'просто рядок'

        # Act
        errors, cleaned = validate_feedback_payload(payload)

        # Assert
        assert cleaned is None
        assert errors == ["Тіло запиту має бути JSON-об'єктом."]


class TestValidateOrderPayload:
    """Тести валідації замовлення."""

    def test_valid_order_is_cleaned(self):
        # Arrange
        payload = {
            'name': '  Марія Шевченко ',
            'phone': '  +380671234567 ',
            'address': '  м. Київ, вул. Хрещатик, 10 ',
            'coupon_code': ' sale10 ',
            'items': [
                {'product_id': 1, 'quantity': 2, 'price': 3200},
            ],
        }

        # Act
        errors, cleaned = validate_order_payload(payload)

        # Assert
        assert errors == []
        assert cleaned == {
            'name': 'Марія Шевченко',
            'phone': '+380671234567',
            'address': 'м. Київ, вул. Хрещатик, 10',
            'coupon_code': 'SALE10',
            'items': [{'product_id': 1, 'quantity': 2, 'price': 3200.0}],
        }

    def test_missing_coupon_becomes_none(self):
        # Arrange
        payload = {
            'name': 'Марія',
            'phone': '+380671234567',
            'address': 'м. Київ, вул. Хрещатик, 10',
            'coupon_code': '   ',
            'items': [{'product_id': 1, 'quantity': 1, 'price': 100}],
        }

        # Act
        errors, cleaned = validate_order_payload(payload)

        # Assert
        assert errors == []
        assert cleaned['coupon_code'] is None

    @pytest.mark.parametrize(
        'field, value, expected_error',
        [
            ('name', 'A', 'Поле "name"'),
            ('phone', '123', 'Поле "phone"'),
            ('address', 'вул', 'Поле "address"'),
        ],
    )
    def test_invalid_contact_fields_are_rejected(self, field, value, expected_error):
        # Arrange
        payload = {
            'name': 'Марія',
            'phone': '+380671234567',
            'address': 'м. Київ, вул. Хрещатик, 10',
            'items': [{'product_id': 1, 'quantity': 1, 'price': 100}],
        }
        payload[field] = value

        # Act
        errors, cleaned = validate_order_payload(payload)

        # Assert
        assert cleaned is None
        assert any(expected_error in error for error in errors)

    @pytest.mark.parametrize(
        'items',
        [
            None,
            [],
            'not-a-list',
        ],
    )
    def test_empty_or_invalid_items_are_rejected(self, items):
        # Arrange
        payload = {
            'name': 'Марія',
            'phone': '+380671234567',
            'address': 'м. Київ, вул. Хрещатик, 10',
            'items': items,
        }

        # Act
        errors, cleaned = validate_order_payload(payload)

        # Assert
        assert cleaned is None
        assert any('items' in error for error in errors)

    def test_item_must_be_object(self):
        # Arrange
        payload = {
            'name': 'Марія',
            'phone': '+380671234567',
            'address': 'м. Київ, вул. Хрещатик, 10',
            'items': ['куртка'],
        }

        # Act
        errors, cleaned = validate_order_payload(payload)

        # Assert
        assert cleaned is None
        assert any('має бути об\'єктом' in error for error in errors)

    @pytest.mark.parametrize(
        'item, expected_error',
        [
            ({'product_id': '1', 'quantity': 1, 'price': 100}, 'product_id'),
            ({'product_id': 1, 'quantity': 0, 'price': 100}, 'quantity'),
            ({'product_id': 1, 'quantity': 1, 'price': 0}, 'price'),
            ({'product_id': 1, 'quantity': 1, 'price': '100'}, 'price'),
        ],
    )
    def test_invalid_item_fields_are_rejected(self, item, expected_error):
        # Arrange
        payload = {
            'name': 'Марія',
            'phone': '+380671234567',
            'address': 'м. Київ, вул. Хрещатик, 10',
            'items': [item],
        }

        # Act
        errors, cleaned = validate_order_payload(payload)

        # Assert
        assert cleaned is None
        assert any(expected_error in error for error in errors)

    def test_non_dict_payload_is_rejected(self):
        # Arrange
        payload = 42

        # Act
        errors, cleaned = validate_order_payload(payload)

        # Assert
        assert cleaned is None
        assert errors == ["Тіло запиту має бути JSON-об'єктом."]
