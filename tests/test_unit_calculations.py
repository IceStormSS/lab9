"""Unit-тести розрахунків, промокодів і пагінації (services/validation.py)."""
import pytest

from services.validation import (
    calculate_order_totals,
    normalize_coupon_code,
    paginate,
    parse_pagination,
)

pytestmark = pytest.mark.unit


class TestCalculateOrderTotals:
    """Тести розрахунку вартості замовлення."""

    def test_totals_without_discount(self):
        # Arrange
        items = [
            {'price': 100.0, 'quantity': 2},
            {'price': 50.5, 'quantity': 1},
        ]

        # Act
        totals = calculate_order_totals(items)

        # Assert
        assert totals == {
            'raw_total': 250.5,
            'discount_amount': 0.0,
            'total_price': 250.5,
        }

    def test_totals_with_ten_percent_discount(self):
        # Arrange
        items = [{'price': 3200.0, 'quantity': 1}]

        # Act
        totals = calculate_order_totals(items, discount_percent=10)

        # Assert
        assert totals['discount_amount'] == 320.0
        assert totals['total_price'] == 2880.0

    def test_empty_items_give_zero(self):
        # Arrange
        items = []

        # Act
        totals = calculate_order_totals(items, discount_percent=20)

        # Assert
        assert totals == {
            'raw_total': 0.0,
            'discount_amount': 0.0,
            'total_price': 0.0,
        }

    @pytest.mark.parametrize(
        'percent, expected_discount, expected_total',
        [
            (0, 0.0, 1000.0),
            (100, 1000.0, 0.0),
            (150, 1000.0, 0.0),
            (-20, 0.0, 1000.0),
            (None, 0.0, 1000.0),
            ('bad', 0.0, 1000.0),
        ],
    )
    def test_discount_percent_boundaries(self, percent, expected_discount, expected_total):
        # Arrange
        items = [{'price': 1000.0, 'quantity': 1}]

        # Act
        totals = calculate_order_totals(items, discount_percent=percent)

        # Assert
        assert totals['discount_amount'] == expected_discount
        assert totals['total_price'] == expected_total

    def test_result_is_rounded_to_kopecks(self):
        # Arrange
        items = [{'price': 1999.99, 'quantity': 1}]

        # Act
        totals = calculate_order_totals(items, discount_percent=15)

        # Assert
        assert totals['raw_total'] == 1999.99
        assert totals['discount_amount'] == 300.0
        assert totals['total_price'] == 1699.99


class TestNormalizeCouponCode:
    """Тести нормалізації промокоду."""

    @pytest.mark.parametrize(
        'raw, expected',
        [
            (' sale10 ', 'SALE10'),
            ('Warm20', 'WARM20'),
            ('VIP30', 'VIP30'),
            ('', None),
            ('   ', None),
            (None, None),
            (123, None),
        ],
    )
    def test_normalize_coupon_code(self, raw, expected):
        # Arrange
        # raw передано через parametrize

        # Act
        result = normalize_coupon_code(raw)

        # Assert
        assert result == expected


class TestParsePagination:
    """Тести валідації параметрів пагінації."""

    def test_defaults(self):
        # Arrange
        # параметри за замовчуванням

        # Act
        page, per_page = parse_pagination()

        # Assert
        assert (page, per_page) == (1, 6)

    def test_custom_values(self):
        # Arrange
        page_param = '3'
        per_page_param = '10'

        # Act
        page, per_page = parse_pagination(page_param, per_page_param)

        # Assert
        assert (page, per_page) == (3, 10)

    @pytest.mark.parametrize(
        'page_param, per_page_param, expected_message',
        [
            ('0', '10', 'page'),
            ('-5', '10', 'page'),
            ('abc', '10', 'цілими числами'),
            ('1', '0', 'per_page'),
            ('1', '51', 'per_page'),
            ('1', 'abc', 'цілими числами'),
        ],
    )
    def test_invalid_pagination_is_rejected(self, page_param, per_page_param, expected_message):
        # Arrange
        # некоректні параметри передано через parametrize

        # Act / Assert
        with pytest.raises(ValueError, match=expected_message):
            parse_pagination(page_param, per_page_param)


class TestPaginate:
    """Тести нарізки списку на сторінки."""

    def test_first_page(self):
        # Arrange
        items = list(range(1, 11))

        # Act
        result = paginate(items, page=1, per_page=3)

        # Assert
        assert result['items'] == [1, 2, 3]
        assert result['pagination'] == {
            'page': 1,
            'per_page': 3,
            'total_items': 10,
            'total_pages': 4,
            'has_next': True,
            'has_prev': False,
        }

    def test_last_page(self):
        # Arrange
        items = list(range(1, 11))

        # Act
        result = paginate(items, page=4, per_page=3)

        # Assert
        assert result['items'] == [10]
        assert result['pagination']['has_next'] is False
        assert result['pagination']['has_prev'] is True

    def test_page_out_of_range_returns_empty_list(self):
        # Arrange
        items = list(range(1, 11))

        # Act
        result = paginate(items, page=5, per_page=3)

        # Assert
        assert result['items'] == []
        assert result['pagination']['has_next'] is False
        assert result['pagination']['has_prev'] is True

    def test_empty_list(self):
        # Arrange
        items = []

        # Act
        result = paginate(items, page=1, per_page=6)

        # Assert
        assert result['items'] == []
        assert result['pagination']['total_items'] == 0
        assert result['pagination']['total_pages'] == 1
        assert result['pagination']['has_next'] is False

    def test_exact_multiple_has_no_extra_page(self):
        # Arrange
        items = list(range(1, 7))

        # Act
        result = paginate(items, page=2, per_page=3)

        # Assert
        assert result['items'] == [4, 5, 6]
        assert result['pagination']['total_pages'] == 2
        assert result['pagination']['has_next'] is False
