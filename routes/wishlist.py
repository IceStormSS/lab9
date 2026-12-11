"""Обране (wishlist) на основі сесії.

Не потребує реєстрації: список ID зберігається у підписаній cookie-сесії
Flask. Самі товари завжди перечитуються з бази, тому ціни й наявність
актуальні, а видалені товари автоматично зникають зі списку.
"""
from flask import Blueprint, abort, flash, redirect, render_template, request, session, url_for

import models

wishlist_bp = Blueprint('wishlist_bp', __name__)


def _ids():
    raw = session.get('wishlist', [])
    if not isinstance(raw, list):
        return []
    result = []
    for item in raw:
        try:
            value = int(item)
        except (TypeError, ValueError):
            continue
        if value not in result:
            result.append(value)
    return result


def _save(ids):
    session['wishlist'] = ids


@wishlist_bp.route('/wishlist')
def wishlist():
    products = []
    alive_ids = []
    for product_id in _ids():
        product = models.get_product_by_id(product_id)
        if product:
            products.append(product)
            alive_ids.append(product_id)
    if alive_ids != _ids():
        _save(alive_ids)

    return render_template('wishlist.html', products=products)


@wishlist_bp.route('/wishlist/toggle/<int:product_id>', methods=['POST'])
def toggle(product_id):
    product = models.get_product_by_id(product_id)
    if not product:
        abort(404)

    ids = _ids()
    if product_id in ids:
        ids.remove(product_id)
        flash(f'«{product["name"]}» прибрано з обраного.', 'success')
    else:
        ids.append(product_id)
        flash(f'«{product["name"]}» додано до обраного.', 'success')
    _save(ids)

    return redirect(request.referrer or url_for('shop_bp.shop'))


@wishlist_bp.route('/wishlist/clear', methods=['POST'])
def clear():
    _save([])
    flash('Список обраного очищено.', 'success')
    return redirect(url_for('wishlist_bp.wishlist'))
