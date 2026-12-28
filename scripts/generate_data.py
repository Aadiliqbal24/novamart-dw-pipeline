"""Generate deterministic, deliberately dirty sample data into novamart_oltp."""
import os
import random
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

import mysql.connector
from dotenv import load_dotenv
from faker import Faker

SEED = 42
fake = Faker()
Faker.seed(SEED)
random.seed(SEED)

# Fixed dates keep every run identical: 18 full months of orders.
ORDER_START = date(2025, 6, 1)
ORDER_END = date(2026, 11, 30)

N_CUSTOMERS, N_ORDERS = 250, 800
NULL_EMAIL_RATE, MESSY_TEXT_RATE = 0.08, 0.10
DUPLICATE_RATE, NEGATIVE_DISCOUNT_RATE = 0.03, 0.02

# category: (department, min price, max price, products)
CATALOG = {
    "Electronics": ("Technology", 25, 1200, ["Smart Phone", "Laptop", "Wireless Earbuds", "Bluetooth Speaker", "Smart Watch", "Tablet", "Monitor", "Keyboard", "Camera", "Power Bank"]),
    "Apparel": ("Fashion", 8, 150, ["Cotton Shirt", "Denim Jeans", "Summer Dress", "Hooded Sweatshirt", "Rain Jacket", "Running Shorts", "Wool Sweater", "Formal Trousers", "Graphic Tee", "Winter Coat"]),
    "Home & Kitchen": ("Home", 10, 450, ["Coffee Maker", "Blender", "Air Fryer", "Cookware Set", "Vacuum Cleaner", "Toaster", "Knife Set", "Bed Sheet Set", "Desk Lamp", "Microwave Oven"]),
    "Groceries": ("Food", 5, 40, ["Basmati Rice", "Olive Oil", "Ground Coffee", "Green Tea", "Almonds", "Honey", "Whole Wheat Pasta", "Breakfast Oats", "Dark Chocolate", "Mixed Spices"]),
    "Sports": ("Lifestyle", 10, 600, ["Yoga Mat", "Cricket Bat", "Football", "Tennis Racket", "Dumbbell Set", "Cycling Helmet", "Camping Tent", "Skipping Rope", "Exercise Bike", "Badminton Kit"]),
    "Beauty": ("Lifestyle", 5, 120, ["Face Wash", "Body Lotion", "Sunscreen", "Lipstick", "Shampoo", "Conditioner", "Perfume", "Face Serum", "Hair Oil", "Makeup Brush Set"]),
    "Toys": ("Lifestyle", 6, 180, ["Building Blocks", "Board Game", "Toy Car", "Puzzle", "Plush Bear", "Art Kit", "Robot Kit", "Doll House", "Kite", "Science Set"]),
    "Books & Stationery": ("Education", 5, 80, ["Notebook Pack", "Fountain Pen", "Desk Planner", "Sketch Book", "Story Collection", "Cook Book", "Marker Set", "School Bag", "Calculator", "World Atlas"]),
}

REGION_CITIES = {
    "North": ["Chicago", "Minneapolis", "Detroit"],
    "South": ["Austin", "Atlanta", "Miami"],
    "East": ["New York", "Boston", "Philadelphia"],
    "West": ["Seattle", "Denver", "San Diego"],
}
STORE_TYPES = ["Flagship", "Express", "Online"]


def messy(text):
    """Return text with bad casing and stray whitespace."""
    return random.choice([f"  {text.lower()}  ", f"{text.upper()} ", f" {text.lower()}"])


def make_messy(rows, column, rate):
    """Corrupt an exact share of rows in the given column."""
    for i in random.sample(range(len(rows)), round(len(rows) * rate)):
        rows[i][column] = messy(rows[i][column])


