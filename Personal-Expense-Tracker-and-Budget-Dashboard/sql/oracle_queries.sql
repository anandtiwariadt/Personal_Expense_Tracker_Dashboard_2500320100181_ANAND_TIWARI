-- =============================================================================
-- Oracle SQL Analytical Queries (12 Business Queries)
-- Project: Personal Expense Tracker and Budget Dashboard
-- Demonstrates: SELECT, WHERE, GROUP BY, HAVING, ORDER BY, JOIN, LEFT JOIN,
--               CASE WHEN, PERCENTILE_CONT, Subqueries, CTEs, RANK(),
--               ROW_NUMBER(), LAG(), and PL/SQL budget check validation.
-- =============================================================================

-- -----------------------------------------------------------------------------
-- Query 1: Volume & Net Spend Breakdown by Main Expense Category
-- Business Question: How are settled transaction volumes, gross expenses,
-- refunds, and net spend distributed across major spending categories?
-- Expected Output Columns: category_name, expense_type, settled_txn_count,
--                          gross_expense_inr, refund_amount_inr, net_spend_inr, spend_share_pct
-- -----------------------------------------------------------------------------
SELECT
    c.category_name,
    c.expense_type,
    COUNT(t.transaction_id) AS settled_txn_count,
    ROUND(SUM(CASE WHEN t.transaction_type = 'Expense' THEN t.amount_inr ELSE 0 END), 2) AS gross_expense_inr,
    ROUND(SUM(CASE WHEN t.transaction_type = 'Refund' THEN t.amount_inr ELSE 0 END), 2) AS refund_amount_inr,
    ROUND(SUM(t.signed_amount_inr), 2) AS net_spend_inr,
    ROUND(
        SUM(t.signed_amount_inr) * 100.0 / NULLIF(SUM(SUM(t.signed_amount_inr)) OVER (), 0),
        2
    ) AS spend_share_pct
FROM FACT_TRANSACTIONS t
JOIN DIM_CATEGORIES c ON t.category_id = c.category_id
WHERE t.transaction_status IN ('Completed', 'Refunded')
GROUP BY c.category_name, c.expense_type
ORDER BY net_spend_inr DESC;


-- -----------------------------------------------------------------------------
-- Query 2: Average & Median Transaction Amount by User Segment
-- Business Question: What are the mean and median completed expense amounts
-- across Student, Early Career, Mid-Career Professional, and Freelancer users?
-- Expected Output Columns: user_segment, completed_txns, avg_expense_inr, median_expense_inr
-- -----------------------------------------------------------------------------
SELECT
    u.user_segment,
    COUNT(t.transaction_id) AS completed_txns,
    ROUND(AVG(t.amount_inr), 2) AS avg_expense_inr,
    ROUND(PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY t.amount_inr), 2) AS median_expense_inr
FROM FACT_TRANSACTIONS t
JOIN DIM_USERS u ON t.user_id = u.user_id
WHERE t.transaction_status = 'Completed'
  AND t.transaction_type = 'Expense'
GROUP BY u.user_segment
ORDER BY avg_expense_inr DESC;


-- -----------------------------------------------------------------------------
-- Query 3: Budget Breach Rate by Expense Category using CASE WHEN
-- Business Question: Which categories exhibit the highest budget breach rates
-- and highest average budget utilization across active monthly budgets?
-- Expected Output Columns: category_name, expense_type, active_budget_months,
--                          breach_count, breach_rate_pct, avg_utilization_pct
-- -----------------------------------------------------------------------------
SELECT
    category_name,
    expense_type,
    COUNT(*) AS active_budget_months,
    SUM(CASE WHEN net_spend_inr > budget_limit_inr THEN 1 ELSE 0 END) AS breach_count,
    ROUND(
        SUM(CASE WHEN net_spend_inr > budget_limit_inr THEN 1 ELSE 0 END) * 100.0 / NULLIF(COUNT(*), 0),
        2
    ) AS breach_rate_pct,
    ROUND(AVG(utilization_pct), 2) AS avg_utilization_pct
FROM VW_MONTHLY_SPEND_VS_BUDGET
GROUP BY category_name, expense_type
HAVING COUNT(*) > 0
ORDER BY breach_rate_pct DESC;


