import os
from flask import Flask, render_template, request, jsonify, session, url_for
from flasgger import Swagger
from werkzeug.middleware.proxy_fix import ProxyFix
import models
from routes.feedback import feedback_bp
from routes.shop import shop_bp
from routes.admin import admin_bp
from routes.wishlist import wishlist_bp
from routes.api_v1 import api_v1_bp
from routes.api_v2 import api_v2_bp
from services.catalog import category_meta, sort_label, stock_state


def env_flag(name, default=False):
    """Читає булеву змінну середовища ('1', 'true', 'yes', 'on')."""
    value = os.environ.get(name)
    if value is None:
        return default
    return value.strip().lower() in {'1', 'true', 'yes', 'on'}


# Середовище виконання: development / production (Лабораторна робота №8)
APP_ENV = os.environ.get('FLASK_ENV', 'production').strip().lower()

app = Flask(__name__)

# Конфігурація додатка (значення можна перевизначити змінними середовища)
app.config['SECRET_KEY'] = os.environ.get(
    'SECRET_KEY', 'dev-secret-key-lab05-rest-api'
)
app.config['DATABASE'] = os.environ.get(
    'DATABASE_PATH', os.path.join(app.root_path, 'db.sqlite')
)
app.config['JSON_AS_ASCII'] = False  # Коректне відображення кирилиці в JSON
app.config['ENV_NAME'] = APP_ENV

# Каталог для БД створюємо заздалегідь (у контейнері це /app/data)
_database_dir = os.path.dirname(os.path.abspath(app.config['DATABASE']))
os.makedirs(_database_dir, exist_ok=True)

# За Nginx застосунок має довіряти заголовкам X-Forwarded-*
if env_flag('TRUST_PROXY'):
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

# Налаштування Swagger / Flasgger (Рівень 2)
swagger_config = {
    "headers": [],
    "specs": [
        {
            "endpoint": 'apispec_1',
            "route": '/apispec_1.json',
            "rule_filter": lambda rule: True,
            "model_filter": lambda tag: True,
        }
    ],
    "static_url_path": "/flasgger_static",
    "swagger_ui": True,
    "specs_route": "/apidocs/"
}

swagger_template = {
    "swagger": "2.0",
    "info": {
        "title": "Outerwear Shop REST API",
        "description": "Повноцінний REST API для інтернет-магазину верхнього одягу (Лабораторні роботи №5–9).\n\n"
                       "**Виконання завдань:**\n"
                       "- **Рівень 1**: Базовий REST API для ресурсів Products та Feedbacks (JSON, коди 200/201/204/400/404/500).\n"
                       "- **Рівень 2**: Інтерактивна документація Flasgger (Swagger UI) за адресою `/apidocs/`.\n"
                       "- **Рівень 3**: Валідація вхідних даних та версіонування API (`/api/v1` і `/api/v2`).\n"
                       "- **ЛР9**: Поля `stock`, `has_image`, `image_url`; захист залишків на складі.\n\n"
                       "**Розподіл робіт (50% / 50%):**\n"
                       "- **Частина 1 (Виконано)**: Архітектура API, обробка помилок, Swagger UI, ендпоінти Products, Feedbacks, версія API v2 з пагінацією.\n"
                       "- **Частина 2 (Виконано)**: Ендпоінти Orders, Order Items, Coupons, Customers.",
        "version": "1.0.0"
    },
    "basePath": "/",
    "schemes": [
        "http"
    ]
}

swagger = Swagger(app, config=swagger_config, template=swagger_template)

# Реєстрація автоматичного закриття з'єднання з БД після кожного запиту
app.teardown_appcontext(models.close_db)

# Довідник категорій та станів складу доступний у всіх шаблонах
app.jinja_env.globals.update(
    category_meta=category_meta,
    stock_state=stock_state,
    sort_label=sort_label,
)


def product_image_url(product):
    """Повертає URL фото товару з версією (час оновлення).

    Без версії браузер кешує ``/product/<id>/image`` на 7 днів (``immutable``),
    тому після заміни фото користувач бачив старе зображення. Параметр ``v``
    робить URL унікальним для кожної версії фото.
    """
    data = dict(product)
    updated_at = str(data.get('image_updated_at') or '')
    version = ''.join(ch for ch in updated_at if ch.isdigit()) or '0'
    return url_for('shop_bp.product_image', product_id=data['id'], v=version)


app.jinja_env.globals['product_image_url'] = product_image_url


@app.context_processor
def inject_globals():
    """Глобальні змінні шаблонів: лічильник обраного та рік у футері."""
    raw_wishlist = session.get('wishlist', [])
    wishlist_count = len(raw_wishlist) if isinstance(raw_wishlist, list) else 0
    return {'wishlist_count': wishlist_count, 'current_year': 2026}


