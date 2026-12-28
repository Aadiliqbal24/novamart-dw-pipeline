# Data Warehouse Star Schema Guide

## Steps (MySQL Workbench)
1. Run `sql/02_dw_schema.sql`.
2. Database > Reverse Engineer, select only `novamart_dw`, then Execute and Finish.
3. Place `Fact_Sales` in the centre with the four dimensions around it.
4. File > Export > Export as PNG, save as `docs/dw_star_schema.png`.

## Diagram
```mermaid
erDiagram
    Dim_Date     ||--o{ Fact_Sales : "date_key"
    Dim_Customer ||--o{ Fact_Sales : "customer_key"
    Dim_Product  ||--o{ Fact_Sales : "product_key"
    Dim_Store    ||--o{ Fact_Sales : "store_key"

    Fact_Sales { bigint sales_key PK
        int date_key FK
        int customer_key FK
        int product_key FK
        int store_key FK
        int order_id
        int order_item_id UK
        int quantity_sold
        decimal unit_price
        decimal discount_amount
        decimal total_revenue }
    Dim_Date { int date_key PK
        date full_date
        int day
        int month
        int quarter
        int year
        boolean is_weekend }
    Dim_Customer { int customer_key PK
        int customer_id
        varchar full_name
        varchar email
        varchar city
        varchar loyalty_tier
        date signup_date
        date effective_date
        date expiry_date
        boolean is_current }
    Dim_Product { int product_key PK
        int product_id UK
        varchar product_name
        int category_id
        varchar category_name
        varchar department
        decimal list_price }
    Dim_Store { int store_key PK
        int store_id UK
        varchar store_name
        varchar city
        varchar region
        varchar manager_name
        varchar store_type }
```

## Design decisions
- **Grain:** one row in `Fact_Sales` per order line item.
- **Surrogate keys** join the fact to the dimensions; natural keys are kept for tracing.
- **SCD Type 2** on `Dim_Customer` keeps the history of city and loyalty tier.
- **Additive measures:** quantity_sold, discount_amount, total_revenue. `unit_price` is not additive.
