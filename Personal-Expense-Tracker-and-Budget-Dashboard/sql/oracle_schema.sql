-- =============================================================================
-- Oracle Database Star Schema DDL & PL/SQL Budget Check
-- Project: Personal Expense Tracker and Budget Dashboard
-- Target Dialect: Oracle Database 19c / 21c+
-- =============================================================================

-- Clean up existing objects in dependency order (safe re-run)
BEGIN
    FOR t IN (
        SELECT table_name FROM user_tables
        WHERE table_name IN (
            'BUDGET_BREACH_AUDIT',
            'FACT_TRANSACTIONS',
            'FACT_MONTHLY_BUDGETS',
            'DIM_MERCHANTS',
            'DIM_ACCOUNTS',
            'DIM_CATEGORIES',
            'DIM_USERS',
            'DIM_DATE'
        )
    ) LOOP
        EXECUTE IMMEDIATE 'DROP TABLE ' || t.table_name || ' CASCADE CONSTRAINTS PURGE';
    END LOOP;
END;
/

-- =============================================================================
-- 1. DIMENSION TABLES
-- =============================================================================

CREATE TABLE DIM_DATE (
    date_key       NUMBER(8)     NOT NULL,
    full_date      DATE          NOT NULL,
    year           NUMBER(4)     NOT NULL,
    quarter        NUMBER(1)     NOT NULL,
    quarter_label  VARCHAR2(10)  NOT NULL,
    month_num      NUMBER(2)     NOT NULL,
    month_name     VARCHAR2(5)   NOT NULL,
    year_month     VARCHAR2(7)   NOT NULL,
    day_of_month   NUMBER(2)     NOT NULL,
    day_of_week    NUMBER(1)     NOT NULL,
    day_name       VARCHAR2(12)  NOT NULL,
    is_weekend     CHAR(1)       NOT NULL,
    is_month_end   CHAR(1)       NOT NULL,
    season         VARCHAR2(15)  NOT NULL,
    CONSTRAINT pk_dim_date PRIMARY KEY (date_key),
    CONSTRAINT uq_dim_date_full UNIQUE (full_date),
    CONSTRAINT chk_date_quarter CHECK (quarter BETWEEN 1 AND 4),
    CONSTRAINT chk_date_month CHECK (month_num BETWEEN 1 AND 12),
    CONSTRAINT chk_date_weekend CHECK (is_weekend IN ('Y', 'N')),
    CONSTRAINT chk_date_month_end CHECK (is_month_end IN ('Y', 'N'))
);

CREATE TABLE DIM_USERS (
    user_id            VARCHAR2(10)  NOT NULL,
    user_segment       VARCHAR2(30)  NOT NULL,
    age_group          VARCHAR2(10)  NOT NULL,
    city               VARCHAR2(30)  NOT NULL,
    city_tier          VARCHAR2(10)  NOT NULL,
    monthly_income_inr NUMBER(10,2)  NOT NULL,
    income_bracket     VARCHAR2(15)  NOT NULL,
    savings_goal_pct   NUMBER(3)     NOT NULL,
    onboarding_date    DATE          NOT NULL,
    CONSTRAINT pk_dim_users PRIMARY KEY (user_id),
    CONSTRAINT chk_user_segment CHECK (
        user_segment IN ('Student', 'Early Career', 'Mid-Career Professional', 'Freelancer')
    ),
    CONSTRAINT chk_user_tier CHECK (city_tier IN ('Tier 1', 'Tier 2', 'Tier 3')),
    CONSTRAINT chk_user_income CHECK (monthly_income_inr > 0),
    CONSTRAINT chk_user_savings CHECK (savings_goal_pct BETWEEN 5 AND 60)
);

CREATE TABLE DIM_CATEGORIES (
    category_id    VARCHAR2(10)  NOT NULL,
    category_name  VARCHAR2(40)  NOT NULL,
    sub_category   VARCHAR2(40)  NOT NULL,
    expense_type   VARCHAR2(15)  NOT NULL,
    is_fixed_cost  CHAR(1)       NOT NULL,
    CONSTRAINT pk_dim_categories PRIMARY KEY (category_id),
    CONSTRAINT chk_cat_exp_type CHECK (
        expense_type IN ('Essential', 'Discretionary', 'Unclassified')
    ),
    CONSTRAINT chk_cat_fixed CHECK (is_fixed_cost IN ('Y', 'N'))
);

CREATE TABLE DIM_ACCOUNTS (
    account_id       VARCHAR2(10)  NOT NULL,
    user_id          VARCHAR2(10)  NOT NULL,
    account_type     VARCHAR2(20)  NOT NULL,
    bank_or_provider VARCHAR2(30)  NOT NULL,
    payment_channel  VARCHAR2(20)  NOT NULL,
    is_active        CHAR(1)       NOT NULL,
    CONSTRAINT pk_dim_accounts PRIMARY KEY (account_id),
    CONSTRAINT fk_acc_user FOREIGN KEY (user_id) REFERENCES DIM_USERS (user_id),
    CONSTRAINT chk_acc_type CHECK (
        account_type IN ('UPI Wallet', 'Debit Card', 'Credit Card', 'Savings Bank', 'Cash')
    ),
    CONSTRAINT chk_acc_active CHECK (is_active IN ('Y', 'N'))
);

