"""Збірка статичної копії сайту «Теплий Сезон» для GitHub Pages (тека docs/).

Скрипт не змінює робочу базу db.sqlite: він копіює її в тимчасовий каталог,
прибирає тестові дані (товар #23, замовлення #3 «Саня») і рендерить сторінки
через Flask test client. Далі HTML переписується на відносні шляхи з явним
``index.html``, фото товарів вивантажуються з BLOB у ``docs/images/products``,
а для інтерактивності підключаються ``docs/static/site.js`` та дані сторінки.

Запуск (з кореня репозиторію, з активним venv):
    python scripts/build_github_pages.py
"""
import json
import mimetypes
import os
import posixpath
import re
import shutil
import sqlite3
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / 'docs'
SITE_URL_PREFIX = '/lab9/'  # для docs/404.html (GitHub Pages project site)

# Тестові дані, яких не має бути на публічній демо-сторінці.
TEST_ORDER_ID = 3
TEST_PRODUCT_ID = 23

SOURCE_IMAGE_EXT = {
    'image/jpeg': '.jpg',
    'image/png': '.png',
    'image/webp': '.webp',
    'image/gif': '.gif',
}


def clean_database(source: Path, target: Path) -> None:
    """Копіює SQLite-базу та прибирає з копії тестові записи."""
    shutil.copyfile(source, target)
    con = sqlite3.connect(target)
    try:
        con.execute('PRAGMA foreign_keys = ON;')
        con.execute('DELETE FROM order_items WHERE order_id = ?;', (TEST_ORDER_ID,))
        con.execute('DELETE FROM orders WHERE id = ?;', (TEST_ORDER_ID,))
        # Замовлення #3 резервувало 3 штуки товару #19 — повертаємо на склад.
        con.execute(
            'UPDATE products SET stock = stock + 3 WHERE id = 19 AND stock < 10;'
        )
        con.execute('DELETE FROM product_images WHERE product_id = ?;', (TEST_PRODUCT_ID,))
        con.execute('DELETE FROM products WHERE id = ?;', (TEST_PRODUCT_ID,))
        con.commit()
    finally:
        con.close()


def load_site_data(db_path: Path, image_ext_by_id: dict) -> dict:
    """Готує компактний JSON для клієнтської логіки статичної копії."""
    sys.path.insert(0, str(ROOT))
    from services.catalog import category_meta, stock_state

    con = sqlite3.connect(db_path)
    con.row_factory = sqlite3.Row
    try:
        products = []
        for row in con.execute(
            'SELECT p.*, CASE WHEN pi.product_id IS NULL THEN 0 ELSE 1 END AS has_image '
            'FROM products p LEFT JOIN product_images pi ON pi.product_id = p.id '
            'ORDER BY p.id;'
        ):
            meta = category_meta(row['category'])
            state = stock_state(row['stock'])
            has_image = bool(row['has_image']) and row['id'] in image_ext_by_id
            products.append({
                'id': row['id'],
                'name': row['name'],
                'category': row['category'],
                'price': row['price'],
                'description': row['description'] or '',
                'stock': row['stock'],
                'has_image': has_image,
                'image': (
                    f'images/products/{row["id"]}{image_ext_by_id[row["id"]]}'
                    if has_image else ''
                ),
                'icon': meta['icon'],
                'gradient': meta['gradient'],
                'stock_label': state['label'],
                'stock_classes': state['classes'],
            })

        items_by_order = {}
        for row in con.execute(
            'SELECT oi.*, p.name AS product_name, p.category AS product_category '
            'FROM order_items oi JOIN products p ON p.id = oi.product_id '
            'ORDER BY oi.id;'
        ):
            items_by_order.setdefault(row['order_id'], []).append({
                'product_id': row['product_id'],
                'product_name': row['product_name'],
                'product_category': row['product_category'],
                'quantity': row['quantity'],
                'price': row['price'],
            })

        orders = []
        for row in con.execute('SELECT * FROM orders ORDER BY id;'):
            orders.append({
                'id': row['id'],
                'customer_name': row['customer_name'],
                'customer_phone': row['customer_phone'],
                'customer_address': row['customer_address'],
                'status': row['status'],
                'total_price': row['total_price'],
                'coupon_code': row['coupon_code'],
                'discount_amount': row['discount_amount'] or 0,
                'created_at': row['created_at'],
                'items': items_by_order.get(row['id'], []),
            })

        coupons = {
            row['code'].upper(): row['discount_percent']
            for row in con.execute('SELECT code, discount_percent FROM coupons;')
        }

        return {'products': products, 'coupons': coupons, 'orders': orders}
    finally:
        con.close()


