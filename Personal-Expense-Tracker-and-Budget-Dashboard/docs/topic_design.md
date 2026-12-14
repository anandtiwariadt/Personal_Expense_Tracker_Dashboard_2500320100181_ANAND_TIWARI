# Topic Design: Personal Expense Tracker and Budget Dashboard

**Domain:** Banking and Finance (Personal Finance & Consumer Budgeting)  
**Project Slug:** `Personal-Expense-Tracker-and-Budget-Dashboard`  
**Currency Unit:** Indian Rupee (INR / ₹)  
**Analysis Window:** 24 Months (`2024-01-01` to `2025-12-31`, including leap-year and month-end boundary dates)

---

## 1. Fictional Organization & Context
**FinPulse Personal Finance Analytics** is a consumer personal-finance and expense-tracking platform built for urban and semi-urban individuals in India. Users link multiple payment accounts (UPI wallets, debit cards, credit cards, savings accounts, and cash logs), record daily expenses and merchant refunds, and configure monthly category-level spending budgets.

Because users frequently leave transactions uncategorised, receive delayed merchant refunds across month-end boundaries, or split spending across multiple channels, FinPulse's analytics team needs an end-to-end, reconciled data warehouse and dashboard pipeline. This pipeline cleans raw transaction logs, categorises uncategorised records, enforces Oracle PL/SQL monthly budget checks, and delivers interactive Power BI and Streamlit dashboards for budget discipline and spend optimization.

---

## 2. Primary Entity and Fact Grain
- **Primary Entity:** Personal Financial Transaction (`FACT_TRANSACTIONS`).
- **Primary Fact Grain:** **One row per posted, pending, refunded, or cancelled personal financial transaction** initiated by a user (`user_id`) through a payment account (`account_id`) at a merchant (`merchant_id`) on a `transaction_date`.
- **Secondary Fact Grain (Budget Table):** `FACT_MONTHLY_BUDGETS` — **one row per `(user_id, category_id, budget_month)`**, storing the user's allocated monthly spending cap (`budget_limit_inr`) and alert threshold (`alert_threshold_pct`). This separate grain allows exact reconciliation between transaction-level monthly totals and category-level monthly budgets without double-counting budget limits across individual transactions.

---

## 3. Outcomes to Analyze
1. **Budget Breach Flag (`is_budget_breach`, binary 1/0 at user-category-month grain):** Whether settled net monthly spending in a category exceeds the user's `budget_limit_inr`.
2. **Budget Utilization Rate (`utilization_pct`, continuous):** Ratio of net monthly spend to allocated monthly budget limit.
3. **Net Spend (`signed_amount_inr`, continuous):** Positive for settled `Expense` transactions, negative (offsetting) for `Refund` transactions, and `NULL` for unsettled `Pending` or `Cancelled` rows so unresolved entries do not distort spend totals.
4. **Transaction Exception Outcomes:** `Refunded` transactions (offsetting gross spend), `Uncategorised` expenses requiring Python categorisation audit, and `Pending`/`Cancelled` non-completed entries.

---

## 4. Interconnected Tables (Star Schema + Budget Fact)
The schema consists of **seven interconnected tables** (five dimensions including `DIM_DATE`, one primary transaction fact table, and one monthly budget fact table):

| Table Name | Role | Primary Key | Foreign Keys | Approx. Rows |
|---|---|---|---|---|
| `DIM_USERS` | User profile & income segment | `user_id` | — | 120 |
| `DIM_CATEGORIES` | Expense category & essentiality | `category_id` | — | 22 |
| `DIM_ACCOUNTS` | Payment account & channel | `account_id` | `user_id` -> `DIM_USERS` | ~300 |
| `DIM_MERCHANTS` | Merchant & default category | `merchant_id` | `default_category_id` -> `DIM_CATEGORIES` | ~85 |
| `DIM_DATE` | Calendar & boundary attributes | `date_key` | — | 731 |
| `FACT_MONTHLY_BUDGETS` | Monthly category budget targets | `budget_id` | `user_id`, `category_id`, `month_start_date_key` -> `DIM_DATE` | ~14,400 |
| `FACT_TRANSACTIONS` | Transaction-level ledger | `transaction_id` | `user_id`, `account_id`, `category_id`, `merchant_id`, `transaction_date_key`, `posted_date_key` -> `DIM_DATE` | ~24,000 |

