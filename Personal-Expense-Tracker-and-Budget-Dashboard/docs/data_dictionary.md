# Data Dictionary — Personal Expense Tracker and Budget Dashboard

This data dictionary documents all seven interconnected tables in `data/clean/` (and their raw equivalents in `data/raw/`). Column names and types are aligned across Python (`pandas`), Oracle SQL (`sql/oracle_schema.sql`), Power BI, and Streamlit.

---

## Key Business Rules
1. **Primary & Foreign Keys:** All PKs are non-null and unique after cleaning. `fact_transactions` enforces referential integrity against `dim_users`, `dim_accounts`, `dim_categories`, `dim_merchants`, and `dim_date` (via both `transaction_date_key` and role-playing `posted_date_key`).
2. **Nullable Settlement Columns:** `Pending` and `Cancelled` transactions legitimately have `NULL` in `posted_date`, `posted_date_key`, and `signed_amount_inr`. They must **never** be coerced to `0`.
3. **Refund Netting:** `Refund` transactions (`transaction_status = 'Refunded'`) hold a positive gross `amount_inr` and a negative `signed_amount_inr` so `SUM(signed_amount_inr)` yields exact net spend.
4. **Categorisation Audit:** `categorisation_source` and `was_uncategorised` are added by `scripts/clean_data.py` to preserve full traceability when `CAT999` (`Uncategorised`) expenses are classified via merchant lookup or keyword rules.
5. **Zero-Budget Guard:** `fact_budgets.budget_limit_inr` is strictly `> 0`; zero/negative budget entries are quarantined during cleaning to prevent division-by-zero in utilization KPIs.

---

## 1. `dim_users` (120 rows)
| Column Name | Data Type | Key / Nullability | Description | Example Value | Validation Rule |
|---|---|---|---|---|---|
| `user_id` | `VARCHAR2(10)` | **PK**, NOT NULL | Unique synthetic user ID | `USR001` | Matches `^USR\d{3}$` |
| `user_segment` | `VARCHAR2(30)` | NOT NULL | User lifecycle/occupation segment | `Early Career` | `Student`, `Early Career`, `Mid-Career Professional`, `Freelancer` |
| `age_group` | `VARCHAR2(10)` | NOT NULL | Age bracket (aggregate analytics only) | `25-34` | `18-24`, `25-34`, `35-44`, `45-54` |
| `city` | `VARCHAR2(30)` | NOT NULL | City of residence | `Bengaluru` | Canonical city name |
| `city_tier` | `VARCHAR2(10)` | NOT NULL | Cost-of-living city tier | `Tier 1` | `Tier 1`, `Tier 2`, `Tier 3` (imputed from `city` if missing) |
| `monthly_income_inr` | `NUMBER(10,2)` | NOT NULL | Synthetic monthly income (INR) | `65000.00` | `> 0` |
| `income_bracket` | `VARCHAR2(15)` | NOT NULL | Banded monthly income | `35K - 75K` | `< 35K`, `35K - 75K`, `75K - 130K`, `130K+` |
| `savings_goal_pct` | `NUMBER(3)` | NOT NULL | Target monthly savings % | `20` | `5` to `60` |
| `onboarding_date` | `DATE` | NOT NULL | User signup date | `2023-06-15` | Valid ISO `YYYY-MM-DD` |

---

## 2. `dim_categories` (22 rows)
| Column Name | Data Type | Key / Nullability | Description | Example Value | Validation Rule |
|---|---|---|---|---|---|
| `category_id` | `VARCHAR2(10)` | **PK**, NOT NULL | Sub-category ID | `CAT005` | Matches `^CAT\d{3}$` |
| `category_name` | `VARCHAR2(40)` | NOT NULL | Major expense category | `Dining & Food Delivery` | 11 canonical categories incl. `Uncategorised` |
| `sub_category` | `VARCHAR2(40)` | NOT NULL | Detailed sub-category | `Food Delivery Apps` | Non-empty trimmed string |
| `expense_type` | `VARCHAR2(15)` | NOT NULL | Essential vs. discretionary | `Discretionary` | `Essential`, `Discretionary`, `Unclassified` |
| `is_fixed_cost` | `CHAR(1)` | NOT NULL | Recurring fixed obligation flag | `N` | `Y` or `N` |

---