def page_base(output_rel: str, is_404: bool = False) -> str:
    """Відносний префікс від сторінки до кореня docs/ (зі слешем у кінці)."""
    if is_404:
        return SITE_URL_PREFIX
    directory = posixpath.dirname(output_rel)
    if not directory:
        return ''
    return '../' * len(Path(directory).parts)


ROUTE_TARGETS = [
    ('/', 'index.html'),
    ('/shop', 'shop/index.html'),
    ('/wishlist', 'wishlist/index.html'),
    ('/feedback', 'feedback/index.html'),
    ('/about', 'about/index.html'),
    ('/my-orders', 'my-orders/index.html'),
    ('/admin', 'admin/index.html'),
    ('/admin/', 'admin/index.html'),
    ('/admin/products', 'admin/products/index.html'),
    ('/admin/orders', 'admin/orders/index.html'),
    ('/admin/customers', 'admin/customers/index.html'),
    ('/admin/coupons', 'admin/coupons/index.html'),
    ('/admin/feedbacks', 'admin/feedbacks/index.html'),
    ('/apidocs', 'apidocs/index.html'),
    ('/apidocs/', 'apidocs/index.html'),
]


def route_target(path: str, image_ext_by_id: dict):
    """Відповідність Flask-маршруту (без query) файлу в docs/."""
    for route, target in ROUTE_TARGETS:
        if path == route:
            return target
    match = re.fullmatch(r'/product/(\d+)', path)
    if match:
        return f'product/{match.group(1)}/index.html'
    match = re.fullmatch(r'/product/(\d+)/image', path)
    if match and int(match.group(1)) in image_ext_by_id:
        pid = int(match.group(1))
        return f'images/products/{pid}{image_ext_by_id[pid]}'
    match = re.fullmatch(r'/order/success/(\d+)', path)
    if match:
        return f'order/success/{match.group(1)}/index.html'
    match = re.fullmatch(r'/admin/orders/(\d+)', path)
    if match:
        return f'admin/orders/{match.group(1)}/index.html'
    return None


INTERNAL_ATTR_RE = re.compile(r'\b(href|action|src)="(/[^"]*)"')


def rewrite_url(url: str, base: str, image_ext_by_id: dict) -> str:
    """Переписує внутрішній Flask-URL у відносний шлях статичної копії."""
    if url.startswith(SITE_URL_PREFIX):
        return url
    path, sep, query = url.partition('?')
    target = route_target(path, image_ext_by_id)
    if target is None:
        raise ValueError(f'Невідомий внутрішній URL: {url}')
    # Для сторінок чека додаємо ?id=, щоб JS знав номер замовлення.
    match = re.fullmatch(r'/order/success/(\d+)', path)
    if match and 'id=' not in query:
        query = (query + '&' if query else '') + f'id={match.group(1)}'
    return base + target + (sep + query if query else '')