CREATE TABLE DIM_MERCHANTS (
    merchant_id            VARCHAR2(10)  NOT NULL,
    merchant_name          VARCHAR2(40)  NOT NULL,
    default_category_id    VARCHAR2(10)  NOT NULL,
    merchant_type          VARCHAR2(25)  NOT NULL,
    city_tier_availability VARCHAR2(20)  NOT NULL,
    CONSTRAINT pk_dim_merchants PRIMARY KEY (merchant_id),
    CONSTRAINT fk_mch_def_cat FOREIGN KEY (default_category_id) REFERENCES DIM_CATEGORIES (category_id)
);

-- =============================================================================
-- 2. FACT TABLES
-- =============================================================================

CREATE TABLE FACT_MONTHLY_BUDGETS (
    budget_id            VARCHAR2(12)  NOT NULL,
    user_id              VARCHAR2(10)  NOT NULL,
    category_id          VARCHAR2(10)  NOT NULL,
    budget_month         VARCHAR2(7)   NOT NULL,
    month_start_date_key NUMBER(8)     NOT NULL,
    budget_limit_inr     NUMBER(10,2)  NOT NULL,
    alert_threshold_pct  NUMBER(3)     NOT NULL,
    CONSTRAINT pk_fact_budgets PRIMARY KEY (budget_id),
    CONSTRAINT uq_budget_grain UNIQUE (user_id, category_id, budget_month),
    CONSTRAINT fk_bdg_user FOREIGN KEY (user_id) REFERENCES DIM_USERS (user_id),
    CONSTRAINT fk_bdg_cat FOREIGN KEY (category_id) REFERENCES DIM_CATEGORIES (category_id),
    CONSTRAINT fk_bdg_date FOREIGN KEY (month_start_date_key) REFERENCES DIM_DATE (date_key),
    CONSTRAINT chk_bdg_limit CHECK (budget_limit_inr > 0),
    CONSTRAINT chk_bdg_alert CHECK (alert_threshold_pct BETWEEN 50 AND 100)
);

CREATE TABLE FACT_TRANSACTIONS (
    transaction_id        VARCHAR2(12)   NOT NULL,
    user_id               VARCHAR2(10)   NOT NULL,
    account_id            VARCHAR2(10)   NOT NULL,
    category_id           VARCHAR2(10)   NOT NULL,
    raw_category_name     VARCHAR2(40)   NOT NULL,
    merchant_id           VARCHAR2(10)   NOT NULL,
    transaction_date_key  NUMBER(8)      NOT NULL,
    posted_date_key       NUMBER(8)      NULL,
    transaction_date      DATE           NOT NULL,
    posted_date           DATE           NULL,
    transaction_type      VARCHAR2(10)   NOT NULL,
    amount_inr            NUMBER(10,2)   NOT NULL,
    signed_amount_inr     NUMBER(10,2)   NULL,
    payment_mode          VARCHAR2(20)   NOT NULL,
    transaction_status    VARCHAR2(15)   NOT NULL,
    is_recurring          CHAR(1)        NOT NULL,
    is_weekend_txn        CHAR(1)        NOT NULL,
    notes                 VARCHAR2(120)  NULL,
    categorisation_source VARCHAR2(30)   NOT NULL,
    was_uncategorised     CHAR(1)        NOT NULL,
    CONSTRAINT pk_fact_transactions PRIMARY KEY (transaction_id),
    CONSTRAINT fk_txn_user FOREIGN KEY (user_id) REFERENCES DIM_USERS (user_id),
    CONSTRAINT fk_txn_account FOREIGN KEY (account_id) REFERENCES DIM_ACCOUNTS (account_id),
    CONSTRAINT fk_txn_category FOREIGN KEY (category_id) REFERENCES DIM_CATEGORIES (category_id),
    CONSTRAINT fk_txn_merchant FOREIGN KEY (merchant_id) REFERENCES DIM_MERCHANTS (merchant_id),
    CONSTRAINT fk_txn_date FOREIGN KEY (transaction_date_key) REFERENCES DIM_DATE (date_key),
    CONSTRAINT fk_txn_posted_date FOREIGN KEY (posted_date_key) REFERENCES DIM_DATE (date_key),
    CONSTRAINT chk_txn_type CHECK (transaction_type IN ('Expense', 'Refund')),
    CONSTRAINT chk_txn_amount CHECK (amount_inr > 0 AND amount_inr < 1000000),
    CONSTRAINT chk_txn_status CHECK (
        transaction_status IN ('Completed', 'Refunded', 'Pending', 'Cancelled')
    ),
    CONSTRAINT chk_txn_posted_ge_txn CHECK (
        posted_date IS NULL OR posted_date >= transaction_date
    ),
    CONSTRAINT chk_txn_rec CHECK (is_recurring IN ('Y', 'N')),
    CONSTRAINT chk_txn_wknd CHECK (is_weekend_txn IN ('Y', 'N')),
    CONSTRAINT chk_txn_was_uncat CHECK (was_uncategorised IN ('Y', 'N'))
);