**Role-Playing Date:** `DIM_DATE` links to `FACT_TRANSACTIONS` via both `transaction_date_key` (when the purchase occurred) and `posted_date_key` (when it settled, which may cross a month-end boundary).

---

## 5. Slicing Dimensions
- **Time:** Year (`2024`, `2025`), Quarter (`Q1`–`Q4`), Month (`YYYY-MM`), Day of Week, `is_weekend`, `is_month_end`, `season`.
- **Category:** `category_name` (11 categories including `Uncategorised`), `sub_category`, `expense_type` (`Essential`, `Discretionary`, `Unclassified`), `is_fixed_cost`.
- **Geography / Channel:** `city`, `city_tier` (`Tier 1`, `Tier 2`, `Tier 3`), `payment_channel` (`Digital UPI`, `Card`, `NetBanking`, `Cash`), `account_type`, `merchant_type`.
- **Segment:** `user_segment` (`Student`, `Early Career`, `Mid-Career Professional`, `Freelancer`), `income_bracket`, `transaction_type` (`Expense`, `Refund`), `transaction_status` (`Completed`, `Pending`, `Refunded`, `Cancelled`).
- **People:** `user_id` (anonymized `USR001`–`USR120`), `age_group`.

---

## 6. Realistic Drivers, Noise, and Seasonality
1. **User Segment & Income Level:** `Mid-Career Professional` users earn and spend more in absolute terms (higher rent, travel, healthcare), whereas `Student` and `Early Career` segments allocate higher shares to `Dining & Food Delivery` and `Entertainment & Subscriptions`. `Freelancer` users exhibit higher spending variance and higher budget-breach incidence.
2. **Expense Type (Essential vs. Discretionary):** `Essential` categories (`Housing & Rent`, `Utilities & Bills`, `Groceries`) remain steady with low breach rates, while `Discretionary` categories (`Dining & Food Delivery`, `Shopping & Lifestyle`, `Travel`) drive most overspending.
3. **Payment Channel Friction:** `Credit Card` and `Digital UPI` transactions carry higher ticket sizes and more frequent impulse purchases than `Cash`.
4. **Weekend & Payday / Month-End Effects:** Discretionary transactions increase by ~30% on weekends and in days 1–7 post-salary credit, whereas rent, utilities, and subscriptions cluster on days 1–5 and month-end boundary dates (days 28–31).
5. **City Tier Cost-of-Living:** `Tier 1` cities carry ~1.30x higher housing and dining expenses than `Tier 2` and ~1.55x higher than `Tier 3`.
6. **Seasonality & Noise:** October–November (festive shopping season) elevates `Shopping & Lifestyle`, `Dining`, and `Travel` by 35–50%; December boosts `Travel` and `Entertainment` by ~25%; June–July raises `Education & Upskilling` and `Healthcare`. Transaction amounts follow log-normal noise around category-segment means.

---

