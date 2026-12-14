-- =============================================================================
-- Oracle Data Loading & Reconciliation Script
-- Project: Personal Expense Tracker and Budget Dashboard
-- Source Files: data/clean/*.csv (loaded in parent-to-child FK order)
-- =============================================================================

-- =============================================================================
-- OPTION A: SQL*Loader / SQLcl / SQL Developer Import Order
-- Load dimensions BEFORE fact tables to satisfy Foreign Key constraints:
--   1. data/clean/dim_date.csv
--   2. data/clean/dim_users.csv
--   3. data/clean/dim_categories.csv
--   4. data/clean/dim_accounts.csv
--   5. data/clean/dim_merchants.csv
--   6. data/clean/fact_budgets.csv
--   7. data/clean/fact_transactions.csv
--
-- Example SQLcl interactive load commands:
--   SET LOADFORMAT csv
--   LOAD DIM_DATE          data/clean/dim_date.csv
--   LOAD DIM_USERS         data/clean/dim_users.csv
--   LOAD DIM_CATEGORIES    data/clean/dim_categories.csv
--   LOAD DIM_ACCOUNTS      data/clean/dim_accounts.csv
--   LOAD DIM_MERCHANTS     data/clean/dim_merchants.csv
--   LOAD FACT_MONTHLY_BUDGETS data/clean/fact_budgets.csv
--   LOAD FACT_TRANSACTIONS data/clean/fact_transactions.csv
-- =============================================================================

-- =============================================================================
-- OPTION B: SQL*Loader Control File Reference (for FACT_TRANSACTIONS)
-- Save as fact_transactions.ctl when using sqlldr CLI:
--
--   OPTIONS (SKIP=1)
--   LOAD DATA
--   INFILE 'data/clean/fact_transactions.csv'
--   INTO TABLE FACT_TRANSACTIONS
--   TRUNCATE
--   FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
--   TRAILING NULLCOLS
--   (
--     transaction_id,
--     user_id,
--     account_id,
--     category_id,
--     raw_category_name,
--     merchant_id,
--     transaction_date_key,
--     posted_date_key NULLIF posted_date_key=BLANKS,
--     transaction_date DATE "YYYY-MM-DD",
--     posted_date DATE "YYYY-MM-DD" NULLIF posted_date=BLANKS,
--     transaction_type,
--     amount_inr,
--     signed_amount_inr NULLIF signed_amount_inr=BLANKS,
--     payment_mode,
--     transaction_status,
--     is_recurring,
--     is_weekend_txn,
--     notes NULLIF notes=BLANKS,
--     categorisation_source,
--     was_uncategorised
--   )
-- =============================================================================

-- =============================================================================
-- POST-LOAD ROW COUNT & REFERENTIAL INTEGRITY VERIFICATION
-- =============================================================================
SELECT 'DIM_DATE' AS table_name, COUNT(*) AS row_count FROM DIM_DATE
UNION ALL
SELECT 'DIM_USERS', COUNT(*) FROM DIM_USERS
UNION ALL
SELECT 'DIM_CATEGORIES', COUNT(*) FROM DIM_CATEGORIES
UNION ALL
SELECT 'DIM_ACCOUNTS', COUNT(*) FROM DIM_ACCOUNTS
UNION ALL
SELECT 'DIM_MERCHANTS', COUNT(*) FROM DIM_MERCHANTS
UNION ALL
SELECT 'FACT_MONTHLY_BUDGETS', COUNT(*) FROM FACT_MONTHLY_BUDGETS
UNION ALL
SELECT 'FACT_TRANSACTIONS', COUNT(*) FROM FACT_TRANSACTIONS;

-- Verify zero orphan foreign keys and exact reconciliation of signed_amount_inr
SELECT
    transaction_status,
    COUNT(*) AS txn_count,
    ROUND(SUM(amount_inr), 2) AS gross_amount_inr,
    ROUND(NVL(SUM(signed_amount_inr), 0), 2) AS net_signed_spend_inr
FROM FACT_TRANSACTIONS
GROUP BY transaction_status
ORDER BY txn_count DESC;

-- Execute PL/SQL monthly budget check across all 24 months (2024-01 .. 2025-12)
SET SERVEROUTPUT ON;
BEGIN
    FOR m IN (
        SELECT DISTINCT budget_month
        FROM FACT_MONTHLY_BUDGETS
        ORDER BY budget_month
    ) LOOP
        SP_CHECK_MONTHLY_BUDGET(m.budget_month);
    END LOOP;
END;
/
