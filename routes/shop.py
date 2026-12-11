import hashlib

from flask import (
    Blueprint, Response, flash, redirect, render_template, request, session, url_for
)

import models
from services.validation import paginate, parse_pagination

shop_bp = Blueprint('shop_bp', __name__)

PER_PAGE = 12


def _wishlist_ids():
    """ID товарів в обраному з поточної сесії (без дублікатів)."""
    raw = session.get('wishlist', [])
    if not isinstance(raw, list):
        return set()
    return {int(item) for item in raw if str(item).isdigit()}


@shop_bp.route('/shop')
def shop():
    """Каталог із пошуком, категоріями, сортуванням і пагінацією."""
    category = request.args.get('category', 'all').strip() or 'all'
    search = request.args.get('search', '').strip()
    sort = request.args.get('sort', 'newest')
    if sort not in models.PRODUCT_SORTS:
        sort = 'newest'
    in_stock_only = request.args.get('in_stock') == '1'

    try:
        page, _ = parse_pagination(request.args.get('page', '1'), str(PER_PAGE))
    except ValueError:
        page = 1

    items = models.get_all_products(
        category=category,
        search=search,
        sort=sort,
        in_stock_only=in_stock_only,
    )
    envelope = paginate(items, page, PER_PAGE)

    # Якщо користувач відкрив сторінку за межами діапазону — показуємо останню.
    if page > envelope['pagination']['total_pages']:
        page = envelope['pagination']['total_pages']
        envelope = paginate(items, page, PER_PAGE)

    return render_template(
        'shop.html',
        items=envelope['items'],
        total_items=len(items),
        pagination=envelope['pagination'],
        categories=models.get_categories_with_counts(),
        current_category=category,
        search_query=search,
        current_sort=sort,
        in_stock_only=in_stock_only,
        wishlist_ids=_wishlist_ids(),
        per_page=PER_PAGE,
    )


@shop_bp.route('/product/<int:product_id>')
def product_detail(product_id):
    product = models.get_product_by_id(product_id)
    if not product:
        return render_template('404.html'), 404
    coupons = models.get_all_coupons()

    # "Схожі товари" — до 4 позицій тієї ж категорії.
    related = [
        item for item in models.get_all_products(category=product['category'])
        if item['id'] != product['id']
    ][:4]

    return render_template(
        'product_detail.html',
        product=product,
        coupons=coupons,
        related=related,
        wishlist_ids=_wishlist_ids(),
    )


@shop_bp.route('/product/<int:product_id>/order', methods=['POST'])
def create_product_order(product_id):
    product = models.get_product_by_id(product_id)
    if not product:
        flash('Товар не знайдено.', 'error')
        return redirect(url_for('shop_bp.shop'))

    customer_name = request.form.get('customer_name', '').strip()
    customer_phone = request.form.get('customer_phone', '').strip()
    customer_address = request.form.get('customer_address', '').strip()
    coupon_code = request.form.get('coupon_code', '').strip().upper()

    try:
        quantity = int(request.form.get('quantity', 1))
    except (TypeError, ValueError):
        quantity = 1
    quantity = max(1, quantity)

    if not customer_name or not customer_phone or not customer_address:
        flash('Будь ласка, заповніть усі обов\'язкові поля (ПІБ, телефон, адреса доставки).', 'error')
        return redirect(url_for('shop_bp.product_detail', product_id=product_id))

    # Попередження про неправильний промокод; остаточна перевірка — в моделі.
    applied_coupon = None
    if coupon_code:
        coupon = models.get_coupon(coupon_code)
        if coupon:
            applied_coupon = coupon['code']
        else:
            flash(
                f'Промокод "{coupon_code}" не знайдено. '
                'Замовлення буде оформлено без знижки.',
                'warning',
            )

    items = [{
        'product_id': product['id'],
        'quantity': quantity,
        'price': product['price'],
    }]

    try:
        order_id = models.create_order(
            name=customer_name,
            phone=customer_phone,
            address=customer_address,
            items=items,
            coupon_code=applied_coupon,
        )
    except ValueError as error:
        flash(str(error), 'error')
        return redirect(url_for('shop_bp.product_detail', product_id=product_id))

    flash(f'Дякуємо, {customer_name}! Ваше замовлення #{order_id} успішно прийнято в обробку!', 'success')
    return redirect(url_for('shop_bp.order_success', order_id=order_id))


@shop_bp.route('/order/success/<int:order_id>')
def order_success(order_id):
    order, items = models.get_order_details(order_id)
    if not order:
        flash('Замовлення не знайдено.', 'error')
        return redirect(url_for('shop_bp.shop'))
    return render_template('order_success.html', order=order, items=items)


@shop_bp.route('/my-orders', methods=['GET', 'POST'])
def my_orders():
    phone = request.values.get('phone', '').strip()
    orders = []
    if phone:
        orders = models.get_orders_by_phone(phone)
    return render_template('my_orders.html', phone=phone, orders=orders)


@shop_bp.route('/product/<int:product_id>/image')
def product_image(product_id):
    """Віддає оптимізоване зображення товару з кешуванням на боці браузера."""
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
