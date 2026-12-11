from flask import Blueprint, flash, redirect, render_template, request, url_for

import models
from services.images import ImageValidationError, process_product_image
from services.validation import VALID_ORDER_STATUSES

admin_bp = Blueprint('admin_bp', __name__, url_prefix='/admin')


def _product_form_data():
    """Читає та перевіряє поля форми товару (спільні для create/update)."""
    data = {
        'name': request.form.get('name', '').strip(),
        'category': request.form.get('category', '').strip(),
        'price': request.form.get('price', '').strip(),
        'description': request.form.get('description', '').strip(),
        'stock': request.form.get('stock', '10').strip() or '10',
    }
    errors = []

    if len(data['name']) < 2:
        errors.append('Назва товару має містити щонайменше 2 символи.')
    if not data['category']:
        errors.append('Вкажіть категорію товару.')

    try:
        data['price'] = float(data['price'])
        if data['price'] <= 0:
            errors.append('Ціна має бути додатним числом.')
    except (TypeError, ValueError):
        errors.append('Ціна повинна бути числовим значенням.')

    try:
        data['stock'] = int(data['stock'])
        if data['stock'] < 0:
            errors.append('Залишок на складі не може бути від\'ємним.')
    except (TypeError, ValueError):
        errors.append('Залишок на складі має бути цілим числом.')

    image = request.files.get('image')
    image_data = None
    if image and image.filename:
        try:
            image_data = process_product_image(image)
        except ImageValidationError as error:
            errors.append(str(error))

    return data, image_data, errors


def _flash_errors(errors):
    for error in errors:
        flash(error, 'error')


@admin_bp.route('/')
def dashboard():
    """Головна сторінка адмін-панелі зі статистикою та залишками."""
    feedbacks = models.get_all_feedbacks()
    products = models.get_all_products()
    customers = models.get_all_customers()
    orders = models.get_all_orders()
    coupons = models.get_all_coupons()
    total_revenue = sum(o['total_price'] for o in orders if o['status'] != 'Скасовано')

    low_stock = models.get_low_stock_products(threshold=3)
    out_of_stock = [p for p in products if p['stock'] <= 0]
    inventory_value = sum(p['price'] * p['stock'] for p in products)
    without_image = [p for p in products if not p['has_image']]

    return render_template(
        'admin/dashboard.html',
        feedbacks_count=len(feedbacks),
        products_count=len(products),
        customers_count=len(customers),
        orders_count=len(orders),
        coupons_count=len(coupons),
        total_revenue=total_revenue,
        low_stock=low_stock,
        out_of_stock_count=len(out_of_stock),
        inventory_value=inventory_value,
        without_image_count=len(without_image),
    )


# --- КЕРУВАННЯ ВІДГУКАМИ (FEEDBACK) ---
@admin_bp.route('/feedbacks')
def feedbacks_list():
    feedbacks = models.get_all_feedbacks()
    return render_template('admin/feedbacks.html', feedbacks=feedbacks)


@admin_bp.route('/feedbacks/delete/<int:feedback_id>', methods=['POST'])
def feedback_delete(feedback_id):
    models.delete_feedback(feedback_id)
    flash('Відгук успішно видалено!', 'success')
    return redirect(url_for('admin_bp.feedbacks_list'))


# --- КЕРУВАННЯ ТОВАРАМИ (PRODUCTS) ---
@admin_bp.route('/products')
def products_list():
    products = models.get_all_products()
    categories = models.get_categories()
    return render_template(
        'admin/products.html',
        products=products,
        categories=categories,
    )


@admin_bp.route('/products/add', methods=['POST'])
def product_add():
    data, image_data, errors = _product_form_data()
    if errors:
        _flash_errors(errors)
        return redirect(url_for('admin_bp.products_list'))

    product_id = models.add_product(
        data['name'], data['category'], data['price'], data['description'], data['stock']
    )
    if image_data:
        models.set_product_image(product_id, *image_data)
        flash(f'Товар «{data["name"]}» додано разом із зображенням!', 'success')
    else:
        flash(f'Товар «{data["name"]}» успішно додано до бази даних!', 'success')

    return redirect(url_for('admin_bp.products_list'))


@admin_bp.route('/products/<int:product_id>/edit', methods=['POST'])
def product_edit(product_id):
    product = models.get_product_by_id(product_id)
    if not product:
        flash('Товар не знайдено.', 'error')
        return redirect(url_for('admin_bp.products_list'))

    data, image_data, errors = _product_form_data()
    if errors:
        _flash_errors(errors)
        return redirect(url_for('admin_bp.products_list'))

    models.update_product(
        product_id, data['name'], data['category'], data['price'],
        data['description'], data['stock']
    )

    if image_data:
        models.set_product_image(product_id, *image_data)
    elif request.form.get('remove_image') == '1':
        models.delete_product_image(product_id)

    flash(f'Товар «{data["name"]}» оновлено.', 'success')
    return redirect(url_for('admin_bp.products_list'))


@admin_bp.route('/products/<int:product_id>/image', methods=['POST'])
def product_image_upload(product_id):
    """Окреме завантаження/заміна фото з таблиці товарів."""
    if not models.get_product_by_id(product_id):
        flash('Товар не знайдено.', 'error')
        return redirect(url_for('admin_bp.products_list'))

    image = request.files.get('image')
    try:
        image_data = process_product_image(image)
    except ImageValidationError as error:
        flash(str(error), 'error')
    else:
        models.set_product_image(product_id, *image_data)
        flash('Зображення товару оновлено.', 'success')

    return redirect(url_for('admin_bp.products_list'))


