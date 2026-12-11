import sqlite3
from flask import g, current_app
from services.validation import calculate_order_totals
from services.images import generate_demo_image

def get_db():
    """Отримує з'єднання з базою даних для поточного контексту запиту."""
    if 'db' not in g:
        g.db = sqlite3.connect(
            current_app.config['DATABASE'],
            detect_types=sqlite3.PARSE_DECLTYPES
        )
        g.db.row_factory = sqlite3.Row
        # Обов'язково вмикаємо перевірку зовнішніх ключів для SQLite
        g.db.execute('PRAGMA foreign_keys = ON;')
        # Продуктивність і стійкість під навантаженням (ЛР9):
        # WAL дозволяє читачам не блокувати запис, busy_timeout згладжує піки.
        g.db.execute('PRAGMA journal_mode = WAL;')
        g.db.execute('PRAGMA busy_timeout = 5000;')
    return g.db

def close_db(e=None):
    """Закриває з'єднання з базою даних після завершення запиту."""
    db = g.pop('db', None)
    if db is not None:
        db.close()

def init_db(app):
    """Ініціалізує таблиці бази даних та заповнює початковими даними."""
    with app.app_context():
        db = get_db()
        cursor = db.cursor()

        # 1. Таблиця відгуків (Рівень 1)
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS feedbacks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT NOT NULL,
                message TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        ''')

        # 2. Таблиця товарів (Рівень 1)
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                category TEXT NOT NULL,
                price REAL NOT NULL,
                description TEXT,
                stock INTEGER NOT NULL DEFAULT 10,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        ''')

        # 2.1. Зображення товарів (Лабораторна робота №9).
        # Зберігаємо в SQLite, щоб backup/volume автоматично покривали і фото.
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS product_images (
                product_id INTEGER PRIMARY KEY,
                data BLOB NOT NULL,
                mimetype TEXT NOT NULL,
                width INTEGER,
                height INTEGER,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE
            );
        ''')

        # Міграція для баз, створених до ЛР9: додаємо колонку stock
        cursor.execute('PRAGMA table_info(products);')
        product_columns = {row[1] for row in cursor.fetchall()}
        if 'stock' not in product_columns:
            cursor.execute(
                'ALTER TABLE products ADD COLUMN stock INTEGER NOT NULL DEFAULT 10;'
            )

        # 3. Таблиця клієнтів (Рівень 2 - Предметна область магазину)
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS customers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT NOT NULL,
                phone TEXT,
                address TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        ''')

        # 4. Таблиця замовлень (Частина 2 - Реалізація напарника)
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                customer_id INTEGER,
                customer_name TEXT NOT NULL,
                customer_phone TEXT NOT NULL,
                customer_address TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'Нове',
                total_price REAL NOT NULL,
                coupon_code TEXT,
                discount_amount REAL DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (customer_id) REFERENCES customers(id) ON DELETE SET NULL
            );
        ''')

        # 5. Таблиця зв'язку замовлень і товарів (Many-to-Many)
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS order_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                order_id INTEGER NOT NULL,
                product_id INTEGER NOT NULL,
                quantity INTEGER NOT NULL DEFAULT 1,
                price REAL NOT NULL,
                FOREIGN KEY (order_id) REFERENCES orders(id) ON DELETE CASCADE,
                FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE
            );
        ''')

        # Індекси для частих фільтрів і сортувань (ЛР9).
        # SQLite не створює індекси для зовнішніх ключів автоматично.
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_products_category ON products(category);')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_products_price ON products(price);')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_products_stock ON products(stock);')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_order_items_order ON order_items(order_id);')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_orders_status ON orders(status);')

        # 6. Таблиця промокодів (Рівень 3 - Додаткова функція №2)
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS coupons (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                code TEXT NOT NULL UNIQUE,
                discount_percent INTEGER NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        ''')

        # Заповнення початковими товарами, якщо таблиця пуста
        cursor.execute('SELECT COUNT(*) FROM products;')
        if cursor.fetchone()[0] == 0:
            initial_products = [
                ('Зимова куртка-пуховик', 'Куртки', 3200, 'Теплий пуховик з водовідштовхувальної тканини.'),
                ('Демісезонна куртка', 'Куртки', 2400, 'Зручна вітрозахисна куртка на весну та осінь.'),
                ('Шкіряна куртка', 'Куртки', 5800, 'Стильна куртка з натуральної шкіри.'),
                ('Джинсова куртка', 'Куртки', 1900, 'Класична джинсовка з міцного деніму.'),
                ('Бомбер', 'Куртки', 2100, 'Молодіжний легкий бомбер на блискавці.'),
                ('Класичне пальто', 'Пальта', 4500, 'Елегантне двобортне пальто прямого крою.'),
                ('Вовняне пальто оверсайз', 'Пальта', 5200, 'Тепле затишне пальто з натуральної вовни.'),
                ('Тренч', 'Пальта', 3900, 'Класичний бежевий тренчкот.'),
                ('Пальто-кокон', 'Пальта', 4800, 'Об\'ємне пальто вільного силуету.'),
                ('Вітровка', 'Легкий верхній одяг', 1800, 'Ультралегка вітровка для пробіжок та прогулянок.'),
                ('Дощовик', 'Легкий верхній одяг', 1500, 'Непромокальний стильний плащ-дощовик.'),
                ('Софтшелл', 'Легкий верхній одяг', 2300, 'Функціональна мембранна куртка.'),
                ('Жилет утеплений', 'Жилети', 1700, 'Зручний жилет на синтепоні для прохолодних днів.'),
                ('Жилет пуховий', 'Жилети', 2000, 'Легкий та теплий жилет з пуховим наповнювачем.'),
                ('Парка з капюшоном', 'Парки', 4100, 'Подовжена куртка-парка з глибоким капюшоном.'),
                ('Парка зимова з хутром', 'Парки', 4900, 'Зимова утеплена парка з натуральним хутром.'),
                ('Анорак', 'Парки', 2600, 'Куртка-анорак з великою кишенею-кенгуру.'),
                ('Дублянка', 'Зимовий одяг', 7500, 'Тепла натуральна дублянка високої якості.'),
                ('Шуба штучна', 'Зимовий одяг', 6200, 'Модна еко-шуба з м\'якого штучного хутра.'),
                ('Куртка гірськолижна', 'Спортивний одяг', 5400, 'Професійна гірськолижна куртка зі снігозахистом.')
            ]
            cursor.executemany(
                'INSERT INTO products (name, category, price, description) VALUES (?, ?, ?, ?)',
                initial_products
            )

        # Демонстраційні зображення (ЛР9): генеруємо градієнтні постери для
        # товарів без фото, щоб каталог одразу виглядав наповненим.
        # У тестах пропускаємо — там важлива швидкість, а не картинки.
        if not app.config.get('TESTING'):
            cursor.execute('SELECT COUNT(*) FROM product_images;')
            if cursor.fetchone()[0] == 0:
                for row in cursor.execute('SELECT id, category FROM products;').fetchall():
                    data, width, height = generate_demo_image(row['id'], row['category'])
                    cursor.execute('''
                        INSERT OR IGNORE INTO product_images
                            (product_id, data, mimetype, width, height)
                        VALUES (?, ?, 'image/jpeg', ?, ?);
                    ''', (row['id'], data, width, height))

        # Заповнення тестовими клієнтами, якщо таблиця пуста
        cursor.execute('SELECT COUNT(*) FROM customers;')
        if cursor.fetchone()[0] == 0:
            initial_customers = [
                ('Олександр Коваленко', 'oleksandr@example.com', '+380501234567', 'м. Київ, вул. Хрещатик, 1'),
                ('Марія Шевченко', 'maria@example.com', '+380679876543', 'м. Львів, вул. Городоцька, 15'),
                ('Іван Бондаренко', 'ivan@example.com', '+380931112233', 'м. Одеса, вул. Дерибасівська, 8')
            ]
            cursor.executemany(
                'INSERT INTO customers (name, email, phone, address) VALUES (?, ?, ?, ?)',
                initial_customers
            )

        # Заповнення тестовим відгуком, якщо таблиця пуста
        cursor.execute('SELECT COUNT(*) FROM feedbacks;')
        if cursor.fetchone()[0] == 0:
            cursor.execute(
                'INSERT INTO feedbacks (name, email, message) VALUES (?, ?, ?)',
                ('Марія Шевченко', 'maria@example.com', 'Чудовий магазин! Замовляла пальто оверсайз — якість перевершила очікування!')
            )

        # Заповнення початковими промокодами (Рівень 3)
        cursor.execute('SELECT COUNT(*) FROM coupons;')
        if cursor.fetchone()[0] == 0:
            initial_coupons = [
                ('SALE10', 10),
                ('WARM20', 20),
                ('WINTER15', 15),
                ('VIP30', 30)
            ]
            cursor.executemany(
                'INSERT INTO coupons (code, discount_percent) VALUES (?, ?)',
                initial_coupons
            )

        # Заповнення тестовими замовленнями (Частина 2)
        cursor.execute('SELECT COUNT(*) FROM orders;')
        if cursor.fetchone()[0] == 0:
            # Замовлення 1: Олександр Коваленко
            cursor.execute('''
                INSERT INTO orders (customer_id, customer_name, customer_phone, customer_address, status, total_price, coupon_code, discount_amount)
                VALUES (1, 'Олександр Коваленко', '+380501234567', 'м. Київ, вул. Хрещатик, 1', 'В обробці', 3200.0, NULL, 0);
            ''')
            order_id_1 = cursor.lastrowid
            cursor.execute('''
                INSERT INTO order_items (order_id, product_id, quantity, price)
                VALUES (?, 1, 1, 3200.0);
            ''', (order_id_1,))

            # Замовлення 2: Марія Шевченко (зі знижкою за промокодом SALE10)
            cursor.execute('''
                INSERT INTO orders (customer_id, customer_name, customer_phone, customer_address, status, total_price, coupon_code, discount_amount)
                VALUES (2, 'Марія Шевченко', '+380679876543', 'м. Львів, вул. Городоцька, 15', 'Нове', 4680.0, 'SALE10', 520.0);
            ''')
            order_id_2 = cursor.lastrowid
            cursor.execute('''
                INSERT INTO order_items (order_id, product_id, quantity, price)
                VALUES (?, 7, 1, 5200.0);
            ''', (order_id_2,))

        db.commit()

# --- ФУНКЦІЇ ДЛЯ РОБОТИ З ВІДГУКАМИ (FEEDBACK CRUD) ---
def get_all_feedbacks():
    db = get_db()
    return db.execute('SELECT * FROM feedbacks ORDER BY created_at DESC, id DESC;').fetchall()

def add_feedback(name, email, message):
    db = get_db()
    cursor = db.execute(
        'INSERT INTO feedbacks (name, email, message) VALUES (?, ?, ?);',
        (name, email, message)
    )
    db.commit()
    return cursor.lastrowid

def delete_feedback(feedback_id):
    db = get_db()
    db.execute('DELETE FROM feedbacks WHERE id = ?;', (feedback_id,))
    db.commit()

# --- ФУНКЦІЇ ДЛЯ РОБОТИ З ТОВАРАМИ (PRODUCTS CRUD) ---

# Білий список сортувань: рядок SQL ніколи не формується з даних користувача.
PRODUCT_SORTS = {
    'newest': 'p.id DESC',
    'price_asc': 'p.price ASC, p.id DESC',
    'price_desc': 'p.price DESC, p.id DESC',
    'name_asc': 'p.name COLLATE NOCASE ASC',
    'stock_desc': 'p.stock DESC, p.id DESC',
}

# Спільний SELECT: одразу повертає ознаку наявності зображення,
# щоб шаблони не робили окремий запит на кожну картку товару.
_PRODUCT_SELECT = '''
    SELECT p.*,
           CASE WHEN pi.product_id IS NULL THEN 0 ELSE 1 END AS has_image,
           pi.updated_at AS image_updated_at
    FROM products p
    LEFT JOIN product_images pi ON pi.product_id = p.id
'''

def get_all_products(category=None, search=None, sort='newest', in_stock_only=False):
    """Повертає товари з фільтрами, пошуком, сортуванням і ознакою фото."""
    db = get_db()
    query = _PRODUCT_SELECT + ' WHERE 1=1'
    params = []

    if category and category != 'all':
        query += ' AND p.category = ?'
        params.append(category)

    if search:
        query += ' AND (p.name LIKE ? OR p.description LIKE ?)'
        search_pattern = f'%{search}%'
        params.extend([search_pattern, search_pattern])

    if in_stock_only:
        query += ' AND p.stock > 0'

    query += ' ORDER BY ' + PRODUCT_SORTS.get(sort, PRODUCT_SORTS['newest']) + ';'
    return db.execute(query, params).fetchall()

def get_product_by_id(product_id):
    db = get_db()
    return db.execute(
        _PRODUCT_SELECT + ' WHERE p.id = ?;', (product_id,)
    ).fetchone()

def add_product(name, category, price, description, stock=10):
    db = get_db()
    cursor = db.execute(
        'INSERT INTO products (name, category, price, description, stock) VALUES (?, ?, ?, ?, ?);',
        (name, category, price, description, int(stock))
    )
    db.commit()
    return cursor.lastrowid

def update_product(product_id, name, category, price, description, stock=None):
    """Оновлює товар. Якщо ``stock`` не передано, залишає поточний залишок."""
    db = get_db()
    if stock is None:
        cursor = db.execute(
            'UPDATE products SET name = ?, category = ?, price = ?, description = ? WHERE id = ?;',
            (name, category, price, description, product_id)
        )
    else:
        cursor = db.execute(
            'UPDATE products SET name = ?, category = ?, price = ?, description = ?, stock = ? WHERE id = ?;',
            (name, category, price, description, int(stock), product_id)
        )
    db.commit()
    return cursor.rowcount > 0

def delete_product(product_id):
    db = get_db()
    db.execute('DELETE FROM products WHERE id = ?;', (product_id,))
    db.commit()

def get_categories():
    db = get_db()
    rows = db.execute('SELECT DISTINCT category FROM products ORDER BY category;').fetchall()
    return [row['category'] for row in rows]

def get_categories_with_counts():
    """Категорії разом із кількістю товарів та кількістю позицій у наявності."""
    db = get_db()
    return db.execute('''
        SELECT category,
               COUNT(*) AS total,
               SUM(CASE WHEN stock > 0 THEN 1 ELSE 0 END) AS in_stock
        FROM products
        GROUP BY category
        ORDER BY total DESC, category ASC;
    ''').fetchall()

def get_low_stock_products(threshold=3):
    """Товари, яких залишилось мало (для дашборда адмінки)."""
    db = get_db()
    return db.execute(
        'SELECT * FROM products WHERE stock <= ? ORDER BY stock ASC, name ASC;',
        (int(threshold),)
    ).fetchall()

# --- ЗОБРАЖЕННЯ ТОВАРІВ (Лабораторна робота №9) ---
def get_product_image(product_id):
    """Повертає BLOB зображення товару або ``None``."""
    db = get_db()
    return db.execute(
        'SELECT product_id, data, mimetype, width, height, updated_at '
        'FROM product_images WHERE product_id = ?;',
        (product_id,)
    ).fetchone()

def set_product_image(product_id, data, mimetype, width, height):
    """Створює або замінює зображення товару (UPSERT)."""
    db = get_db()
    db.execute('''
        INSERT INTO product_images (product_id, data, mimetype, width, height, updated_at)
        VALUES (?, ?, ?, ?, ?, strftime('%Y-%m-%d %H:%M:%f', 'now'))
        ON CONFLICT(product_id) DO UPDATE SET
            data = excluded.data,
            mimetype = excluded.mimetype,
            width = excluded.width,
            height = excluded.height,
            updated_at = strftime('%Y-%m-%d %H:%M:%f', 'now');
    ''', (product_id, data, mimetype, width, height))
    db.commit()

def delete_product_image(product_id):
    db = get_db()
    cursor = db.execute('DELETE FROM product_images WHERE product_id = ?;', (product_id,))
    db.commit()
    return cursor.rowcount > 0

# --- ФУНКЦІЇ ДЛЯ РОБОТИ З КЛІЄНТАМИ (CUSTOMERS - Рівень 2) ---
def get_all_customers():
    db = get_db()
    return db.execute('SELECT * FROM customers ORDER BY created_at DESC;').fetchall()

def add_customer(name, email, phone, address):
    db = get_db()
    cursor = db.execute(
        'INSERT INTO customers (name, email, phone, address) VALUES (?, ?, ?, ?);',
        (name, email, phone, address)
    )
    db.commit()
    return cursor.lastrowid

def delete_customer(customer_id):
    db = get_db()
    db.execute('DELETE FROM customers WHERE id = ?;', (customer_id,))
    db.commit()

# --- ФУНКЦІЇ ДЛЯ РОБОТИ ІЗ ЗАМОВЛЕННЯМИ (ORDERS & ORDER_ITEMS - Частина 2) ---
def create_order(name, phone, address, items, coupon_code=None, customer_id=None):
    """
    Створює нове замовлення, розраховує підсумкову вартість з урахуванням промокоду,
    зберігає зв'язані позиції в order_items (Many-to-Many) та фіксує транзакцію.

    Безпека: ціна й наявність беруться виключно з бази даних, а не з тіла
    запиту. Якщо товару не існує або його не вистачає на складі, піднімається
    ``ValueError`` з повідомленням для користувача.
    """
    db = get_db()
    cursor = db.cursor()

    # 1. Нормалізуємо позиції за даними БД (захист від підміни ціни клієнтом)
    normalized_items = []
    for item in items or []:
        product = db.execute(
            'SELECT id, name, price, stock FROM products WHERE id = ?;',
            (int(item['product_id']),)
        ).fetchone()
        if not product:
            raise ValueError(f'Товар #{item["product_id"]} не знайдено.')

        try:
            quantity = int(item['quantity'])
        except (TypeError, ValueError):
            raise ValueError('Кількість товару має бути цілим числом.') from None
        if quantity <= 0:
            raise ValueError('Кількість товару має бути більшою за нуль.')

        if quantity > product['stock']:
            raise ValueError(
                f'Недостатньо товару «{product["name"]}» на складі '
                f'(доступно {product["stock"]} шт.).'
            )

        normalized_items.append({
            'product_id': product['id'],
            'quantity': quantity,
            'price': float(product['price']),
        })

    if not normalized_items:
        raise ValueError('Замовлення має містити хоча б один товар.')

    # 2. Спроба зв'язати з наявним клієнтом за телефоном, якщо customer_id не передано явно
    if not customer_id and phone:
        cust = db.execute('SELECT id FROM customers WHERE phone = ?;', (phone.strip(),)).fetchone()
        if cust:
            customer_id = cust['id']

    discount_percent = 0.0
    applied_coupon = None

    if coupon_code:
        coupon = get_coupon(coupon_code)
        if coupon:
            applied_coupon = coupon['code']
            discount_percent = coupon['discount_percent']

    totals = calculate_order_totals(normalized_items, discount_percent)
    total_price = totals['total_price']
    discount_amount = totals['discount_amount']

    cursor.execute('''
        INSERT INTO orders (customer_id, customer_name, customer_phone, customer_address, status, total_price, coupon_code, discount_amount)
        VALUES (?, ?, ?, ?, 'Нове', ?, ?, ?);
    ''', (customer_id, name.strip(), phone.strip(), address.strip(), total_price, applied_coupon, discount_amount))

    order_id = cursor.lastrowid

    for item in normalized_items:
        cursor.execute('''
            INSERT INTO order_items (order_id, product_id, quantity, price)
            VALUES (?, ?, ?, ?);
        ''', (order_id, item['product_id'], item['quantity'], item['price']))
        cursor.execute(
            'UPDATE products SET stock = stock - ? WHERE id = ?;',
            (item['quantity'], item['product_id'])
        )

    db.commit()
    return order_id


def get_all_orders():
    """Повертає список усіх замовлень у зворотному хронологічному порядку."""
    db = get_db()
    return db.execute('SELECT * FROM orders ORDER BY created_at DESC;').fetchall()

def get_order_by_id(order_id):
    """Повертає інформацію про конкретне замовлення."""
    db = get_db()
    return db.execute('SELECT * FROM orders WHERE id = ?;', (order_id,)).fetchone()

def get_order_details(order_id):
    """
    Повертає кортеж (order, items):
    order: запис із таблиці orders
    items: список позицій із order_items з приєднаними назвами та категоріями з products
    """
    db = get_db()
    order = db.execute('SELECT * FROM orders WHERE id = ?;', (order_id,)).fetchone()
    if not order:
        return None, []
    items = db.execute('''
        SELECT oi.*, p.name AS product_name, p.category AS product_category
        FROM order_items oi
        JOIN products p ON oi.product_id = p.id
        WHERE oi.order_id = ?;
    ''', (order_id,)).fetchall()
    return order, items

def update_order_status(order_id, new_status):
    """Оновлює статус замовлення та коригує залишки на складі.

    * Перехід у «Скасовано» повертає зарезервовані одиниці товару.
    * Повернення зі «Скасовано» в активний статус знову списує залишки
      (якщо товару не вистачає — піднімається ``ValueError``).
    """
    db = get_db()
    order = db.execute('SELECT * FROM orders WHERE id = ?;', (order_id,)).fetchone()
    if not order:
        return False

    old_status = order['status']
    if old_status == new_status:
        return True

    items = db.execute(
        'SELECT product_id, quantity FROM order_items WHERE order_id = ?;',
        (order_id,)
    ).fetchall()

    if new_status == 'Скасовано' and old_status != 'Скасовано':
        for item in items:
            db.execute(
                'UPDATE products SET stock = stock + ? WHERE id = ?;',
                (item['quantity'], item['product_id'])
            )
    elif old_status == 'Скасовано' and new_status != 'Скасовано':
        for item in items:
            product = db.execute(
                'SELECT name, stock FROM products WHERE id = ?;',
                (item['product_id'],)
            ).fetchone()
            if product and product['stock'] < item['quantity']:
                raise ValueError(
                    f'Недостатньо товару «{product["name"]}» на складі '
                    f'(потрібно {item["quantity"]}, доступно {product["stock"]}).'
                )
        for item in items:
            db.execute(
                'UPDATE products SET stock = stock - ? WHERE id = ?;',
                (item['quantity'], item['product_id'])
            )

    db.execute('UPDATE orders SET status = ? WHERE id = ?;', (new_status, order_id))
    db.commit()
    return True


def delete_order(order_id):
    """Видаляє замовлення (order_items каскадно видаляються СКБД завдяки ON DELETE CASCADE)."""
    db = get_db()
    db.execute('DELETE FROM orders WHERE id = ?;', (order_id,))
    db.commit()

def get_orders_by_phone(phone):
    """Пошук усіх замовлень за номером телефону (для відстеження клієнтом)."""
    db = get_db()
    clean = phone.strip()
    return db.execute(
        'SELECT * FROM orders WHERE customer_phone LIKE ? ORDER BY created_at DESC;',
        (f'%{clean}%',)
    ).fetchall()

# --- ФУНКЦІЇ ДЛЯ РОБОТИ З ПРОМОКОДАМИ (COUPONS - Рівень 3) ---
def get_coupon(code):
    """Знаходить промокод за кодом (без урахування регістру символів)."""
    if not code:
        return None
    db = get_db()
    return db.execute('SELECT * FROM coupons WHERE UPPER(code) = UPPER(?);', (code.strip(),)).fetchone()

def get_all_coupons():
    """Повертає перелік усіх діючих промокодів."""
    db = get_db()
    return db.execute('SELECT * FROM coupons ORDER BY id ASC;').fetchall()

def add_coupon(code, discount_percent):
    """Створює новий промокод."""
    db = get_db()
    cursor = db.execute(
        'INSERT INTO coupons (code, discount_percent) VALUES (?, ?);',
        (code.strip().upper(), int(discount_percent))
    )
    db.commit()
    return cursor.lastrowid

def delete_coupon(coupon_id):
    """Видаляє промокод за його ID."""
    db = get_db()
    db.execute('DELETE FROM coupons WHERE id = ?;', (coupon_id,))
    db.commit()