def build_data():
    categories = [(i, name, spec[0]) for i, (name, spec) in enumerate(CATALOG.items(), 1)]

    stores = []
    for region, cities in REGION_CITIES.items():
        for city, store_type in zip(cities, STORE_TYPES):
            stores.append((len(stores) + 1, f"NovaMart {city} {store_type}", city,
                           region, fake.name(), store_type))

    products = []
    for category_id, (_, low, high, names) in enumerate(CATALOG.values(), 1):
        for name in names:
            products.append([len(products) + 1, name, category_id,
                             round(random.uniform(low, high), 2)])
    make_messy(products, 1, MESSY_TEXT_RATE)

    customers = []
    for i in range(1, N_CUSTOMERS + 1):
        signup = fake.date_between(start_date=date(2023, 1, 1),
                                   end_date=ORDER_START - timedelta(days=1))
        customers.append([i, fake.name(), fake.unique.email(), fake.city(),
                          random.choices(["Standard", "Silver", "Gold"], [6, 3, 1])[0], signup])
    make_messy(customers, 1, MESSY_TEXT_RATE)
    for i in random.sample(range(N_CUSTOMERS), round(N_CUSTOMERS * NULL_EMAIL_RATE)):
        customers[i][2] = None

    # Duplicates: same details, new customer_id
    originals = random.sample([c for c in customers if c[2]],
                              round(N_CUSTOMERS * DUPLICATE_RATE))
    for original in originals:
        customers.append([len(customers) + 1, *original[1:]])

    days = (ORDER_END - ORDER_START).days
    order_times = sorted(
        datetime.combine(ORDER_START + timedelta(days=random.randint(0, days)),
                         datetime.min.time())
        + timedelta(hours=random.randint(8, 21), minutes=random.randint(0, 59))
        for _ in range(N_ORDERS)
    )
    orders = [(i, random.randint(1, len(customers)), random.randint(1, len(stores)), when)
              for i, when in enumerate(order_times, 1)]

    items = []
    for order_id, *_ in orders:
        for product in random.sample(products, random.randint(1, 5)):
            quantity = random.randint(1, 10)
            price = product[3]
            rate = random.choice([0, 0, 0, 0.05, 0.10, 0.15])
            items.append([len(items) + 1, order_id, product[0], quantity, price,
                          round(quantity * price * rate, 2)])
    for i in random.sample(range(len(items)), round(len(items) * NEGATIVE_DISCOUNT_RATE)):
        items[i][5] = -round(random.uniform(1, 25), 2)

    return {"Categories": categories, "Stores": stores, "Products": products,
            "Customers": customers, "Orders": orders, "Order_Items": items}


INSERTS = {  # parent-to-child order
    "Categories": "INSERT INTO Categories VALUES (%s,%s,%s)",
    "Stores": "INSERT INTO Stores VALUES (%s,%s,%s,%s,%s,%s)",
    "Products": "INSERT INTO Products VALUES (%s,%s,%s,%s)",
    "Customers": "INSERT INTO Customers VALUES (%s,%s,%s,%s,%s,%s)",
    "Orders": "INSERT INTO Orders VALUES (%s,%s,%s,%s)",
    "Order_Items": "INSERT INTO Order_Items VALUES (%s,%s,%s,%s,%s,%s)",
}


def main():
    load_dotenv(Path(__file__).resolve().parents[1] / ".env")
    data = build_data()
    conn = None
    try:
        conn = mysql.connector.connect(
            host=os.getenv("DB_HOST", "localhost"),
            port=int(os.getenv("DB_PORT", "3306")),
            user=os.environ["DB_USER"],
            password=os.environ["DB_PASSWORD"],
            database=os.getenv("OLTP_DB", "novamart_oltp"),
        )
        cursor = conn.cursor()
        conn.start_transaction()
        for table in reversed(list(INSERTS)):  # children first
            cursor.execute(f"DELETE FROM {table}")
        for table, sql in INSERTS.items():
            cursor.executemany(sql, [tuple(row) for row in data[table]])
            print(f"{table:<12} {len(data[table]):>5} rows")
        conn.commit()
        cursor.close()
        print("Data generation complete.")
    except KeyError as exc:
        sys.exit(f"Missing setting {exc} in .env")
    except mysql.connector.Error as exc:
        if conn:
            conn.rollback()
        sys.exit(f"Database error: {exc}")
    finally:
        if conn:
            conn.close()


if __name__ == "__main__":
    main()