def inject_markup(html: str, page: str, base: str, is_admin: bool) -> str:
    """Додає data-атрибути для JS та ID, потрібні клієнтській логіці."""

    def form_action(target: str) -> str:
        return base + target

    # Обране: перемикач на картках/сторінці товару.
    html = re.sub(
        r'<form method="POST" action="/wishlist/toggle/(\d+)">',
        lambda m: (
            f'<form method="POST" action="{form_action("wishlist/index.html")}" '
            f'data-wishlist-toggle="{m.group(1)}">'
        ),
        html,
    )
    # Обране: очищення списку.
    html = html.replace(
        '<form method="POST" action="/wishlist/clear">',
        f'<form method="POST" action="{form_action("wishlist/index.html")}" data-wishlist-clear="1">',
    )
    # Форма відгуку.
    html = html.replace(
        '<form method="POST" action="/feedback"',
        f'<form method="POST" action="{form_action("feedback/index.html")}" data-feedback-form="1"',
    )
    # Пошук замовлень за телефоном.
    html = html.replace(
        '<form method="GET" action="/my-orders"',
        f'<form method="GET" action="{form_action("my-orders/index.html")}" data-my-orders-form="1"',
    )
    # Оформлення замовлення на сторінці товару.
    html = re.sub(
        r'<form method="POST" action="/product/(\d+)/order"',
        lambda m: (
            f'<form method="POST" action="{form_action("product/" + m.group(1) + "/index.html")}" '
            f'data-order-form="{m.group(1)}"'
        ),
        html,
    )
    # Усі POST-форми адмінки — демонстраційні (без змін у БД).
    html = re.sub(
        r'<form method="POST" action="/admin/[^"]*"([^>]*)>',
        r'<form method="POST" action="#" data-demo-action="1"\1>',
        html,
    )
    # Контейнер для flash-повідомлень клієнтської копії.
    html = html.replace(
        '<div class="container mx-auto px-4 mt-4 w-full">',
        '<div id="flash-area" class="container mx-auto px-4 mt-4 w-full" aria-live="polite">',
        1,
    )

    if page == 'shop':
        html = html.replace(
            '<p class="text-gray-600 text-sm mt-1">',
            '<p id="shop-summary" class="text-gray-600 text-sm mt-1">',
            1,
        )
        html = html.replace(
            '<div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-6">',
            '<div id="shop-grid" class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-6">',
            1,
        )
        html = re.sub(
            r'<nav class="mt-10 flex flex-col sm:flex-row items-center justify-between gap-4" aria-label="Пагінація каталогу">',
            '<nav id="shop-pagination" class="mt-10 flex flex-col sm:flex-row items-center justify-between gap-4" aria-label="Пагінація каталогу">',
            html,
            count=1,
        )
        if 'id="shop-pagination"' not in html:
            html = html.replace(
                '<div id="shop-grid"',
                '<div id="shop-pagination" class="mt-10"></div>\n<div id="shop-grid"',
                1,
            )

    if not is_admin and '</footer>' in html:
        def add_footer_link(match):
            block = match.group(0)
            link = (
                f'<a href="{base}presentation.html" '
                'class="hover:text-white transition">Презентація ЛР9</a>'
            )
            return block.replace('Адмін-панель</a>', 'Адмін-панель</a>\n                ' + link, 1)

        html = re.sub(r'<footer\b.*?</footer>', add_footer_link, html, count=1, flags=re.S)

    return html


