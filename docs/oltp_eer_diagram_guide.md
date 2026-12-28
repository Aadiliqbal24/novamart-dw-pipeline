# OLTP EER Diagram Guide (MySQL Workbench)

## Steps
1. Open Workbench, open your connection, then File > Open SQL Script > `sql/01_oltp_schema.sql` and run it (lightning icon).
2. Menu: Database > Reverse Engineer (Ctrl+R).
3. Choose the connection, select only `novamart_oltp`, and click Next / Execute / Finish.
4. Arrange the tables: Categories > Products > Order_Items < Orders < Customers and Stores.
5. Check each relationship line: one-to-many, mandatory on the parent side.
6. File > Export > Export as PNG, save as `docs/oltp_eer_diagram.png`.
7. File > Save Model, save as `docs/novamart_oltp.mwb`.

## Mermaid ERD
```mermaid
erDiagram
    Categories ||--o{ Products : contains
    Customers  ||--o{ Orders : places
    Stores     ||--o{ Orders : receives
    Orders     ||--o{ Order_Items : has
    Products   ||--o{ Order_Items : "appears in"

    Categories { int category_id PK
        varchar category_name UK
        varchar department }
    Stores { int store_id PK
        varchar store_name UK
        varchar city
        varchar region
        varchar manager_name
        varchar store_type }
    Products { int product_id PK
        varchar product_name
        int category_id FK
        decimal unit_price }
    Customers { int customer_id PK
        varchar full_name
        varchar email
        varchar city
        varchar loyalty_tier
        date signup_date }
    Orders { int order_id PK
        int customer_id FK
        int store_id FK
        datetime order_date }
    Order_Items { int order_item_id PK
        int order_id FK
        int product_id FK
        int quantity
        decimal unit_price
        decimal discount_amount }
```

## Design notes
- **Cardinality:** all physical relationships are 1:N. Orders and Products are M:N, resolved by Order_Items. There is no 1:1 relationship in this model.
- **3NF:** every non-key column depends only on its table's key. Order totals are not stored because they can be derived.
- **Order_Items.unit_price** is the historical sale price, not a copy of the current product price.
- **Stores.region** is treated as an assigned sales territory, not something derived from the city.
- **Relaxed constraints:** `email` is nullable and not UNIQUE, and `discount_amount` has no non-negative CHECK, so the required anomalies can be loaded. The ETL enforces these rules.