@admin_bp.route('/products/<int:product_id>/image/delete', methods=['POST'])
def product_image_delete(product_id):
    models.delete_product_image(product_id)
    flash('Зображення товару видалено.', 'success')
    return redirect(url_for('admin_bp.products_list'))


@admin_bp.route('/products/delete/<int:product_id>', methods=['POST'])
def product_delete(product_id):
    models.delete_product(product_id)
    flash('Товар успішно видалено з бази даних!', 'success')
    return redirect(url_for('admin_bp.products_list'))


# --- КЕРУВАННЯ КЛІЄНТАМИ (CUSTOMERS - Рівень 2) ---
@admin_bp.route('/customers')
def customers_list():
    customers = models.get_all_customers()
    return render_template('admin/customers.html', customers=customers)


@admin_bp.route('/customers/add', methods=['POST'])
def customer_add():
    name = request.form.get('name', '').strip()
    email = request.form.get('email', '').strip()
    phone = request.form.get('phone', '').strip()
    address = request.form.get('address', '').strip()

    if not name or not email:
        flash('Ім\'я та Email є обов\'язковими для створення клієнта.', 'error')
    else:
        models.add_customer(name, email, phone, address)
        flash(f'Клієнта "{name}" успішно додано!', 'success')

    return redirect(url_for('admin_bp.customers_list'))


@admin_bp.route('/customers/delete/<int:customer_id>', methods=['POST'])
def customer_delete(customer_id):
    models.delete_customer(customer_id)
    flash('Клієнта успішно видалено.', 'success')
    return redirect(url_for('admin_bp.customers_list'))


# =========================================================================
# ЧАСТИНА 2: КЕРУВАННЯ ЗАМОВЛЕННЯМИ (ORDERS) ТА ПРОМОКОДАМИ (COUPONS)
# =========================================================================

@admin_bp.route('/orders')
def orders_list():
    """Перегляд списку всіх замовлень із можливістю фільтрації за статусом."""
    status_filter = request.args.get('status', '').strip()
    all_orders = models.get_all_orders()

    if status_filter and status_filter != 'all':
        orders = [o for o in all_orders if o['status'] == status_filter]
    else:
        orders = all_orders

    return render_template(
        'admin/orders.html',
        orders=orders,
        current_status=status_filter,
        total_count=len(all_orders),
        statuses=VALID_ORDER_STATUSES,
    )


@admin_bp.route('/orders/<int:order_id>')
def order_detail(order_id):
    """Детальний перегляд замовлення, замовлених товарів та керування статусом."""
    order, items = models.get_order_details(order_id)
    if not order:
        flash('Замовлення не знайдено.', 'error')
        return redirect(url_for('admin_bp.orders_list'))

    return render_template(
        'admin/order_detail.html',
        order=order,
        items=items,
        statuses=VALID_ORDER_STATUSES,
    )


@admin_bp.route('/orders/<int:order_id>/status', methods=['POST'])
def order_status_update(order_id):
    """Зміна статусу замовлення з автоматичним коригуванням складу."""
    new_status = request.form.get('status', '').strip()

    if new_status not in VALID_ORDER_STATUSES:
        flash('Некоректний статус замовлення.', 'error')
        return redirect(url_for('admin_bp.order_detail', order_id=order_id))

    try:
        updated = models.update_order_status(order_id, new_status)
    except ValueError as error:
        flash(str(error), 'error')
    else:
        if updated:
            flash(f'Статус замовлення #{order_id} успішно змінено на «{new_status}»!', 'success')
        else:
            flash('Замовлення не знайдено.', 'error')

    return redirect(url_for('admin_bp.order_detail', order_id=order_id))


@admin_bp.route('/orders/<int:order_id>/delete', methods=['POST'])
def order_delete(order_id):
    """Видалення замовлення з бази даних (разом із записами в order_items)."""
    models.delete_order(order_id)
    flash(f'Замовлення #{order_id} успішно видалено!', 'success')
    return redirect(url_for('admin_bp.orders_list'))


# --- КЕРУВАННЯ ПРОМОКОДАМИ (COUPONS - Рівень 3) ---
@admin_bp.route('/coupons')
def coupons_list():
    """Перегляд списку діючих промокодів."""
    coupons = models.get_all_coupons()
    return render_template('admin/coupons.html', coupons=coupons)


@admin_bp.route('/coupons/add', methods=['POST'])
def coupon_add():
    """Додавання нового промокоду."""
    code = request.form.get('code', '').strip().upper()
    discount_str = request.form.get('discount_percent', '').strip()

    if not code or not discount_str:
        flash('Вкажіть код купона та відсоток знижки.', 'error')
    else:
        try:
            discount = int(discount_str)
            if discount <= 0 or discount > 100:
                flash('Знижка повинна становити від 1 до 100 відсотків.', 'error')
            elif models.get_coupon(code):
                flash(f'Промокод «{code}» вже існує в системі.', 'error')
            else:
                models.add_coupon(code, discount)
                flash(f'Промокод «{code}» на знижку {discount}% успішно створено!', 'success')
        except ValueError:
            flash('Відсоток знижки повинен бути цілим числом.', 'error')

    return redirect(url_for('admin_bp.coupons_list'))


@admin_bp.route('/coupons/delete/<int:coupon_id>', methods=['POST'])
def coupon_delete(coupon_id):
    """Видалення промокоду."""
    models.delete_coupon(coupon_id)
    flash('Промокод успішно видалено.', 'success')
    return redirect(url_for('admin_bp.coupons_list'))
