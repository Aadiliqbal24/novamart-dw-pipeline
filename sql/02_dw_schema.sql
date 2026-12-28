-- NovaMart Data Warehouse (star schema), MySQL 8.0+
-- WARNING: re-running this script drops and recreates the warehouse tables.

CREATE DATABASE IF NOT EXISTS novamart_dw CHARACTER SET utf8mb4;
USE novamart_dw;

DROP TABLE IF EXISTS Fact_Sales, Dim_Date, Dim_Customer, Dim_Product, Dim_Store;

-- date_key is YYYYMMDD. Filled by the Python DateETL.
CREATE TABLE Dim_Date (
    date_key   INT PRIMARY KEY,
    full_date  DATE NOT NULL UNIQUE,
    `day`      TINYINT  NOT NULL,
    `month`    TINYINT  NOT NULL,
    `quarter`  TINYINT  NOT NULL,
    `year`     SMALLINT NOT NULL,
    is_weekend BOOLEAN  NOT NULL
) ENGINE=InnoDB;

-- SCD Type 2: a change in city or loyalty_tier adds a new row
CREATE TABLE Dim_Customer (
    customer_key   INT AUTO_INCREMENT PRIMARY KEY,
    customer_id    INT NOT NULL,              -- natural key from OLTP
    full_name      VARCHAR(120) NOT NULL,
    email          VARCHAR(150) NOT NULL,
    city           VARCHAR(80)  NOT NULL,
    loyalty_tier   VARCHAR(10)  NOT NULL,
    signup_date    DATE NOT NULL,
    effective_date DATE NOT NULL,
    expiry_date    DATE NOT NULL DEFAULT '9999-12-31',
    is_current     BOOLEAN NOT NULL DEFAULT TRUE,
    UNIQUE KEY uq_customer_version (customer_id, effective_date)
) ENGINE=InnoDB;

-- Category details are denormalised into the product dimension
CREATE TABLE Dim_Product (
    product_key   INT AUTO_INCREMENT PRIMARY KEY,
    product_id    INT NOT NULL UNIQUE,
    product_name  VARCHAR(120) NOT NULL,
    category_id   INT NOT NULL,
    category_name VARCHAR(60) NOT NULL,
    department    VARCHAR(60) NOT NULL,
    list_price    DECIMAL(10,2) NOT NULL
) ENGINE=InnoDB;

CREATE TABLE Dim_Store (
    store_key    INT AUTO_INCREMENT PRIMARY KEY,
    store_id     INT NOT NULL UNIQUE,
    store_name   VARCHAR(100) NOT NULL,
    city         VARCHAR(80)  NOT NULL,
    region       VARCHAR(10)  NOT NULL,
    manager_name VARCHAR(100) NOT NULL,
    store_type   VARCHAR(10)  NOT NULL
) ENGINE=InnoDB;

-- Grain: one row per order line item
CREATE TABLE Fact_Sales (
    sales_key       BIGINT AUTO_INCREMENT PRIMARY KEY,
    date_key        INT NOT NULL,
    customer_key    INT NOT NULL,
    product_key     INT NOT NULL,
    store_key       INT NOT NULL,
    order_id        INT NOT NULL,
    order_item_id   INT NOT NULL UNIQUE,
    quantity_sold   INT NOT NULL,
    unit_price      DECIMAL(10,2) NOT NULL,
    discount_amount DECIMAL(10,2) NOT NULL DEFAULT 0.00,
    total_revenue   DECIMAL(12,2) NOT NULL,
    INDEX idx_fact_date (date_key),
    INDEX idx_fact_customer (customer_key),
    INDEX idx_fact_product (product_key),
    INDEX idx_fact_store (store_key),
    CONSTRAINT fk_fact_date     FOREIGN KEY (date_key)     REFERENCES Dim_Date(date_key),
    CONSTRAINT fk_fact_customer FOREIGN KEY (customer_key) REFERENCES Dim_Customer(customer_key),
    CONSTRAINT fk_fact_product  FOREIGN KEY (product_key)  REFERENCES Dim_Product(product_key),
    CONSTRAINT fk_fact_store    FOREIGN KEY (store_key)    REFERENCES Dim_Store(store_key),
    CONSTRAINT chk_fact_discount CHECK (discount_amount >= 0)
) ENGINE=InnoDB;