## 7. Key Performance Indicators (KPIs)
| # | KPI Name | Formula | Numerator | Denominator | Period |
|---|---|---|---|---|---|
| 1 | **Total Settled Transactions** | `COUNT(transaction_id)` where status in (`Completed`, `Refunded`) | Settled transactions | — | Selected period |
| 2 | **Total Gross Expense (INR)** | `SUM(amount_inr)` where `type='Expense'` and `status='Completed'` | Gross expense amount | — | Monthly / Full period |
| 3 | **Total Refund Amount (INR)** | `SUM(amount_inr)` where `type='Refund'` and `status='Refunded'` | Refund amount | — | Monthly / Full period |
| 4 | **Net Spend (INR)** | `Total Gross Expense - Total Refund Amount` | Sum of `signed_amount_inr` (settled) | — | Monthly / Full period |
| 5 | **Average & Median Expense (INR)** | `MEAN(amount_inr)` and `MEDIAN(amount_inr)` for completed expenses | Total gross expense (for mean) | Completed expense count | Selected period |
| 6 | **Budget Utilization Rate (%)** | `(Net Spend / Total Budget Limit) * 100` | Net monthly spend | Sum of `budget_limit_inr` (> 0) | Monthly |
| 7 | **Budget Breach Rate (%)** | `(Breached Budgets / Total Active Budgets) * 100` | User-category-months with `Net Spend > Budget Limit` | Active user-category-month budget rows (> 0) | Monthly / Overall |
| 8 | **Discretionary Spend Share (%)** | `(Discretionary Net Spend / Total Net Spend) * 100` | Net spend where `expense_type='Discretionary'` | Total net spend (> 0) | Monthly / Overall |
| 9 | **Top Category Share (%)** | `(Max Category Net Spend / Total Net Spend) * 100` | Net spend of #1 category | Total net spend (> 0) | Monthly / Overall |
| 10 | **MoM Spend Growth (%)** | `((Net Spend_t - Net Spend_{t-1}) / Net Spend_{t-1}) * 100` | Current month minus prior month net spend | Prior month net spend (> 0) | Month-over-Month |
| 11 | **Refund Rate (%)** | `(Refunded Txn Count / Settled Txn Count) * 100` | Count of `Refunded` transactions | Total settled transactions (> 0) | Selected period |

---

## 8. Topic-Specific Techniques (Banking & Finance / Project #9)
1. **Python Expense Categorisation:** Rule-based keyword & merchant-lookup categorisation for `Uncategorised` transactions (`notes` + `merchant_id`), tracking original vs. inferred categories while preserving raw auditability.
2. **Refund Reconciliation:** Netting `Refund` entries (`signed_amount_inr < 0`) against category and monthly totals so refunds do not appear as negative-amount data errors.
3. **Month-End Boundary Handling:** Explicit testing and reporting of transactions occurring on month-end dates (`28/29/30/31`) and cases where `posted_date` falls in the following month.
4. **Oracle PL/SQL Budget Check:** Stored procedure/function (`SP_CHECK_MONTHLY_BUDGET`, `FN_BUDGET_STATUS`) and views that evaluate monthly category spend against `FACT_MONTHLY_BUDGETS` and flag `BREACH` / `WARNING` / `WITHIN_BUDGET`.
5. **Optional Stretch (Classification):** A clearly labeled `scikit-learn` baseline classifier predicting `is_budget_breach` at the user-category-month grain with `class_weight='balanced'`, reporting precision, recall, F1, and feature importances.

---

## 9. Data-Source Decision (Section 3 Summary)
Three public personal-finance datasets were evaluated (documented in `docs/SRS.md` and `README.md`):
1. *Indian Personal Finance and Spending Habits* (`Arif-miad` on GitHub / Kaggle, MIT / CC BY-SA 4.0, 20,000 rows — aggregated monthly person-level survey without transaction dates, merchants, accounts, or refund records).
2. *Personal Finance Data* (Kaggle mock/synthetic transaction table, MIT, 4 columns — lacks user segments, accounts, merchants, and monthly budget targets).
3. *Apress Personal Finance with Python* (`purchases.csv` on GitHub — minimal 3-column sample purchase log lacking categories, budgets, and user demographics).

**Decision:** Use a **reproducible synthetic relational dataset** (`scripts/generate_data.py`, fixed seed `42`) because none of the public flat CSVs provide interconnected relational tables (`USERS`, `ACCOUNTS`, `MERCHANTS`, `CATEGORIES`, `BUDGETS`, `DATE`, `TRANSACTIONS`), month-end boundary dates, refund entries, or controlled injected data-quality defects required to validate the cleaning and reconciliation pipeline.

---

## 10. Ethics and Privacy Notes
- All user IDs, account IDs, merchants, and transaction logs are **100% synthetic**; no real banking credentials, card numbers, PAN/Aadhaar numbers, or personally identifiable information (PII) exist in this project.
- Demographic attributes (`age_group`, `user_segment`, `city_tier`) are analyzed solely in aggregate to understand budgeting patterns and must **never** be used for automated credit scoring, lending eligibility, or individual financial profiling.
- Any predictive model (stretch baseline) describes patterns embedded in synthetic data and is strictly educational.
