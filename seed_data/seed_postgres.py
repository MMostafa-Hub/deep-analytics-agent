"""
Populate the retail_analytics PostgreSQL database with realistic demo data.
Run: python seed_data/seed_postgres.py
"""

import os
import random
from datetime import date, timedelta

import psycopg2
from dotenv import load_dotenv

load_dotenv()

POSTGRES_URL = os.environ.get(
    "POSTGRES_URL",
    "postgresql://analytics:analytics123@localhost:5433/retail_analytics",
)

random.seed(42)

# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------

FIRST_NAMES = [
    "James","Mary","John","Patricia","Robert","Jennifer","Michael","Linda",
    "William","Barbara","David","Elizabeth","Richard","Susan","Joseph","Jessica",
    "Thomas","Sarah","Charles","Karen","Christopher","Lisa","Daniel","Nancy",
    "Matthew","Betty","Anthony","Margaret","Mark","Sandra","Donald","Ashley",
    "Steven","Dorothy","Paul","Kimberly","Andrew","Emily","Kenneth","Donna",
    "Joshua","Michelle","Kevin","Carol","Brian","Amanda","George","Melissa",
    "Timothy","Deborah",
]
LAST_NAMES = [
    "Smith","Johnson","Williams","Brown","Jones","Garcia","Miller","Davis",
    "Rodriguez","Martinez","Hernandez","Lopez","Gonzalez","Wilson","Anderson",
    "Thomas","Taylor","Moore","Jackson","Martin","Lee","Perez","Thompson",
    "White","Harris","Sanchez","Clark","Ramirez","Lewis","Robinson","Walker",
    "Young","Allen","King","Wright","Scott","Torres","Nguyen","Hill","Flores",
    "Green","Adams","Nelson","Baker","Hall","Rivera","Campbell","Mitchell",
    "Carter","Roberts",
]
CITIES = [
    ("New York", "US"), ("Los Angeles", "US"), ("Chicago", "US"),
    ("Houston", "US"), ("Phoenix", "US"), ("Philadelphia", "US"),
    ("San Antonio", "US"), ("San Diego", "US"), ("Dallas", "US"),
    ("London", "GB"), ("Manchester", "GB"), ("Birmingham", "GB"),
    ("Toronto", "CA"), ("Vancouver", "CA"), ("Montreal", "CA"),
    ("Sydney", "AU"), ("Melbourne", "AU"), ("Brisbane", "AU"),
    ("Dubai", "AE"), ("Abu Dhabi", "AE"),
]

CATEGORIES = [
    (1, "Electronics", None),
    (2, "Computers",   1),
    (3, "Phones",      1),
    (4, "Clothing",    None),
    (5, "Men's Wear",  4),
    (6, "Women's Wear",4),
    (7, "Home & Garden", None),
    (8, "Furniture",   7),
    (9, "Kitchen",     7),
    (10,"Sports",      None),
]

PRODUCT_TEMPLATES = [
    # (name_template, category_id, base_price)
    ("Laptop Pro {}", 2, 899.99),
    ("Ultrabook {}", 2, 1199.99),
    ("Gaming PC {}", 2, 1499.99),
    ("Wireless Mouse {}", 2, 29.99),
    ("Mechanical Keyboard {}", 2, 89.99),
    ("USB-C Hub {}", 2, 49.99),
    ("Smartphone X{}", 3, 699.99),
    ("Budget Phone {}", 3, 249.99),
    ("Tablet {}\"", 3, 399.99),
    ("Phone Case {}", 3, 14.99),
    ("Screen Protector {}", 3, 9.99),
    ("Wireless Earbuds {}", 1, 79.99),
    ("Smart Watch {}", 1, 199.99),
    ("4K Monitor {}", 1, 349.99),
    ("Webcam {}p", 1, 59.99),
    ("Men's T-Shirt {}", 5, 24.99),
    ("Men's Jeans {}", 5, 59.99),
    ("Men's Jacket {}", 5, 89.99),
    ("Men's Sneakers {}", 5, 79.99),
    ("Women's Dress {}", 6, 69.99),
    ("Women's Blouse {}", 6, 44.99),
    ("Women's Jeans {}", 6, 64.99),
    ("Women's Heels {}", 6, 89.99),
    ("Office Chair {}", 8, 249.99),
    ("Standing Desk {}", 8, 399.99),
    ("Bookshelf {}\"", 8, 129.99),
    ("Coffee Table {}", 8, 179.99),
    ("Coffee Maker {}", 9, 69.99),
    ("Blender {}", 9, 49.99),
    ("Knife Set {}", 9, 59.99),
    ("Yoga Mat {}", 10, 34.99),
    ("Dumbbells {} kg", 10, 44.99),
    ("Running Shoes {}", 10, 89.99),
    ("Resistance Bands {}", 10, 19.99),
]

