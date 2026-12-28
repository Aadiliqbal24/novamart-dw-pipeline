"""ETL job for Fact_Sales."""
from decimal import Decimal

from .base_etl import BaseETL, TransformationError
from .dimension_etl import CustomerETL


class SalesETL(BaseETL):
    """Maps natural keys to surrogate keys and computes revenue."""

    def extract(self):
        return self.db.fetch_all("oltp", """
            SELECT i.order_item_id, i.order_id, o.customer_id, o.store_id,
                   o.order_date, i.product_id, i.quantity, i.unit_price, i.discount_amount
            FROM Order_Items i JOIN Orders o USING (order_id)
            ORDER BY i.order_item_id""")

    def _lookups(self):
        customers = self.db.fetch_all("oltp", CustomerETL.SQL)
        _, id_map = CustomerETL.deduplicate([CustomerETL.clean_row(c) for c in customers])
        versions = {}
        for row in self.db.fetch_all("dw", "SELECT * FROM Dim_Customer"):
            versions.setdefault(row["customer_id"], []).append(row)
        products = {r["product_id"]: r["product_key"] for r in self.db.fetch_all(
            "dw", "SELECT product_id, product_key FROM Dim_Product")}
        stores = {r["store_id"]: r["store_key"] for r in self.db.fetch_all(
            "dw", "SELECT store_id, store_key FROM Dim_Store")}
        dates = {r["date_key"] for r in self.db.fetch_all("dw", "SELECT date_key FROM Dim_Date")}
        return id_map, versions, products, stores, dates

    @staticmethod
    def _to_fact(row, lookups):
        id_map, versions, products, stores, dates = lookups
        order_day = row["order_date"].date()
        date_key = int(order_day.strftime("%Y%m%d"))
        customer_id = id_map.get(row["customer_id"])
        customer_key = next(
            (v["customer_key"] for v in versions.get(customer_id, [])
             if v["effective_date"] <= order_day <= v["expiry_date"]), None)
        product_key = products.get(row["product_id"])
        store_key = stores.get(row["store_id"])
        if date_key not in dates or None in (customer_key, product_key, store_key):
            raise TransformationError(f"order_item_id {row['order_item_id']}: missing dimension key")

        discount = max(row["discount_amount"], Decimal("0.00"))
        revenue = row["quantity"] * row["unit_price"] - discount
        if revenue < 0:
            raise TransformationError(f"order_item_id {row['order_item_id']}: negative revenue")
        return (date_key, customer_key, product_key, store_key, row["order_id"],
                row["order_item_id"], row["quantity"], row["unit_price"], discount, revenue)

    def transform(self, rows):
        lookups = self._lookups()
        facts, negatives = [], 0
        for row in rows:
            try:
                facts.append(self._to_fact(row, lookups))
            except TransformationError as exc:
                self.errors += 1
                self.logger.error("Rejected: %s", exc)
                continue
            if row["discount_amount"] < 0:
                negatives += 1
                self.logger.warning("order_item_id %d: discount %s changed to 0.00",
                                    row["order_item_id"], row["discount_amount"])
        self.cleaned = negatives
        self.logger.info("Negative discounts fixed: %d", negatives)
        return facts

    def load(self, rows):
        # order_item_id is unique, so re-running updates rows and never duplicates them
        return self.db.execute_many("dw", """
            INSERT INTO Fact_Sales (date_key, customer_key, product_key, store_key, order_id,
                order_item_id, quantity_sold, unit_price, discount_amount, total_revenue)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) AS new
            ON DUPLICATE KEY UPDATE date_key=new.date_key, customer_key=new.customer_key,
                product_key=new.product_key, store_key=new.store_key,
                quantity_sold=new.quantity_sold, unit_price=new.unit_price,
                discount_amount=new.discount_amount, total_revenue=new.total_revenue""", rows)