## 3. `dim_accounts` (~463 rows)
| Column Name | Data Type | Key / Nullability | Description | Example Value | Validation Rule |
|---|---|---|---|---|---|
| `account_id` | `VARCHAR2(10)` | **PK**, NOT NULL | Payment account ID | `ACC0001` | Matches `^ACC\d{4}$` |
| `user_id` | `VARCHAR2(10)` | **FK -> dim_users**, NOT NULL | Account owner | `USR001` | Must exist in `dim_users` |
| `account_type` | `VARCHAR2(20)` | NOT NULL | Instrument type | `UPI Wallet` | `UPI Wallet`, `Debit Card`, `Credit Card`, `Savings Bank`, `Cash` |
| `bank_or_provider` | `VARCHAR2(30)` | NOT NULL | Bank or wallet provider | `PhonePe / HDFC` | Non-empty trimmed string |
| `payment_channel` | `VARCHAR2(20)` | NOT NULL | Channel grouping | `Digital UPI` | `Digital UPI`, `Card`, `NetBanking`, `Cash` |
| `is_active` | `CHAR(1)` | NOT NULL | Active account indicator | `Y` | Standardized to `Y` / `N` |

---

## 4. `dim_merchants` (67 rows clean, incl. `MCH000`)
| Column Name | Data Type | Key / Nullability | Description | Example Value | Validation Rule |
|---|---|---|---|---|---|
| `merchant_id` | `VARCHAR2(10)` | **PK**, NOT NULL | Merchant ID | `MCH013` | Matches `^MCH\d{3}$` |
| `merchant_name` | `VARCHAR2(40)` | NOT NULL | Merchant display name | `Swiggy` | Non-empty trimmed string |
| `default_category_id` | `VARCHAR2(10)` | **FK -> dim_categories**, NOT NULL | Default category mapping | `CAT005` | Must exist in `dim_categories` |
| `merchant_type` | `VARCHAR2(25)` | NOT NULL | Merchant business type | `Online` | `Online`, `Offline Retail`, `Subscription`, `Utility Provider`, `P2P / Unverified` |
| `city_tier_availability` | `VARCHAR2(20)` | NOT NULL | Tier coverage | `All Tiers` | `All Tiers`, `Tier 1-2` |

---

## 5. `dim_date` (731 rows: `2024-01-01` to `2025-12-31`)
| Column Name | Data Type | Key / Nullability | Description | Example Value | Validation Rule |
|---|---|---|---|---|---|
| `date_key` | `NUMBER(8)` | **PK**, NOT NULL | Integer date key (`YYYYMMDD`) | `20240229` | Unique `YYYYMMDD` |
| `full_date` | `DATE` | NOT NULL | Calendar date | `2024-02-29` | Valid ISO date |
| `year` | `NUMBER(4)` | NOT NULL | Calendar year | `2024` | `2024` or `2025` |
| `quarter` | `NUMBER(1)` | NOT NULL | Quarter number | `1` | `1` to `4` |
| `quarter_label` | `VARCHAR2(10)` | NOT NULL | Quarter label | `Q1-2024` | `Q[1-4]-YYYY` |
| `month_num` | `NUMBER(2)` | NOT NULL | Month integer | `2` | `1` to `12` |
| `month_name` | `VARCHAR2(5)` | NOT NULL | Short month name | `Feb` | `Jan`–`Dec` |
| `year_month` | `VARCHAR2(7)` | NOT NULL | Year-Month string | `2024-02` | `YYYY-MM` |
| `day_of_month` | `NUMBER(2)` | NOT NULL | Day of month | `29` | `1` to `31` |
| `day_of_week` | `NUMBER(1)` | NOT NULL | Day of week (`1`=Mon..`7`=Sun) | `4` | `1` to `7` |
| `day_name` | `VARCHAR2(12)` | NOT NULL | Weekday name | `Thursday` | `Monday`–`Sunday` |
| `is_weekend` | `CHAR(1)` | NOT NULL | Weekend indicator | `N` | `Y` or `N` |
| `is_month_end` | `CHAR(1)` | NOT NULL | Month-end boundary flag | `Y` | `Y` or `N` |
| `season` | `VARCHAR2(15)` | NOT NULL | Spending season | `Winter` | `Winter`, `Summer`, `Monsoon`, `Festive` |

---