@app.after_request
def add_security_headers(response):
    """Базові заголовки безпеки для всіх відповідей."""
    response.headers.setdefault('X-Content-Type-Options', 'nosniff')
    response.headers.setdefault('X-Frame-Options', 'SAMEORIGIN')
    response.headers.setdefault('Referrer-Policy', 'strict-origin-when-cross-origin')
    return response

# Реєстрація веб-Blueprint-ів (UI інтерфейс)
app.register_blueprint(feedback_bp)
app.register_blueprint(shop_bp)
app.register_blueprint(wishlist_bp)
app.register_blueprint(admin_bp)

# Реєстрація REST API Blueprint-ів (Лабораторна робота №5)
app.register_blueprint(api_v1_bp)
app.register_blueprint(api_v2_bp)

# ==========================================
# ОБРОБНИКИ ПОМИЛОК У ФОРМАТІ JSON ДЛЯ API
# ==========================================

@app.errorhandler(400)
def handle_bad_request(e):
    if request.path.startswith('/api/'):
        description = getattr(e, 'description', 'Некоректний запит (Bad Request)')
        return jsonify({'error': description, 'status': 400}), 400
    return "Некоректний запит (400)", 400

@app.errorhandler(404)
def handle_not_found(e):
    if request.path.startswith('/api/'):
        return jsonify({'error': 'Запитуваний ресурс не знайдено (Not Found)', 'status': 404}), 404
    return render_template('404.html'), 404

@app.errorhandler(405)
def handle_method_not_allowed(e):
    if request.path.startswith('/api/'):
        return jsonify({'error': 'Метод не дозволений для цього ресурсу (Method Not Allowed)', 'status': 405}), 405
    return "Метод не підтримується (405)", 405

@app.errorhandler(500)
def handle_server_error(e):
    if request.path.startswith('/api/'):
        return jsonify({'error': 'Внутрішня помилка сервера (Internal Server Error)', 'status': 500}), 500
    return "Внутрішня помилка сервера (500)", 500


@app.route('/')
def home():
    """Головна сторінка з новинками, категоріями та останніми відгуками з БД."""
    all_products = models.get_all_products()
    products = all_products[:4]
    feedbacks = models.get_all_feedbacks()[:3]
    categories = models.get_categories_with_counts()
    stats = {
        'products': len(all_products),
        'categories': len(categories),
        'in_stock': sum(1 for p in all_products if p['stock'] > 0),
        'feedbacks': len(models.get_all_feedbacks()),
    }
    raw_wishlist = session.get('wishlist', [])
    wishlist_ids = {int(i) for i in raw_wishlist if str(i).isdigit()} if isinstance(raw_wishlist, list) else set()

    return render_template(
        'home.html',
        products=products,
        feedbacks=feedbacks,
        categories=categories,
        stats=stats,
        wishlist_ids=wishlist_ids,
    )

@app.route('/about')
def about():
    """Сторінка 'Про нас'."""
    return render_template('about.html')


@app.route('/health')
def health():
    """Health check для Docker / оркестратора.

    Перевіряє, що застосунок відповідає та база даних доступна для читання.
    Повертає 200, якщо все гаразд, і 503 — якщо БД недоступна.
    """
    try:
        db = models.get_db()
        db.execute('SELECT 1 FROM products LIMIT 1;').fetchone()
        return jsonify({
            'status': 'ok',
            'database': 'ok',
            'environment': app.config['ENV_NAME'],
        }), 200
    except Exception:
        app.logger.exception('Health check failed: database is unavailable')
        return jsonify({
            'status': 'error',
            'database': 'error',
            'environment': app.config['ENV_NAME'],
        }), 503

@app.route('/api-client')
@app.route('/lab06')
def api_client():
    """Сторінка клієнтської частини (Frontend + Fetch REST API) для Лабораторної роботи №6."""
    return render_template('api_client.html')

@app.route('/todo-lab06')
def todo_lab06():
    """Інструкція для напарника (Частина 2)."""
    file_path = os.path.join(app.root_path, 'lab-reports', 'TODO_LAB06_FOR_TEAMMATE.md')
    if not os.path.exists(file_path):
        file_path = os.path.join(app.root_path, 'TODO_LAB06_FOR_TEAMMATE.md')
    if os.path.exists(file_path):
        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read()
        return content, 200, {'Content-Type': 'text/plain; charset=utf-8'}
    return "Файл інструкції не знайдено", 404


@app.route('/todo-lab09')
def todo_lab09():
    """Інструкція для напарника на Лабораторну роботу №9."""
    file_path = os.path.join(app.root_path, 'lab-reports', 'TODO_LAB09_FOR_TEAMMATE.md')
    if os.path.exists(file_path):
        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read()
        return content, 200, {'Content-Type': 'text/plain; charset=utf-8'}
    return "Файл інструкції не знайдено", 404

# Ініціалізація бази даних SQLite при запуску
with app.app_context():
    models.init_db(app)

if __name__ == '__main__':
    app.run(debug=True)