def render_page(raw_html: str, output_rel: str, page: str, site_data: dict,
                image_ext_by_id: dict, is_admin: bool = False, is_404: bool = False,
                site_order_id=None) -> str:
    """Повний конвеєр перетворення однієї Flask-сторінки на статичну."""
    base = page_base(output_rel, is_404=is_404)

    html = inject_markup(raw_html, page, base, is_admin)

    def replace_attr(match):
        attr, url = match.group(1), match.group(2)
        new_url = rewrite_url(url, base, image_ext_by_id)
        return f'{attr}="{new_url}"'

    html = INTERNAL_ATTR_RE.sub(replace_attr, html)

    leftover = [
        u for u in re.findall(r'\b(?:href|action|src)="(/[^"]*)"', html)
        if not (is_404 and u.startswith(SITE_URL_PREFIX))
    ]
    if leftover:
        raise RuntimeError(f'Залишились абсолютні URL на {output_rel}: {leftover[:5]}')

    data_json = json.dumps(site_data, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
    order_js = 'null' if site_order_id is None else str(int(site_order_id))
    script = (
        '<script>\n'
        f'window.SITE_BASE = {json.dumps(base)};\n'
        f'window.SITE_PAGE = {json.dumps(page)};\n'
        f'window.SITE_ORDER_ID = {order_js};\n'
        f'window.SITE_DATA = {data_json};\n'
        '</script>\n'
        f'<script src="{base}static/site.js" defer></script>\n'
    )
    if '</body>' not in html:
        raise RuntimeError(f'Немає </body> у {output_rel}')
    html = html.replace('</body>', script + '</body>', 1)
    return html


def write_page(output_rel: str, html: str) -> None:
    target = DOCS / output_rel
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(html, encoding='utf-8', newline='\n')


def export_product_images(db_path: Path):
    """Витягує фото товарів із BLOB у docs/images/products та повертає розширення."""
    images_dir = DOCS / 'images' / 'products'
    if images_dir.exists():
        shutil.rmtree(images_dir)
    images_dir.mkdir(parents=True, exist_ok=True)

    con = sqlite3.connect(db_path)
    ext_by_id = {}
    try:
        for product_id, data, mimetype in con.execute(
            'SELECT product_id, data, mimetype FROM product_images ORDER BY product_id;'
        ):
            ext = SOURCE_IMAGE_EXT.get((mimetype or '').lower())
            if ext is None:
                ext = mimetypes.guess_extension(mimetype or '') or '.img'
            (images_dir / f'{product_id}{ext}').write_bytes(data)
            ext_by_id[product_id] = ext
    finally:
        con.close()
    return ext_by_id


def build_apidocs(client) -> None:
    """Знімок Swagger UI (Flasgger) із локальними статичними ресурсами."""
    out_dir = DOCS / 'apidocs'
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    resp = client.get('/apidocs/')
    if resp.status_code != 200:
        raise RuntimeError(f'/apidocs/ повернув {resp.status_code}')
    html = resp.data.decode('utf-8')

    spec_resp = client.get('/apispec_1.json')
    if spec_resp.status_code != 200:
        raise RuntimeError(f'/apispec_1.json повернув {spec_resp.status_code}')
    (out_dir / 'apispec_1.json').write_bytes(spec_resp.data)

    html = html.replace('href="/flasgger_static/', 'href="flasgger_static/')
    html = html.replace('src="/flasgger_static/', 'src="flasgger_static/')
    html = html.replace('"/flasgger_static/', '"flasgger_static/')
    html = html.replace('url: "/apispec_1.json"', 'url: "apispec_1.json"')
    html = html.replace('let auth_config = None;', 'let auth_config = null;')
    html = html.replace('<title>Flasgger</title>', '<title>REST API — Теплий Сезон</title>')

    saved = set()

    def save_asset(rel_asset: str):
        rel_asset = rel_asset.lstrip('/')
        if rel_asset in saved:
            return
        saved.add(rel_asset)
        asset_resp = client.get('/' + rel_asset)
        if asset_resp.status_code != 200:
            print(f'  ! не вдалося завантажити {rel_asset}: {asset_resp.status_code}')
            return
        target = out_dir / rel_asset
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(asset_resp.data)
        if rel_asset.endswith('.css'):
            css = asset_resp.data.decode('utf-8', errors='ignore')
            base_dir = posixpath.dirname(rel_asset)
            for ref in re.findall(r'url\((?:["\']?)([^"\')]+)', css):
                ref = ref.strip()
                if not ref or ref.startswith(('data:', 'http:', 'https:', '//', '#')):
                    continue
                ref_clean = ref.split('?')[0].split('#')[0]
                resolved = posixpath.normpath(posixpath.join(base_dir, ref_clean))
                save_asset(resolved)

    for asset in re.findall(r'(?:href|src)="(flasgger_static/[^"]+)"', html):
        save_asset(asset)

    (out_dir / 'index.html').write_text(html, encoding='utf-8', newline='\n')
    print(f'  apidocs: html + {len(saved)} ресурс(ів) Swagger UI')


def build_site():
    source_db = ROOT / 'db.sqlite'
    if not source_db.exists():
        raise SystemExit('Не знайдено db.sqlite у корені репозиторію')

    tmp_dir = Path(tempfile.mkdtemp(prefix='teplyi_pages_'))
    snapshot = tmp_dir / 'static_shop.sqlite'
    try:
        clean_database(source_db, snapshot)

        os.environ['DATABASE_PATH'] = str(snapshot)
        os.environ['FLASK_ENV'] = 'production'
        sys.path.insert(0, str(ROOT))
        from app import app

        client = app.test_client()

        image_ext_by_id = export_product_images(snapshot)
        site_data = load_site_data(snapshot, image_ext_by_id)
        product_ids = [p['id'] for p in site_data['products']]
        order_ids = [o['id'] for o in site_data['orders']]

        # Прибираємо попередні згенеровані сторінки (site.js і презентацію не чіпаємо).
        for name in ['shop', 'product', 'wishlist', 'feedback', 'about', 'my-orders',
                     'order', 'admin', 'index.html', '404.html']:
            path = DOCS / name
            if path.is_dir():
                shutil.rmtree(path)
            elif path.exists():
                path.unlink()

        pages = [
            ('/', 'index.html', 'home'),
            ('/shop', 'shop/index.html', 'shop'),
            ('/wishlist', 'wishlist/index.html', 'wishlist'),
            ('/feedback', 'feedback/index.html', 'feedback'),
            ('/about', 'about/index.html', 'about'),
            ('/my-orders', 'my-orders/index.html', 'my-orders'),
            ('/admin/', 'admin/index.html', 'admin'),
            ('/admin/products', 'admin/products/index.html', 'admin'),
            ('/admin/orders', 'admin/orders/index.html', 'admin'),
            ('/admin/customers', 'admin/customers/index.html', 'admin'),
            ('/admin/coupons', 'admin/coupons/index.html', 'admin'),
            ('/admin/feedbacks', 'admin/feedbacks/index.html', 'admin'),
        ]
        for pid in product_ids:
            pages.append((f'/product/{pid}', f'product/{pid}/index.html', 'product'))
        for oid in order_ids:
            pages.append((f'/admin/orders/{oid}', f'admin/orders/{oid}/index.html', 'admin'))

        written = 0
        for route, out_rel, page in pages:
            resp = client.get(route)
            if resp.status_code != 200:
                raise RuntimeError(f'{route} повернув {resp.status_code}')
            raw = resp.data.decode('utf-8')
            html = render_page(
                raw, out_rel, page, site_data, image_ext_by_id,
                is_admin=page == 'admin',
            )
            write_page(out_rel, html)
            written += 1

        # Сторінки успішного замовлення (існуючі замовлення) + універсальна shell-сторінка.
        for oid in order_ids:
            route = f'/order/success/{oid}'
            out_rel = f'order/success/{oid}/index.html'
            resp = client.get(route)
            if resp.status_code != 200:
                raise RuntimeError(f'{route} повернув {resp.status_code}')
            raw = resp.data.decode('utf-8')
            html = render_page(
                raw, out_rel, 'order-success', site_data, image_ext_by_id,
                site_order_id=oid,
            )
            write_page(out_rel, html)
            written += 1

        shell_resp = client.get(f'/order/success/{order_ids[0]}')
        shell_raw = shell_resp.data.decode('utf-8')
        shell_raw = re.sub(
            r'<title>.*?</title>',
            '<title>Замовлення оформлено - Теплий Сезон</title>',
            shell_raw,
            count=1,
            flags=re.S,
        )
        shell_raw = re.sub(
            r'(<main\b[^>]*>).*?(</main>)',
            r'\1\2',
            shell_raw,
            count=1,
            flags=re.S,
        )
        shell_html = render_page(
            shell_raw, 'order/success/index.html', 'order-success', site_data,
            image_ext_by_id,
        )
        write_page('order/success/index.html', shell_html)
        written += 1

        # Кастомна 404 для GitHub Pages (посилання від кореня /lab9/).
        not_found_resp = client.get('/static-replica-missing-page-check')
        if not_found_resp.status_code != 404:
            raise RuntimeError('Очікували 404 для тестової відсутньої сторінки')
        not_found_html = render_page(
            not_found_resp.data.decode('utf-8'), '404.html', '404', site_data,
            image_ext_by_id, is_404=True,
        )
        write_page('404.html', not_found_html)
        written += 1

        build_apidocs(client)

        print(f'Готово: {written} HTML-сторінок, {len(image_ext_by_id)} фото, '
              f'{len(site_data["products"])} товарів, {len(site_data["orders"])} замовлень, '
              f'{len(site_data["coupons"])} промокодів.')
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


if __name__ == '__main__':
    build_site()