-- -----------------------------------------------------------------------------
-- Query 4: Monthly Trend of Gross Expense, Refunds, and Net Spend (24 Months)
-- Business Question: How do monthly gross expenses, refunds, net spend, and
-- active spenders trend across all 24 months (2024-01 to 2025-12)?
-- Expected Output Columns: year_month, season, settled_txns, gross_expense_inr,
--                          refund_amount_inr, net_spend_inr
-- -----------------------------------------------------------------------------
SELECT
    d.year_month,
    MAX(d.season) AS season,
    COUNT(t.transaction_id) AS settled_txns,
    ROUND(SUM(CASE WHEN t.transaction_type = 'Expense' THEN t.amount_inr ELSE 0 END), 2) AS gross_expense_inr,
    ROUND(SUM(CASE WHEN t.transaction_type = 'Refund' THEN t.amount_inr ELSE 0 END), 2) AS refund_amount_inr,
    ROUND(SUM(t.signed_amount_inr), 2) AS net_spend_inr
FROM FACT_TRANSACTIONS t
JOIN DIM_DATE d ON t.transaction_date_key = d.date_key
WHERE t.transaction_status IN ('Completed', 'Refunded')
GROUP BY d.year_month
ORDER BY d.year_month;


-- -----------------------------------------------------------------------------
-- Query 5: Top 5 and Bottom 5 Merchants by Net Spend (RANK & ROW_NUMBER)
-- Business Question: Which merchants capture the highest and lowest net spend
-- overall, excluding unverified fallback merchants?
-- Expected Output Columns: rank_type, merchant_rank, merchant_name, category_name, net_spend_inr
-- -----------------------------------------------------------------------------
WITH merchant_totals AS (
    SELECT
        m.merchant_name,
        c.category_name,
        ROUND(SUM(t.signed_amount_inr), 2) AS net_spend_inr,
        RANK() OVER (ORDER BY SUM(t.signed_amount_inr) DESC) AS top_rank,
        ROW_NUMBER() OVER (ORDER BY SUM(t.signed_amount_inr) ASC) AS bottom_rank
    FROM FACT_TRANSACTIONS t
    JOIN DIM_MERCHANTS m ON t.merchant_id = m.merchant_id
    JOIN DIM_CATEGORIES c ON t.category_id = c.category_id
    WHERE t.transaction_status IN ('Completed', 'Refunded')
      AND m.merchant_id <> 'MCH000'
    GROUP BY m.merchant_name, c.category_name
)
SELECT 'Top 5' AS rank_type, top_rank AS merchant_rank, merchant_name, category_name, net_spend_inr
FROM merchant_totals
WHERE top_rank <= 5
UNION ALL
SELECT 'Bottom 5' AS rank_type, bottom_rank AS merchant_rank, merchant_name, category_name, net_spend_inr
FROM merchant_totals
WHERE bottom_rank <= 5
ORDER BY rank_type DESC, merchant_rank ASC;


-- -----------------------------------------------------------------------------
-- Query 6: Top 3 Categories per User Segment using ROW_NUMBER() Partitioning
-- Business Question: Within each user segment, what are the top 3 categories
-- by total net spend?
-- Expected Output Columns: user_segment, cat_rank, category_name, net_spend_inr
-- -----------------------------------------------------------------------------
WITH seg_cat AS (
    SELECT
        u.user_segment,
        c.category_name,
        ROUND(SUM(t.signed_amount_inr), 2) AS net_spend_inr,
        ROW_NUMBER() OVER (
            PARTITION BY u.user_segment
            ORDER BY SUM(t.signed_amount_inr) DESC
        ) AS cat_rank
    FROM FACT_TRANSACTIONS t
    JOIN DIM_USERS u ON t.user_id = u.user_id
    JOIN DIM_CATEGORIES c ON t.category_id = c.category_id
    WHERE t.transaction_status IN ('Completed', 'Refunded')
    GROUP BY u.user_segment, c.category_name
)
SELECT user_segment, cat_rank, category_name, net_spend_inr
FROM seg_cat
WHERE cat_rank <= 3
ORDER BY user_segment, cat_rank;


