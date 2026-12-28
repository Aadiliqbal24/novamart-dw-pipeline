# NovaMart: Retail Sales & Inventory Data Warehouse Pipeline

An operational-to-analytical pipeline: a 3NF MySQL database, an object-oriented Python ETL, a star schema warehouse and SQL reports.

## Architecture
```mermaid
flowchart LR
    G[generate_data.py] --> O[(novamart_oltp<br/>3NF)]
    O --> E[Python ETL<br/>extract, transform, load]
    E --> W[(novamart_dw<br/>star schema)]
    W --> A[Analytics SQL]
    E --> L[logs/etl_run.log]
```

**Tech stack:** Python 3 (OOP), MySQL 8.0+, MySQL Workbench, pandas, mysql-connector-python, python-dotenv, Git and GitHub.

## Project structure
| Path | Purpose |
|---|---|
| `sql/01_oltp_schema.sql` | OLTP tables |
| `sql/02_dw_schema.sql` | Star schema |
| `sql/03_analytics_queries.sql` | Four business queries |
| `scripts/generate_data.py` | Seeded sample data with anomalies |
| `src/` | ETL package |
| `docs/` | Diagrams, guides, query screenshots |
| `logs/etl_run_sample.log` | Log of a successful run |

## Setup (Windows PowerShell)
Requires Python 3.12+, MySQL Server 8.0.20+, MySQL Workbench and Git.

1. Clone and install:
```powershell
git clone https://github.com/Aadiliqbal24/novamart-dw-pipeline.git
cd novamart-dw-pipeline
python -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
copy .env.example .env
```
2. Set `DB_USER` and `DB_PASSWORD` in `.env`.
3. In Workbench, run `sql/01_oltp_schema.sql`.
4. Generate data: `.\venv\Scripts\python.exe scripts/generate_data.py`
5. In Workbench, run `sql/02_dw_schema.sql`.
6. Run the ETL: `.\venv\Scripts\python.exe -m src.main`
7. In Workbench, run `sql/03_analytics_queries.sql`.

On macOS or Linux, use `venv/bin/python` and `cp`.

The schema scripts drop and recreate their tables. If you regenerate the OLTP data, run step 5 again before the ETL.

## Data models
### OLTP (3NF)
![OLTP EER diagram](docs/oltp_eer_diagram.png)

[Design notes](docs/oltp_eer_diagram_guide.md)

### Data warehouse (star schema)
![Star schema](docs/dw_star_schema.png)

[Design notes](docs/dw_star_schema_guide.md)

## Data quality handling
| Anomaly | Handling |
|---|---|
| NULL customer email | Replaced with `unknown@novamart.local` |
| Bad casing and whitespace | Trimmed and converted to Title Case |
| Duplicate customers | Merged; orders point to the surviving customer |
| Negative discounts | Set to 0.00 and logged |

`Customers.email` and `Order_Items.discount_amount` are left unconstrained in OLTP so these anomalies can be loaded.

## ETL design
- `BaseETL` is an abstract class with `extract`, `transform` and `load`.
- `CustomerETL`, `ProductETL`, `StoreETL`, `DateETL` and `SalesETL` inherit from it.
- `DatabaseManager` hides credentials and handles pooling, transactions and cursors.
- `Dim_Customer` uses SCD Type 2 for city and loyalty tier; name and email are overwritten.
- `Dim_Product` and `Dim_Store` use SCD Type 1.
- Re-running the ETL does not duplicate fact rows.

## Analytics output
Customer tiers: Gold from 10,000 and Silver from 5,000 lifetime spend; the rest are Bronze.

### Monthly revenue growth
![Monthly growth](docs/screenshots/q1_monthly_growth.png)

### Top 3 products per category and region
![Top products](docs/screenshots/q2_top_products.png)

### Customer segmentation
![Customer tiers](docs/screenshots/q3_customer_tiers.png)

### Weekend vs weekday
![Weekend vs weekday](docs/screenshots/q4_weekend_weekday.png)

## Git workflow
`main` holds releases and `develop` is the integration branch. Work happens on feature branches that are merged into `develop` through pull requests, and `develop` is merged into `main` through a pull request.

Credentials stay in `.env`, which Git ignores.
