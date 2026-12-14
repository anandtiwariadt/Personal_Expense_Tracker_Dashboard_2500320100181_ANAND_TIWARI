-- =============================================================================
-- Oracle Analytical Views
-- Project: Personal Expense Tracker and Budget Dashboard
-- =============================================================================

-- 1. Monthly Spend vs. Budget Reconciliation View (User x Category x Month)
CREATE OR REPLACE VIEW VW_MONTHLY_SPEND_VS_BUDGET AS
SELECT
    b.budget_id,
    b.budget_month,
    u.user_id,
    u.user_segment,
    u.city,
    u.city_tier,
    u.income_bracket,
    c.category_id,
    c.category_name,
    c.sub_category,
    c.expense_type,
    b.budget_limit_inr,
    b.alert_threshold_pct,
    COUNT(t.transaction_id) AS settled_txn_count,
    ROUND(NVL(SUM(CASE WHEN t.transaction_type = 'Expense' THEN t.amount_inr ELSE 0 END), 0), 2) AS gross_expense_inr,
    ROUND(NVL(SUM(CASE WHEN t.transaction_type = 'Refund' THEN t.amount_inr ELSE 0 END), 0), 2) AS refund_amount_inr,
    ROUND(NVL(SUM(t.signed_amount_inr), 0), 2) AS net_spend_inr,
    ROUND(
        CASE
            WHEN b.budget_limit_inr > 0
            THEN (NVL(SUM(t.signed_amount_inr), 0) / b.budget_limit_inr) * 100
            ELSE NULL
        END, 2
    ) AS utilization_pct,
    CASE
        WHEN NVL(SUM(t.signed_amount_inr), 0) > b.budget_limit_inr THEN 1
        ELSE 0
    END AS is_budget_breach,
    FN_GET_BUDGET_STATUS(
        NVL(SUM(t.signed_amount_inr), 0),
        b.budget_limit_inr,
        b.alert_threshold_pct
    ) AS budget_status,
    ROUND(NVL(SUM(t.signed_amount_inr), 0) - b.budget_limit_inr, 2) AS variance_inr
FROM FACT_MONTHLY_BUDGETS b
JOIN DIM_USERS u
    ON b.user_id = u.user_id
JOIN DIM_CATEGORIES c
    ON b.category_id = c.category_id
LEFT JOIN FACT_TRANSACTIONS t
    ON t.user_id = b.user_id
   AND t.category_id = b.category_id
   AND TO_CHAR(t.transaction_date, 'YYYY-MM') = b.budget_month
   AND t.transaction_status IN ('Completed', 'Refunded')
GROUP BY
    b.budget_id, b.budget_month, u.user_id, u.user_segment, u.city,
    u.city_tier, u.income_bracket, c.category_id, c.category_name,
    c.sub_category, c.expense_type, b.budget_limit_inr, b.alert_threshold_pct;


-- 2. Category Spend & Refund Summary View
CREATE OR REPLACE VIEW VW_CATEGORY_SPEND_SUMMARY AS
SELECT
    c.category_name,
    c.expense_type,
    COUNT(CASE WHEN t.transaction_status IN ('Completed', 'Refunded') THEN 1 END) AS settled_txn_count,
    COUNT(CASE WHEN t.transaction_status = 'Refunded' THEN 1 END) AS refund_txn_count,
    ROUND(NVL(SUM(CASE WHEN t.transaction_status = 'Completed' THEN t.amount_inr ELSE 0 END), 0), 2) AS gross_expense_inr,
    ROUND(NVL(SUM(CASE WHEN t.transaction_status = 'Refunded' THEN t.amount_inr ELSE 0 END), 0), 2) AS total_refund_inr,
    ROUND(NVL(SUM(t.signed_amount_inr), 0), 2) AS net_spend_inr,
    ROUND(AVG(CASE WHEN t.transaction_status = 'Completed' THEN t.amount_inr END), 2) AS avg_expense_inr
FROM DIM_CATEGORIES c
LEFT JOIN FACT_TRANSACTIONS t
    ON c.category_id = t.category_id
GROUP BY c.category_name, c.expense_type;


-- 3. User Segment & Channel Performance View
CREATE OR REPLACE VIEW VW_USER_SEGMENT_PERFORMANCE AS
SELECT
    u.user_segment,
    u.city_tier,
    a.payment_channel,
    COUNT(t.transaction_id) AS settled_txn_count,
    ROUND(SUM(t.signed_amount_inr), 2) AS net_spend_inr,
    ROUND(AVG(CASE WHEN t.transaction_status = 'Completed' THEN t.amount_inr END), 2) AS avg_ticket_inr,
    ROUND(
        CASE
            WHEN COUNT(t.transaction_id) > 0
            THEN (SUM(CASE WHEN t.transaction_status = 'Refunded' THEN 1 ELSE 0 END) * 100.0) / COUNT(t.transaction_id)
            ELSE NULL
        END, 2
    ) AS refund_rate_pct
FROM FACT_TRANSACTIONS t
JOIN DIM_USERS u ON t.user_id = u.user_id
JOIN DIM_ACCOUNTS a ON t.account_id = a.account_id
WHERE t.transaction_status IN ('Completed', 'Refunded')
GROUP BY u.user_segment, u.city_tier, a.payment_channel;


-- 4. Exception, Month-End Boundary & Categorisation Audit View
CREATE OR REPLACE VIEW VW_EXCEPTION_AND_BOUNDARY_AUDIT AS
SELECT
    d.year_month,
    COUNT(*) AS total_txns,
    SUM(CASE WHEN t.was_uncategorised = 'Y' THEN 1 ELSE 0 END) AS initially_uncategorised,
    SUM(CASE WHEN t.transaction_status = 'Refunded' THEN 1 ELSE 0 END) AS refund_count,
    SUM(CASE WHEN t.transaction_status IN ('Pending', 'Cancelled') THEN 1 ELSE 0 END) AS unsettled_count,
    SUM(CASE WHEN d.is_month_end = 'Y' THEN 1 ELSE 0 END) AS month_end_txn_count,
    SUM(
        CASE
            WHEN t.posted_date IS NOT NULL
             AND TO_CHAR(t.posted_date, 'YYYY-MM') <> TO_CHAR(t.transaction_date, 'YYYY-MM')
            THEN 1 ELSE 0
        END
    ) AS cross_month_settlement_count
FROM FACT_TRANSACTIONS t
JOIN DIM_DATE d ON t.transaction_date_key = d.date_key
GROUP BY d.year_month
ORDER BY d.year_month;