-- -----------------------------------------------------------------------------
-- Query 7: Spend & Ticket Size Distribution by Payment Channel and City Tier
-- Business Question: How do transaction counts, average spend, and total net
-- spend vary across Payment Channels and City Tiers?
-- Expected Output Columns: city_tier, payment_channel, settled_txns,
--                          avg_ticket_inr, net_spend_inr
-- -----------------------------------------------------------------------------
SELECT
    u.city_tier,
    a.payment_channel,
    COUNT(t.transaction_id) AS settled_txns,
    ROUND(AVG(CASE WHEN t.transaction_status = 'Completed' THEN t.amount_inr END), 2) AS avg_ticket_inr,
    ROUND(SUM(t.signed_amount_inr), 2) AS net_spend_inr
FROM FACT_TRANSACTIONS t
JOIN DIM_USERS u ON t.user_id = u.user_id
JOIN DIM_ACCOUNTS a ON t.account_id = a.account_id
WHERE t.transaction_status IN ('Completed', 'Refunded')
GROUP BY u.city_tier, a.payment_channel
ORDER BY u.city_tier, net_spend_inr DESC;


-- -----------------------------------------------------------------------------
-- Query 8: Exception, Refund & Month-End Boundary Audit (Key Test Cases)
-- Business Question: How many transactions occur on month-end boundary dates,
-- cross month-end settlement, get refunded, remain pending/cancelled, or were
-- originally uncategorised?
-- Expected Output Columns: transaction_status, txn_count, month_end_txns,
--                          cross_month_posted, was_uncategorised_cnt, gross_amount_inr
-- -----------------------------------------------------------------------------
SELECT
    t.transaction_status,
    COUNT(*) AS txn_count,
    SUM(CASE WHEN d.is_month_end = 'Y' THEN 1 ELSE 0 END) AS month_end_txns,
    SUM(
        CASE
            WHEN t.posted_date IS NOT NULL
             AND TO_CHAR(t.posted_date, 'YYYY-MM') <> TO_CHAR(t.transaction_date, 'YYYY-MM')
            THEN 1 ELSE 0
        END
    ) AS cross_month_posted,
    SUM(CASE WHEN t.was_uncategorised = 'Y' THEN 1 ELSE 0 END) AS was_uncategorised_cnt,
    ROUND(SUM(t.amount_inr), 2) AS gross_amount_inr
FROM FACT_TRANSACTIONS t
JOIN DIM_DATE d ON t.transaction_date_key = d.date_key
GROUP BY t.transaction_status
ORDER BY txn_count DESC;


-- -----------------------------------------------------------------------------
-- Query 9: Concentration Analysis — Spend Share of Top 20% Highest-Spend Users (CTE)
-- Business Question: What percentage of total net spend is generated by the
-- top 20% of users (Pareto / concentration check)?
-- Expected Output Columns: total_users, top_20pct_users, top_20pct_spend_inr,
--                          total_spend_inr, top_20pct_share_pct
-- -----------------------------------------------------------------------------
WITH user_spend AS (
    SELECT
        user_id,
        SUM(signed_amount_inr) AS user_net_spend,
        NTILE(5) OVER (ORDER BY SUM(signed_amount_inr) DESC) AS spend_quintile
    FROM FACT_TRANSACTIONS
    WHERE transaction_status IN ('Completed', 'Refunded')
    GROUP BY user_id
)
SELECT
    COUNT(*) AS total_users,
    SUM(CASE WHEN spend_quintile = 1 THEN 1 ELSE 0 END) AS top_20pct_users,
    ROUND(SUM(CASE WHEN spend_quintile = 1 THEN user_net_spend ELSE 0 END), 2) AS top_20pct_spend_inr,
    ROUND(SUM(user_net_spend), 2) AS total_spend_inr,
    ROUND(
        SUM(CASE WHEN spend_quintile = 1 THEN user_net_spend ELSE 0 END) * 100.0
        / NULLIF(SUM(user_net_spend), 0),
        2
    ) AS top_20pct_share_pct
FROM user_spend;