STATUSES = ["completed", "completed", "completed", "completed", "shipped", "processing", "cancelled"]


def rand_date(start: date, end: date) -> date:
    delta = (end - start).days
    return start + timedelta(days=random.randint(0, delta))


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------

def run():
    conn = psycopg2.connect(POSTGRES_URL)
    conn.autocommit = False
    cur = conn.cursor()

    print("Creating schema…")
    cur.execute("""
        CREATE TABLE IF NOT EXISTS categories (
            id         SERIAL PRIMARY KEY,
            name       VARCHAR(100) NOT NULL,
            parent_id  INTEGER REFERENCES categories(id)
        );
        CREATE TABLE IF NOT EXISTS products (
            id          SERIAL PRIMARY KEY,
            name        VARCHAR(200) NOT NULL,
            category_id INTEGER REFERENCES categories(id),
            price       NUMERIC(10,2) NOT NULL,
            sku         VARCHAR(50) UNIQUE NOT NULL
        );
        CREATE TABLE IF NOT EXISTS customers (
            id         SERIAL PRIMARY KEY,
            name       VARCHAR(150) NOT NULL,
            email      VARCHAR(200) UNIQUE NOT NULL,
            city       VARCHAR(100),
            country    VARCHAR(10),
            join_date  DATE NOT NULL,
            tier       VARCHAR(20) DEFAULT 'bronze' CHECK (tier IN ('bronze','silver','gold'))
        );
        CREATE TABLE IF NOT EXISTS orders (
            id           SERIAL PRIMARY KEY,
            customer_id  INTEGER REFERENCES customers(id),
            order_date   DATE NOT NULL,
            status       VARCHAR(20) NOT NULL,
            total_amount NUMERIC(12,2) DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS order_items (
            id          SERIAL PRIMARY KEY,
            order_id    INTEGER REFERENCES orders(id),
            product_id  INTEGER REFERENCES products(id),
            quantity    INTEGER NOT NULL,
            unit_price  NUMERIC(10,2) NOT NULL
        );
        CREATE TABLE IF NOT EXISTS inventory (
            product_id        INTEGER PRIMARY KEY REFERENCES products(id),
            stock_level       INTEGER NOT NULL DEFAULT 0,
            reorder_point     INTEGER NOT NULL DEFAULT 20,
            last_restocked_at DATE
        );
    """)

    # --- categories ---
    print("Inserting categories…")
    for cat_id, name, parent_id in CATEGORIES:
        cur.execute(
            "INSERT INTO categories (id, name, parent_id) VALUES (%s, %s, %s) "
            "ON CONFLICT (id) DO NOTHING",
            (cat_id, name, parent_id),
        )
    # reset sequence
    cur.execute("SELECT setval('categories_id_seq', (SELECT MAX(id) FROM categories))")

    # --- products (200) ---
    print("Inserting products…")
    products = []
    used_skus: set = set()
    product_id = 1
    while len(products) < 200:
        tmpl = random.choice(PRODUCT_TEMPLATES)
        variant = random.randint(1, 999)
        name = tmpl[0].format(variant)
        cat_id = tmpl[1]
        base = tmpl[2]
        price = round(base * random.uniform(0.8, 1.2), 2)
        sku = f"SKU-{product_id:04d}"
        if sku in used_skus:
            continue
        used_skus.add(sku)
        products.append((product_id, name, cat_id, price, sku))
        cur.execute(
            "INSERT INTO products (id, name, category_id, price, sku) VALUES (%s,%s,%s,%s,%s) "
            "ON CONFLICT (id) DO NOTHING",
            (product_id, name, cat_id, price, sku),
        )
        product_id += 1
    cur.execute("SELECT setval('products_id_seq', (SELECT MAX(id) FROM products))")

    # --- inventory ---
    print("Inserting inventory…")
    for p in products:
        stock = random.randint(0, 200)
        reorder = random.randint(10, 30)
        last_restock = rand_date(date(2024, 1, 1), date(2025, 12, 31))
        cur.execute(
            "INSERT INTO inventory (product_id, stock_level, reorder_point, last_restocked_at) "
            "VALUES (%s,%s,%s,%s) ON CONFLICT (product_id) DO NOTHING",
            (p[0], stock, reorder, last_restock),
        )

    # --- customers (1 000) ---
    print("Inserting customers…")
    customers = []
    used_emails: set = set()
    for i in range(1, 1001):
        first = random.choice(FIRST_NAMES)
        last  = random.choice(LAST_NAMES)
        email = f"{first.lower()}.{last.lower()}{i}@example.com"
        while email in used_emails:
            email = f"{first.lower()}.{last.lower()}{i}_{random.randint(0,99)}@example.com"
        used_emails.add(email)
        city, country = random.choice(CITIES)
        join = rand_date(date(2020, 1, 1), date(2025, 6, 1))
        tier = random.choices(["bronze", "silver", "gold"], weights=[60, 30, 10])[0]
        customers.append((i, f"{first} {last}", email, city, country, join, tier))
        cur.execute(
            "INSERT INTO customers (id, name, email, city, country, join_date, tier) "
            "VALUES (%s,%s,%s,%s,%s,%s,%s) ON CONFLICT (id) DO NOTHING",
            customers[-1],
        )
    cur.execute("SELECT setval('customers_id_seq', (SELECT MAX(id) FROM customers))")

    # --- orders + order_items (10 000 orders, ~3 items each) ---
    print("Inserting orders and order_items…")
    order_id = 1
    item_id  = 1
    for _ in range(10_000):
        customer_id = random.randint(1, 1000)
        order_date  = rand_date(date(2024, 1, 1), date(2026, 6, 1))
        status      = random.choice(STATUSES)
        num_items   = random.randint(1, 5)
        total       = 0.0

        cur.execute(
            "INSERT INTO orders (id, customer_id, order_date, status, total_amount) "
            "VALUES (%s,%s,%s,%s,%s)",
            (order_id, customer_id, order_date, status, 0),
        )

        for _ in range(num_items):
            p = random.choice(products)
            qty   = random.randint(1, 3)
            price = float(p[3]) * random.uniform(0.95, 1.05)
            price = round(price, 2)
            total += qty * price
            cur.execute(
                "INSERT INTO order_items (id, order_id, product_id, quantity, unit_price) "
                "VALUES (%s,%s,%s,%s,%s)",
                (item_id, order_id, p[0], qty, price),
            )
            item_id += 1

        cur.execute(
            "UPDATE orders SET total_amount = %s WHERE id = %s",
            (round(total, 2), order_id),
        )
        order_id += 1

    cur.execute("SELECT setval('orders_id_seq', (SELECT MAX(id) FROM orders))")
    cur.execute("SELECT setval('order_items_id_seq', (SELECT MAX(id) FROM order_items))")

    conn.commit()
    print("PostgreSQL seeding complete ✓")
    cur.close()
    conn.close()


if __name__ == "__main__":
    run()
