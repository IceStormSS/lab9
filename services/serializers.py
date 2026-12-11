"""Серіалізація моделей у JSON-словники для REST API.

Єдине місце, де додаються похідні поля (``in_stock``, ``image_url``), щоб
відповіді API v1 і v2 були узгодженими.
"""
from flask import url_for


def product_to_dict(row):
    """Перетворює рядок товару у словник із посиланням на зображення."""
    if row is None:
        return None
    data = dict(row)
    data['has_image'] = bool(data.get('has_image'))
    data['in_stock'] = int(data.get('stock') or 0) > 0
    updated_at = str(data.get('image_updated_at') or '')
    version = ''.join(ch for ch in updated_at if ch.isdigit()) or '0'
    if data.get('has_image'):
        data['image_url'] = url_for(
            'shop_bp.product_image', product_id=data['id'], v=version, _external=True
        )
    else:
        data['image_url'] = None
    return data
