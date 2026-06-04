-- AgriMarket Recommendation Feature
-- Phase 1: User Interaction Tracking Schema
-- Author: AJEICHEK ABEL NISSI (CT23A010)
-- Run this on your existing Agromarket database

-- Table: users (extend if needed, or reference existing users table)
-- We assume an existing users table with at least: id, email

-- Table: products (mirrors Agromarket's ad/listing structure)
CREATE TABLE IF NOT EXISTS agri_products (
    id          INT PRIMARY KEY AUTO_INCREMENT,
    external_id VARCHAR(50) UNIQUE NOT NULL,  -- Agromarket's own ad ID from URL
    title       VARCHAR(255) NOT NULL,
    category    VARCHAR(100),
    price       DECIMAL(10,2),
    url         VARCHAR(500),
    created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Table: user_events (core tracking table)
-- Captures every meaningful user interaction
CREATE TABLE IF NOT EXISTS user_events (
    id          BIGINT PRIMARY KEY AUTO_INCREMENT,
    session_id  VARCHAR(64) NOT NULL,          -- Anonymous session (cookie)
    user_id     INT NULL,                       -- NULL if not logged in
    event_type  ENUM(
                    'product_view',             -- User opened a product page
                    'category_view',            -- User browsed a category
                    'search',                   -- User searched for something
                    'contact_seller',           -- User clicked contact
                    'ad_click'                  -- User clicked a featured ad
                ) NOT NULL,
    product_id  INT NULL,                       -- FK to agri_products
    category    VARCHAR(100) NULL,
    search_query VARCHAR(255) NULL,
    page_url    VARCHAR(500),
    referrer    VARCHAR(500),
    user_agent  VARCHAR(500),
    ip_hash     VARCHAR(64),                    -- SHA256 of IP (privacy)
    created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    INDEX idx_session (session_id),
    INDEX idx_user    (user_id),
    INDEX idx_product (product_id),
    INDEX idx_type    (event_type),
    INDEX idx_time    (created_at),
    FOREIGN KEY (product_id) REFERENCES agri_products(id) ON DELETE SET NULL
);

-- Table: recommendation_cache
-- Stores pre-computed recommendations (refreshed nightly by a cron job)
CREATE TABLE IF NOT EXISTS recommendation_cache (
    id            INT PRIMARY KEY AUTO_INCREMENT,
    session_id    VARCHAR(64) NOT NULL,
    user_id       INT NULL,
    product_ids   JSON NOT NULL,               -- Ordered list of recommended product IDs
    model_version VARCHAR(20) DEFAULT 'v1',
    generated_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    expires_at    TIMESTAMP,

    UNIQUE KEY uniq_session (session_id),
    INDEX idx_user_rec (user_id)
);