-- Audit table populated by PL/SQL budget check procedure
CREATE TABLE BUDGET_BREACH_AUDIT (
    audit_id            NUMBER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    checked_at          TIMESTAMP DEFAULT SYSTIMESTAMP NOT NULL,
    budget_month        VARCHAR2(7)   NOT NULL,
    user_id             VARCHAR2(10)  NOT NULL,
    category_id         VARCHAR2(10)  NOT NULL,
    budget_limit_inr    NUMBER(10,2)  NOT NULL,
    net_spend_inr       NUMBER(10,2)  NOT NULL,
    utilization_pct     NUMBER(7,2)   NOT NULL,
    budget_status       VARCHAR2(15)  NOT NULL,
    variance_inr        NUMBER(10,2)  NOT NULL
);

-- =============================================================================
-- 3. PERFORMANCE INDEXES
-- =============================================================================
CREATE INDEX idx_txn_user_date ON FACT_TRANSACTIONS (user_id, transaction_date_key);
CREATE INDEX idx_txn_cat_status ON FACT_TRANSACTIONS (category_id, transaction_status);
CREATE INDEX idx_txn_posted_date ON FACT_TRANSACTIONS (posted_date_key);
CREATE INDEX idx_bdg_month_user ON FACT_MONTHLY_BUDGETS (budget_month, user_id);
CREATE INDEX idx_acc_user ON DIM_ACCOUNTS (user_id);

-- =============================================================================
-- 4. PL/SQL BUDGET CHECK FUNCTION & PROCEDURE (Project #9 Requirement)
-- =============================================================================

CREATE OR REPLACE FUNCTION FN_GET_BUDGET_STATUS (
    p_net_spend       IN NUMBER,
    p_budget_limit    IN NUMBER,
    p_alert_threshold IN NUMBER DEFAULT 85
) RETURN VARCHAR2
IS
    v_util_pct NUMBER;
BEGIN
    IF p_budget_limit IS NULL OR p_budget_limit <= 0 THEN
        RETURN 'INVALID_BUDGET';
    END IF;

    v_util_pct := (NVL(p_net_spend, 0) / p_budget_limit) * 100;

    IF v_util_pct > 100 THEN
        RETURN 'BREACH';
    ELSIF v_util_pct >= NVL(p_alert_threshold, 85) THEN
        RETURN 'WARNING';
    ELSE
        RETURN 'WITHIN_BUDGET';
    END IF;
END FN_GET_BUDGET_STATUS;
/

CREATE OR REPLACE PROCEDURE SP_CHECK_MONTHLY_BUDGET (
    p_budget_month IN VARCHAR2
)
IS
    v_breach_count  NUMBER := 0;
    v_warning_count NUMBER := 0;
    v_total_checked NUMBER := 0;
BEGIN
    DELETE FROM BUDGET_BREACH_AUDIT WHERE budget_month = p_budget_month;

    INSERT INTO BUDGET_BREACH_AUDIT (
        budget_month, user_id, category_id, budget_limit_inr,
        net_spend_inr, utilization_pct, budget_status, variance_inr
    )
    SELECT
        b.budget_month,
        b.user_id,
        b.category_id,
        b.budget_limit_inr,
        NVL(SUM(t.signed_amount_inr), 0) AS net_spend_inr,
        ROUND((NVL(SUM(t.signed_amount_inr), 0) / b.budget_limit_inr) * 100, 2) AS utilization_pct,
        FN_GET_BUDGET_STATUS(
            NVL(SUM(t.signed_amount_inr), 0),
            b.budget_limit_inr,
            b.alert_threshold_pct
        ) AS budget_status,
        ROUND(NVL(SUM(t.signed_amount_inr), 0) - b.budget_limit_inr, 2) AS variance_inr
    FROM FACT_MONTHLY_BUDGETS b
    LEFT JOIN FACT_TRANSACTIONS t
        ON t.user_id = b.user_id
       AND t.category_id = b.category_id
       AND TO_CHAR(t.transaction_date, 'YYYY-MM') = b.budget_month
       AND t.transaction_status IN ('Completed', 'Refunded')
    WHERE b.budget_month = p_budget_month
    GROUP BY
        b.budget_month, b.user_id, b.category_id,
        b.budget_limit_inr, b.alert_threshold_pct;

    SELECT
        COUNT(*),
        SUM(CASE WHEN budget_status = 'BREACH' THEN 1 ELSE 0 END),
        SUM(CASE WHEN budget_status = 'WARNING' THEN 1 ELSE 0 END)
    INTO v_total_checked, v_breach_count, v_warning_count
    FROM BUDGET_BREACH_AUDIT
    WHERE budget_month = p_budget_month;

    COMMIT;

    DBMS_OUTPUT.PUT_LINE(
        'Month ' || p_budget_month || ': Checked=' || v_total_checked ||
        ', Breaches=' || v_breach_count || ', Warnings=' || v_warning_count
    );
END SP_CHECK_MONTHLY_BUDGET;
/