-- -----------------------------------------------------------------------------
-- Query 10: Month-over-Month (MoM) Net Spend Growth using LAG()
-- Business Question: What is the month-over-month percentage change in net
-- personal spending across the 24-month horizon?
-- Expected Output Columns: year_month, net_spend_inr, prev_month_spend_inr, mom_growth_pct
-- -----------------------------------------------------------------------------
WITH monthly_spend AS (
    SELECT
        d.year_month,
        ROUND(SUM(t.signed_amount_inr), 2) AS net_spend_inr
    FROM FACT_TRANSACTIONS t
    JOIN DIM_DATE d ON t.transaction_date_key = d.date_key
    WHERE t.transaction_status IN ('Completed', 'Refunded')
    GROUP BY d.year_month
)
SELECT
    year_month,
    net_spend_inr,
    LAG(net_spend_inr) OVER (ORDER BY year_month) AS prev_month_spend_inr,
    ROUND(
        CASE
            WHEN LAG(net_spend_inr) OVER (ORDER BY year_month) > 0
            THEN ((net_spend_inr - LAG(net_spend_inr) OVER (ORDER BY year_month))
                  / LAG(net_spend_inr) OVER (ORDER BY year_month)) * 100
            ELSE NULL
        END, 2
    ) AS mom_growth_pct
FROM monthly_spend
ORDER BY year_month;


-- -----------------------------------------------------------------------------
-- Query 11: Above-Average Budget Breach Segments (Subquery)
-- Business Question: Which user segments have a budget breach rate strictly
-- above the overall platform average breach rate?
-- Expected Output Columns: user_segment, active_budgets, breach_count,
--                          segment_breach_rate_pct, overall_avg_breach_rate_pct
-- -----------------------------------------------------------------------------
SELECT
    v.user_segment,
    COUNT(*) AS active_budgets,
    SUM(v.is_budget_breach) AS breach_count,
    ROUND(SUM(v.is_budget_breach) * 100.0 / NULLIF(COUNT(*), 0), 2) AS segment_breach_rate_pct,
    (
        SELECT ROUND(SUM(is_budget_breach) * 100.0 / NULLIF(COUNT(*), 0), 2)
        FROM VW_MONTHLY_SPEND_VS_BUDGET
    ) AS overall_avg_breach_rate_pct
FROM VW_MONTHLY_SPEND_VS_BUDGET v
GROUP BY v.user_segment
HAVING (SUM(v.is_budget_breach) * 100.0 / NULLIF(COUNT(*), 0)) > (
    SELECT SUM(is_budget_breach) * 100.0 / NULLIF(COUNT(*), 0)
    FROM VW_MONTHLY_SPEND_VS_BUDGET
)
ORDER BY segment_breach_rate_pct DESC;


-- -----------------------------------------------------------------------------
-- Query 12: Weekend vs. Weekday Discretionary Spending & PL/SQL Budget Check Output
-- Business Question: How does average discretionary spend compare between
-- weekends and weekdays, and which months show the most PL/SQL-flagged breaches?
-- Expected Output Columns: is_weekend, expense_type, txn_count, avg_spend_inr, net_spend_inr
-- -----------------------------------------------------------------------------
SELECT
    d.is_weekend,
    c.expense_type,
    COUNT(t.transaction_id) AS txn_count,
    ROUND(AVG(CASE WHEN t.transaction_status = 'Completed' THEN t.amount_inr END), 2) AS avg_spend_inr,
    ROUND(SUM(t.signed_amount_inr), 2) AS net_spend_inr
FROM FACT_TRANSACTIONS t
JOIN DIM_DATE d ON t.transaction_date_key = d.date_key
JOIN DIM_CATEGORIES c ON t.category_id = c.category_id
WHERE t.transaction_status IN ('Completed', 'Refunded')
GROUP BY d.is_weekend, c.expense_type
ORDER BY c.expense_type, d.is_weekend DESC;

-- PL/SQL Budget Audit Query (run after SP_CHECK_MONTHLY_BUDGET)
SELECT
    budget_month,
    budget_status,
    COUNT(*) AS category_budget_count,
    ROUND(SUM(variance_inr), 2) AS total_variance_inr
FROM BUDGET_BREACH_AUDIT
GROUP BY budget_month, budget_status
ORDER BY budget_month, budget_status;
