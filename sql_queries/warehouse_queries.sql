-- =============================================================================
-- TRIPL3 DATA WAREHOUSE SETUP & ANALYTICS
-- =============================================================================

-- PART 1: DDL - SCHEMA DESIGN
-- Dropping tables to ensure clean slate
DROP TABLE IF EXISTS fact_transactions CASCADE;
DROP TABLE IF EXISTS dim_customers CASCADE;

-- Create Dimension Table (Master Data)
CREATE TABLE dim_customers (
    raw_source_name VARCHAR(255),
    phone_number VARCHAR(50),
    original_name VARCHAR(255),
    customer_id INT PRIMARY KEY,
    clean_name VARCHAR(255)
);

-- Create Fact Table (Transactional Data)
CREATE TABLE fact_transactions (
    transaction_id VARCHAR(50),
    transaction_date TIMESTAMP,
    customer_id INT,
    customer_name_log VARCHAR(255),
    service_item VARCHAR(100),
    quantity INT,
    total_amount DECIMAL(15, 2),
    employee_name VARCHAR(100),
    match_type VARCHAR(50),
    CONSTRAINT fk_customer
      FOREIGN KEY(customer_id) 
      REFERENCES dim_customers(customer_id)
);

-- PART 2: THE "GOLDEN QUERY" (Solving Cartesian Product)
-- Problem: Joining transactions directly inflates visit counts.
-- Solution: Use CTE + DISTINCT ON to isolate unique receipts.

WITH UniqueReceipts AS (
    SELECT DISTINCT ON (transaction_id) 
        transaction_id,
        customer_id,
        transaction_date,
        total_amount
    FROM fact_transactions
    WHERE transaction_date >= '2025-01-01'
)

SELECT 
    dc.original_name AS customer_name,
    dc.phone_number,
    COUNT(ur.transaction_id) AS total_visits,
    SUM(ur.total_amount) AS total_spent,
    MAX(ur.transaction_date) AS last_visit
FROM dim_customers dc
JOIN UniqueReceipts ur ON dc.customer_id = ur.customer_id
GROUP BY 1, 2
ORDER BY 3 DESC;

-- PART 3: RFM SEGMENTATION LOGIC
-- Used for the Tableau/PowerBI/Python Visualization
WITH RFM_Calc AS (
    SELECT 
        customer_id,
        DATE_PART('day', '2025-12-31'::timestamp - MAX(transaction_date)) AS recency,
        COUNT(DISTINCT transaction_id) AS frequency,
        SUM(total_amount) AS monetary
    FROM fact_transactions
    WHERE transaction_date >= '2025-01-01'
    GROUP BY 1
),
RFM_Score AS (
    SELECT *,
        NTILE(5) OVER (ORDER BY recency DESC) AS r_score,
        NTILE(5) OVER (ORDER BY frequency ASC) AS f_score,
        NTILE(5) OVER (ORDER BY monetary ASC) AS m_score
    FROM RFM_Calc
)
SELECT 
    customer_id,
    r_score, f_score, m_score,
    CASE 
        WHEN r_score >= 4 AND f_score >= 4 AND m_score >= 4 THEN 'Champions'
        WHEN f_score >= 4 THEN 'Loyal'
        WHEN m_score >= 4 AND f_score < 3 THEN 'Big Spenders'
        WHEN r_score >= 4 AND f_score <= 2 THEN 'New Customers'
        WHEN r_score <= 2 AND (f_score >= 3 OR m_score >= 3) THEN 'At Risk'
        WHEN r_score <= 2 AND f_score <= 2 THEN 'Lost'
        ELSE 'Potential'
    END AS Segment
FROM RFM_Score;
