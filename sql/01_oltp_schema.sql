-- NovaMart OLTP schema (3NF), MySQL 8.0+
-- WARNING: re-running this script drops and recreates the six tables.
--
-- Relaxed constraints (on purpose, so the ETL has dirty data to clean):
--   Customers.email               : NULL allowed, no UNIQUE
--   Order_Items.discount_amount   : no CHECK (>= 0)

CREATE DATABASE IF NOT EXISTS novamart_oltp CHARACTER SET utf8mb4;
USE novamart_oltp;

DROP TABLE IF EXISTS Order_Items, Orders, Products, Customers, Stores, Categories;

CREATE TABLE Categories (
    category_id   INT AUTO_INCREMENT PRIMARY KEY,
    category_name VARCHAR(60) NOT NULL UNIQUE,
    department    VARCHAR(60) NOT NULL
) ENGINE=InnoDB;

-- region is the sales territory assigned to a store (not derived from city)
CREATE TABLE Stores (
    store_id     INT AUTO_INCREMENT PRIMARY KEY,
    store_name   VARCHAR(100) NOT NULL UNIQUE,
    city         VARCHAR(80)  NOT NULL,
    region       VARCHAR(10)  NOT NULL,
    manager_name VARCHAR(100) NOT NULL,
    store_type   VARCHAR(10)  NOT NULL,
    CONSTRAINT chk_store_region CHECK (region IN ('North','South','East','West')),
    CONSTRAINT chk_store_type   CHECK (store_type IN ('Flagship','Express','Online'))
) ENGINE=InnoDB;

CREATE TABLE Products (
    product_id   INT AUTO_INCREMENT PRIMARY KEY,
    product_name VARCHAR(120) NOT NULL,
    category_id  INT NOT NULL,
    unit_price   DECIMAL(10,2) NOT NULL,
    CONSTRAINT fk_products_category FOREIGN KEY (category_id) REFERENCES Categories(category_id),
    CONSTRAINT chk_product_price CHECK (unit_price > 0)
) ENGINE=InnoDB;

CREATE TABLE Customers (
    customer_id  INT AUTO_INCREMENT PRIMARY KEY,
    full_name    VARCHAR(120) NOT NULL,
    email        VARCHAR(150) NULL,
    city         VARCHAR(80)  NOT NULL,
    loyalty_tier VARCHAR(10)  NOT NULL DEFAULT 'Standard',
    signup_date  DATE NOT NULL,
    CONSTRAINT chk_loyalty CHECK (loyalty_tier IN ('Standard','Silver','Gold'))
) ENGINE=InnoDB;

CREATE TABLE Orders (
    order_id    INT AUTO_INCREMENT PRIMARY KEY,
    customer_id INT NOT NULL,
    store_id    INT NOT NULL,
    order_date  DATETIME NOT NULL,
    CONSTRAINT fk_orders_customer FOREIGN KEY (customer_id) REFERENCES Customers(customer_id),
    CONSTRAINT fk_orders_store    FOREIGN KEY (store_id)    REFERENCES Stores(store_id),
    INDEX idx_orders_date (order_date)
) ENGINE=InnoDB;

-- unit_price here is the price at the time of sale, so it can differ from Products.unit_price
CREATE TABLE Order_Items (
    order_item_id   INT AUTO_INCREMENT PRIMARY KEY,
    order_id        INT NOT NULL,
    product_id      INT NOT NULL,
    quantity        INT NOT NULL,
    unit_price      DECIMAL(10,2) NOT NULL,
    discount_amount DECIMAL(10,2) NOT NULL DEFAULT 0.00,
    CONSTRAINT fk_items_order   FOREIGN KEY (order_id)   REFERENCES Orders(order_id),
    CONSTRAINT fk_items_product FOREIGN KEY (product_id) REFERENCES Products(product_id),
    CONSTRAINT uq_order_product UNIQUE (order_id, product_id),
    CONSTRAINT chk_item_qty   CHECK (quantity BETWEEN 1 AND 10),
    CONSTRAINT chk_item_price CHECK (unit_price > 0)
) ENGINE=InnoDB;
