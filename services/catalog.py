"""Довідник категорій: іконки, кольори та підписи стану складу.

Використовується у Jinja-шаблонах (через глобальні функції, зареєстровані
в ``app.py``), тому модуль не залежить від Flask і легко тестується.
"""

# Для кожної категорії — емодзі-іконка та набір Tailwind-класів.
CATEGORY_META = {
    'Куртки': {
        'icon': '🧥',
        'gradient': 'from-blue-600 to-sky-500',
        'chip': 'bg-blue-50 text-blue-700 border-blue-200',
    },
    'Пальта': {
        'icon': '🧥',
        'gradient': 'from-amber-600 to-orange-400',
        'chip': 'bg-amber-50 text-amber-700 border-amber-200',
    },
    'Легкий верхній одяг': {
        'icon': '🧢',
        'gradient': 'from-teal-600 to-emerald-400',
        'chip': 'bg-teal-50 text-teal-700 border-teal-200',
    },
    'Жилети': {
        'icon': '🦺',
        'gradient': 'from-violet-600 to-purple-400',
        'chip': 'bg-violet-50 text-violet-700 border-violet-200',
    },
    'Парки': {
        'icon': '🧥',
        'gradient': 'from-green-700 to-lime-500',
        'chip': 'bg-green-50 text-green-700 border-green-200',
    },
    'Зимовий одяг': {
        'icon': '❄️',
        'gradient': 'from-indigo-700 to-blue-400',
        'chip': 'bg-indigo-50 text-indigo-700 border-indigo-200',
    },
    'Спортивний одяг': {
        'icon': '🎿',
        'gradient': 'from-red-600 to-orange-500',
        'chip': 'bg-red-50 text-red-700 border-red-200',
    },
}

_DEFAULT_META = {
    'icon': '🧣',
    'gradient': 'from-slate-600 to-slate-400',
    'chip': 'bg-slate-50 text-slate-700 border-slate-200',
}


def category_meta(name):
    """Повертає словник з іконкою та класами для категорії товару."""
    return CATEGORY_META.get(name, _DEFAULT_META)


def stock_state(stock):
    """Опис стану складу для бейджа: ``label`` та ``classes``."""
    try:
        quantity = int(stock)
    except (TypeError, ValueError):
        quantity = 0

    if quantity <= 0:
        return {'label': 'Немає в наявності', 'classes': 'bg-red-100 text-red-700'}
    if quantity <= 3:
        return {'label': f'Залишилось {quantity} шт.', 'classes': 'bg-amber-100 text-amber-800'}
    return {'label': f'В наявності: {quantity} шт.', 'classes': 'bg-emerald-100 text-emerald-800'}


def sort_label(sort_key):
    """Людська назва режиму сортування (для підсумкового підпису)."""
    return {
        'newest': 'спочатку новинки',
        'price_asc': 'від дешевших',
        'price_desc': 'від дорожчих',
        'name_asc': 'за назвою',
        'stock_desc': 'за наявністю',
    }.get(sort_key, 'спочатку новинки')