## 6. `fact_budgets` (~34,545 clean rows)
| Column Name | Data Type | Key / Nullability | Description | Example Value | Validation Rule |
|---|---|---|---|---|---|
| `budget_id` | `VARCHAR2(12)` | **PK**, NOT NULL | Unique budget row ID | `BDG000001` | Unique `^BDG\d{6}$` |
| `user_id` | `VARCHAR2(10)` | **FK -> dim_users**, NOT NULL | User ID | `USR001` | Exists in `dim_users` |
| `category_id` | `VARCHAR2(10)` | **FK -> dim_categories**, NOT NULL | Budgeted sub-category | `CAT005` | Exists in `dim_categories` |
| `budget_month` | `VARCHAR2(7)` | NOT NULL | Budget month (`YYYY-MM`) | `2024-01` | `YYYY-MM` |
| `month_start_date_key` | `NUMBER(8)` | **FK -> dim_date**, NOT NULL | First day of month key | `20240101` | Exists in `dim_date` |
| `budget_limit_inr` | `NUMBER(10,2)` | NOT NULL | Monthly cap in INR | `1800.00` | Strictly `> 0` |
| `alert_threshold_pct` | `NUMBER(3)` | NOT NULL | Warning alert % | `85` | `50` to `100` |

---

## 7. `fact_transactions` (~35,825 clean rows)
| Column Name | Data Type | Key / Nullability | Description | Example Value | Validation Rule |
|---|---|---|---|---|---|
| `transaction_id` | `VARCHAR2(12)` | **PK**, NOT NULL | Unique transaction ID | `TXN000001` | Unique after deduplication |
| `user_id` | `VARCHAR2(10)` | **FK -> dim_users**, NOT NULL | User ID | `USR001` | Exists in `dim_users` |
| `account_id` | `VARCHAR2(10)` | **FK -> dim_accounts**, NOT NULL | Account ID | `ACC0001` | Exists in `dim_accounts` |
| `category_id` | `VARCHAR2(10)` | **FK -> dim_categories**, NOT NULL | Cleaned category ID | `CAT005` | Exists in `dim_categories` |
| `raw_category_name` | `VARCHAR2(40)` | NOT NULL | Standardized category label | `Dining & Food Delivery` | Trimmed canonical label |
| `merchant_id` | `VARCHAR2(10)` | **FK -> dim_merchants**, NOT NULL | Merchant ID | `MCH013` | Exists in `dim_merchants` |
| `transaction_date_key` | `NUMBER(8)` | **FK -> dim_date**, NOT NULL | Purchase date key | `20240229` | Exists in `dim_date` |
| `posted_date_key` | `NUMBER(8)` | **FK -> dim_date**, **NULLABLE** | Settlement date key | `20240301` | `NULL` if Pending/Cancelled; `>= transaction_date_key` |
| `transaction_date` | `DATE` | NOT NULL | ISO purchase date | `2024-02-29` | Valid `YYYY-MM-DD` |
| `posted_date` | `DATE` | **NULLABLE** | ISO settlement date | `2024-03-01` | `NULL` if Pending/Cancelled; `>= transaction_date` |
| `transaction_type` | `VARCHAR2(10)` | NOT NULL | Expense or Refund | `Expense` | `Expense`, `Refund` |
| `amount_inr` | `NUMBER(10,2)` | NOT NULL | Gross positive amount | `425.50` | `> 0` and `< 1000000` |
| `signed_amount_inr` | `NUMBER(10,2)` | **NULLABLE** | Net spend (+Expense / -Refund) | `425.50` | `NULL` if Pending/Cancelled |
| `payment_mode` | `VARCHAR2(20)` | NOT NULL | Standardized payment mode | `UPI Wallet` | Canonical instrument type |
| `transaction_status` | `VARCHAR2(15)` | NOT NULL | Transaction status | `Completed` | `Completed`, `Refunded`, `Pending`, `Cancelled` |
| `is_recurring` | `CHAR(1)` | NOT NULL | Fixed recurring indicator | `N` | `Y` or `N` |
| `is_weekend_txn` | `CHAR(1)` | NOT NULL | Weekend indicator | `N` | `Y` or `N` |
| `notes` | `VARCHAR2(120)` | **NULLABLE** | Description / memo | `Food Delivery Apps at Swiggy` | Trimmed text or `NULL` |
| `categorisation_source` | `VARCHAR2(30)` | NOT NULL | Audit trail of categorisation | `Merchant Lookup` | `Original`, `Merchant Lookup`, `Keyword Rule`, `Remained Uncategorised` |
| `was_uncategorised` | `CHAR(1)` | NOT NULL | Raw `CAT999` audit flag | `N` | `Y` or `N` |
