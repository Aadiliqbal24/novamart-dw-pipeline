"""ETL jobs for the four dimension tables."""
from datetime import date, timedelta

import pandas as pd

from .base_etl import BaseETL

UNKNOWN_EMAIL = "unknown@novamart.local"


def clean_text(value):
    """Trim, collapse repeated spaces and convert to Title Case."""
    return " ".join(value.split()).title()


class CustomerETL(BaseETL):
    """Customer dimension: cleansing, deduplication and SCD Type 2."""

    SQL = "SELECT * FROM Customers ORDER BY customer_id"

    @staticmethod
    def clean_row(row):
        email = (row["email"] or "").strip().lower() or UNKNOWN_EMAIL
        return {**row, "full_name": clean_text(row["full_name"]),
                "email": email, "city": " ".join(row["city"].split())}

    @staticmethod
    def deduplicate(rows):
        """Return unique rows and a map of every customer_id to the id that was kept.

        Rows without an email are matched on name, city and signup date,
        because the shared placeholder email cannot identify a person.
        """
        survivors, id_map = {}, {}
        for row in rows:
            key = (row["full_name"], row["email"])
            if row["email"] == UNKNOWN_EMAIL:
                key += (row["city"], row["signup_date"])
            kept = survivors.setdefault(key, row)
            id_map[row["customer_id"]] = kept["customer_id"]
        return list(survivors.values()), id_map

    def extract(self):
        return self.db.fetch_all("oltp", self.SQL)

    def transform(self, rows):
        cleaned = [self.clean_row(row) for row in rows]
        self.cleaned = sum(old != new for old, new in zip(rows, cleaned))
        imputed = sum(row["email"] == UNKNOWN_EMAIL for row in cleaned)
        unique, _ = self.deduplicate(cleaned)
        self.logger.info("NULL emails imputed: %d", imputed)
        self.logger.info("Duplicate customers merged: %d", len(cleaned) - len(unique))
        return unique

    def load(self, rows):
        today = date.today()
        new = changed = unchanged = 0
        insert = """INSERT INTO Dim_Customer (customer_id, full_name, email, city,
                    loyalty_tier, signup_date, effective_date)
                    VALUES (%s,%s,%s,%s,%s,%s,%s)"""
        with self.db.cursor("dw") as cursor:
            cursor.execute("SELECT * FROM Dim_Customer WHERE is_current = TRUE")
            current = {row["customer_id"]: row for row in cursor.fetchall()}
            for row in rows:
                old = current.get(row["customer_id"])
                values = [row["customer_id"], row["full_name"], row["email"],
                          row["city"], row["loyalty_tier"], row["signup_date"]]
                if old is None:
                    cursor.execute(insert, values + [date(1900, 1, 1)])
                    new += 1
                    continue
                history = (old["city"], old["loyalty_tier"]) != (row["city"], row["loyalty_tier"])
                overwrite = any(old[c] != row[c] for c in ("full_name", "email", "signup_date"))
                if overwrite:  # Type 1 attributes: update every version
                    cursor.execute(
                        """UPDATE Dim_Customer SET full_name=%s, email=%s, signup_date=%s
                           WHERE customer_id=%s""",
                        (row["full_name"], row["email"], row["signup_date"], row["customer_id"]))
                if history:  # Type 2 attributes: keep the old version
                    if old["effective_date"] == today:
                        cursor.execute(
                            "UPDATE Dim_Customer SET city=%s, loyalty_tier=%s WHERE customer_key=%s",
                            (row["city"], row["loyalty_tier"], old["customer_key"]))
                    else:
                        cursor.execute(
                            """UPDATE Dim_Customer SET expiry_date=%s, is_current=FALSE
                               WHERE customer_key=%s""",
                            (today - timedelta(days=1), old["customer_key"]))
                        cursor.execute(insert, values + [today])
                if history or overwrite:
                    changed += 1
                else:
                    unchanged += 1
        self.logger.info("SCD result: %d new, %d changed, %d unchanged", new, changed, unchanged)
        return new + changed


class ProductETL(BaseETL):
    """Product dimension with category details (SCD Type 1)."""

    def extract(self):
        return self.db.fetch_all("oltp", """
            SELECT p.product_id, p.product_name, p.category_id,
                   c.category_name, c.department, p.unit_price
            FROM Products p JOIN Categories c USING (category_id)
            ORDER BY p.product_id""")

    def transform(self, rows):
        result = []
        for row in rows:
            name = clean_text(row["product_name"])
            self.cleaned += name != row["product_name"]
            result.append((row["product_id"], name, row["category_id"],
                           row["category_name"], row["department"], row["unit_price"]))
        return result

    def load(self, rows):
        return self.db.execute_many("dw", """
            INSERT INTO Dim_Product (product_id, product_name, category_id,
                                     category_name, department, list_price)
            VALUES (%s,%s,%s,%s,%s,%s) AS new
            ON DUPLICATE KEY UPDATE product_name=new.product_name,
                category_id=new.category_id, category_name=new.category_name,
                department=new.department, list_price=new.list_price""", rows)


class StoreETL(BaseETL):
    """Store dimension (SCD Type 1)."""

    COLUMNS = ("store_id", "store_name", "city", "region", "manager_name", "store_type")

    def extract(self):
        return self.db.fetch_all("oltp", "SELECT * FROM Stores ORDER BY store_id")

    def transform(self, rows):
        result = []
        for row in rows:
            values = [row[c].strip() if isinstance(row[c], str) else row[c] for c in self.COLUMNS]
            self.cleaned += values != [row[c] for c in self.COLUMNS]
            result.append(tuple(values))
        return result

    def load(self, rows):
        return self.db.execute_many("dw", """
            INSERT INTO Dim_Store (store_id, store_name, city, region, manager_name, store_type)
            VALUES (%s,%s,%s,%s,%s,%s) AS new
            ON DUPLICATE KEY UPDATE store_name=new.store_name, city=new.city,
                region=new.region, manager_name=new.manager_name,
                store_type=new.store_type""", rows)


class DateETL(BaseETL):
    """Calendar dimension covering every full year that has orders."""

    def extract(self):
        return self.db.fetch_all("oltp", """
            SELECT MIN(order_date) AS first_order, MAX(order_date) AS last_order
            FROM Orders HAVING COUNT(*) > 0""")

    def transform(self, rows):
        if not rows:
            raise ValueError("Orders is empty; run scripts/generate_data.py first")
        days = pd.date_range(date(rows[0]["first_order"].year, 1, 1),
                             date(rows[0]["last_order"].year, 12, 31))
        return [(int(d.strftime("%Y%m%d")), d.date(), d.day, d.month,
                 d.quarter, d.year, d.dayofweek >= 5) for d in days]

    def load(self, rows):
        return self.db.execute_many("dw", """
            INSERT INTO Dim_Date (date_key, full_date, `day`, `month`,
                                  `quarter`, `year`, is_weekend)
            VALUES (%s,%s,%s,%s,%s,%s,%s) AS new
            ON DUPLICATE KEY UPDATE is_weekend=new.is_weekend""", rows)
