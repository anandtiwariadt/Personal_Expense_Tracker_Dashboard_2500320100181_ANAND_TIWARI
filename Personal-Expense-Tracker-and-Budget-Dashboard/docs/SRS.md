# Software Requirements Specification (SRS)
## Personal Expense Tracker and Budget Dashboard

---

## 1. Introduction
### 1.1 Purpose
This Software Requirements Specification (SRS) defines the functional, non-functional, data, and acceptance requirements for the **Personal Expense Tracker and Budget Dashboard** (`Personal-Expense-Tracker-and-Budget-Dashboard`). It governs the end-to-end analytics workflow from synthetic data generation and data-quality remediation through Oracle SQL warehousing, Python analytics, Power BI modeling, and Streamlit interactive visualization.

### 1.2 Scope
The system ingests raw multi-table personal finance CSVs (`2024-01-01` to `2025-12-31`), resolves intentional and realistic data-quality defects, performs rule-based categorisation for uncategorised expenses, reconciles monthly spending totals against category budget caps, and exposes interactive analytical views.

### 1.3 Objectives
- Guarantee 100% numeric reconciliation between cleaned CSVs, Python KPI outputs, and SQL/DAX formulas.
- Demonstrate industry-standard banking/finance analytics practices: star-schema design, PL/SQL budget breach detection, refund netting, and month-end boundary handling.
- Provide reproducible, modular Python scripts, notebooks, and a live Streamlit web application.

### 1.4 Intended Audience
- B.Tech Data Analytics academic evaluators and faculty reviewers.
- Aspiring data analysts and BI engineers reviewing portfolio architecture.
- Personal finance decision-makers (simulated end users reviewing monthly budgets).

---

## 2. Overall Description
### 2.1 User Roles
| Role | Responsibilities & Needs |
|---|---|
| **Data Analyst** | Runs generation, cleaning, categorisation, and EDA scripts; audits `data_quality_log.csv`; validates KPI definitions and reconciliation checks. |
| **Personal Finance Decision-Maker** | Uses the Power BI / Streamlit dashboards to filter by date, category, payment channel, and user segment; inspects budget breaches and refund trends. |
| **Academic / Technical Evaluator** | Verifies SRS compliance, Oracle SQL/PLSQL syntax and query depth, reproducibility, documentation completeness, and test-case coverage (`Uncategorised`, `Refund`, month-end dates). |

### 2.2 System Environment
- **Operating System:** Windows (compatible with Linux/macOS via relative paths).
- **Languages & Libraries:** Python 3.10+, Pandas, NumPy, Matplotlib, Seaborn, Plotly, Scikit-learn, Jupyter (`nbformat`), Streamlit.
- **Database Target:** Oracle Database 19c/21c compatible SQL & PL/SQL.
- **BI Target:** Microsoft Power BI Desktop (DAX measures, 3-page layout, star-schema model).

### 2.3 Assumptions, Dependencies & Constraints
- **Assumptions:** Currency is standardized to INR (`₹`); all user identities are synthetic (`USR001`–`USR120`).
- **Dependencies:** Python packages listed in `requirements.txt`; local CSV storage in `data/raw/` and `data/clean/`.
- **Constraints:** No live Oracle DB instance or Power BI Desktop installation is required to run the Python/Streamlit pipeline; Oracle scripts must strictly follow Oracle SQL/PLSQL syntax (no SQLite dialects in primary scripts).

---

## 3. Functional Requirements
| ID | Requirement Description | Priority |
|---|---|---|
| **FR1** | **Synthetic Data Generation:** Generate 7 interconnected CSVs in `data/raw/` spanning >= 24 months with a fixed random seed, realistic spending drivers, seasonality, and >= 8 controlled data-quality defect types logged to `reports/injected_issues_manifest.csv`. | High |
| **FR2** | **Automated Data Cleaning:** `scripts/clean_data.py` shall ingest all raw CSVs, detect and deduplicate duplicate transaction IDs, standardize text/category labels and boolean flags, parse mixed date formats, validate numeric ranges and foreign keys, and output cleaned CSVs to `data/clean/`. | High |
| **FR3** | **Expense Categorisation & Exception Preservation:** Flag and auto-categorise `Uncategorised` expenses using merchant defaults and keyword rules while preserving an audit column (`raw_category_id` / `categorisation_source`), retaining `Refund` entries as negative `signed_amount_inr`, and preserving `Pending`/`Cancelled` rows with `NULL` net spend. | High |
| **FR4** | **Data-Quality Auditing:** Generate `reports/data_quality_log.csv` detailing every defect detected, rule applied, row counts affected, and reconciliation summary. | High |
| **FR5** | **Oracle Star Schema & PL/SQL Budget Check:** Define `DIM_USERS`, `DIM_CATEGORIES`, `DIM_ACCOUNTS`, `DIM_MERCHANTS`, `DIM_DATE`, `FACT_MONTHLY_BUDGETS`, and `FACT_TRANSACTIONS` in `sql/oracle_schema.sql`, plus a PL/SQL procedure/function to flag monthly budget breaches. | High |
| **FR6** | **SQL Analytical Queries & Views:** Provide >= 10 Oracle SQL queries (`sql/oracle_queries.sql`) and reusable views (`sql/oracle_views.sql`) covering aggregations, `CASE WHEN`, `JOIN`/`LEFT JOIN`, subqueries, CTEs, `RANK()`, `ROW_NUMBER()`, and `LAG()`. | High |
| **FR7** | **KPI Calculation & Visualization:** `scripts/analyze_data.py` shall compute >= 10 KPIs with zero-division guards into `reports/kpis.json` and save >= 6 publication-quality PNG charts in `reports/charts/`. | High |
| **FR8** | **Interactive Streamlit Dashboard:** `app/streamlit_app.py` shall load `data/clean/` via relative paths, offer multi-page navigation, 4+ KPI cards, 4+ Plotly charts, sidebar filters, dynamic insight text, empty-filter handling, and CSV download. | High |
| **FR9** | **Power BI Blueprint & DAX:** Provide DAX measures (`.dax`), Power BI data-model relationships, and 3-page dashboard build instructions. | Medium |
| **FR10** | **Predictive Stretch Baseline:** Provide an optional, clearly labeled `scikit-learn` budget-breach baseline classifier with class-imbalance handling and precision/recall reporting. | Low |

---

## 4. Non-Functional Requirements
| ID | Category | Requirement | Measurement Method | Expected Standard |
|---|---|---|---|---|
| **NFR1** | **Performance** | Data generation, cleaning, and KPI analysis scripts execute quickly on standard student hardware. | Wall-clock timing during execution | Each script finishes in < 30 seconds |
| **NFR2** | **Reproducibility** | Identical inputs and outputs on repeated runs. | Fixed seed (`42`) & relative paths | 100% deterministic row counts and KPIs |
| **NFR3** | **Data Accuracy** | Monthly net spend totals reconcile across clean CSVs, Python KPIs, and SQL logic. | Automated reconciliation assertion | `0.00` INR discrepancy |
| **NFR4** | **Reliability** | Dashboards and KPIs handle empty filters and zero denominators gracefully. | Empty-filter & zero-budget test cases | Zero unhandled exceptions or `ZeroDivisionError` |
| **NFR5** | **Maintainability** | Modular scripts with clear comments, docstrings, and consistent column naming. | Code review & schema consistency check | Identical column names across CSV, SQL, Python, DAX |
| **NFR6** | **Usability** | Consistent color theme, readable currency formatting, clear labels, and intuitive filters. | Visual inspection of charts & Streamlit UI | Zero overlapping labels or unformatted axes |
| **NFR7** | **Privacy & Ethics** | Zero real personal/card data; demographic fields never used for individual scoring. | Schema & content audit | 100% synthetic identifiers; ethics notice included |

---

## 5. Data Requirements
Seven relational CSV tables (`data/raw/` and `data/clean/`):
1. `dim_users.csv`: `user_id`, `user_segment`, `age_group`, `city`, `city_tier`, `monthly_income_inr`, `income_bracket`, `savings_goal_pct`, `onboarding_date`.
2. `dim_categories.csv`: `category_id`, `category_name`, `sub_category`, `expense_type`, `is_fixed_cost`.
3. `dim_accounts.csv`: `account_id`, `user_id`, `account_type`, `bank_or_provider`, `payment_channel`, `is_active`.
4. `dim_merchants.csv`: `merchant_id`, `merchant_name`, `default_category_id`, `merchant_type`, `city_tier_availability`.
5. `dim_date.csv`: `date_key`, `full_date`, `year`, `quarter`, `quarter_label`, `month_num`, `month_name`, `year_month`, `day_of_month`, `day_of_week`, `day_name`, `is_weekend`, `is_month_end`, `season`.
6. `fact_budgets.csv`: `budget_id`, `user_id`, `category_id`, `budget_month`, `month_start_date_key`, `budget_limit_inr`, `alert_threshold_pct`.
7. `fact_transactions.csv`: `transaction_id`, `user_id`, `account_id`, `category_id`, `merchant_id`, `transaction_date_key`, `posted_date_key`, `transaction_date`, `posted_date`, `transaction_type`, `amount_inr`, `signed_amount_inr`, `payment_mode`, `transaction_status`, `is_recurring`, `is_weekend_txn`, `notes`.

---

## 6. Public Dataset Evaluation (Section 3a Summary)
| Dataset Name | Source | Direct Link | License | Record Count | Available Columns | Suitability |
|---|---|---|---|---|---|---|
| **Indian Personal Finance and Spending Habits** | GitHub (`Arif-miad`) / Kaggle | https://github.com/Arif-miad/Indian-Personal-Finance-and-Spending-Habits (direct CSV path on repo: not verified without clone) | MIT (GitHub) / CC BY-SA 4.0 (Kaggle) | 20,000 rows (reported on repo/Kaggle; not locally downloaded) | `Income`, `Age`, `Dependents`, `Occupation`, `City_Tier`, `Rent`, `Loan_Repayment`, `Insurance`, `Groceries`, `Transport`, `Eating_Out`, `Entertainment`, `Utilities`, `Healthcare`, `Education`, `Miscellaneous`, `Desired_Savings` | Low for transaction-level star schema: lacks transaction dates, merchants, payment channels, refunds, and month-end boundary dates. |
| **Personal Finance Data (Mock)** | Kaggle | Search title "Personal Finance Data" on kaggle.com/datasets (direct download link requires Kaggle login; not verified) | MIT (reported on Kaggle listing) | Not verified | `Date`, `Transaction Description`, `Category`, `Amount`, `Type` | Low: single flat table with no users, accounts, merchants, budgets, or relational keys. |
| **Personal Finance with Python (`purchases.csv`)** | GitHub (`Apress/personal-finance-with-python`) | https://github.com/Apress/personal-finance-with-python/blob/master/data/purchases.csv | Apress book companion license (`LICENSE.txt`; terms not verified locally) | Not verified | `date`, `orderId`, `amount` (reported; exact full header not locally downloaded) | Low: minimal 3-column purchase log without categories, budgets, or payment channels. |

**Final Data Decision:** Synthetic relational dataset generated via `scripts/generate_data.py` with fixed seed `42`.

---

## 7. Acceptance Criteria
1. All raw CSVs exist in `data/raw/` and `reports/injected_issues_manifest.csv` records every injected defect.
2. `scripts/clean_data.py` executes cleanly, outputs cleaned CSVs to `data/clean/`, and `reports/data_quality_log.csv` reconciles all injected issues.
3. Monthly spend totals in `data/clean/fact_transactions.csv` match `reports/kpis.json` with zero discrepancy (`0.00` INR).
4. Key test cases pass: `Uncategorised` expenses are tracked & resolved, `Refund` entries offset category totals accurately, and month-end boundary dates (`2024-02-29`, `30`, `31`) are preserved and reconciled.
5. Oracle SQL scripts (`oracle_schema.sql`, `oracle_load.sql`, `oracle_queries.sql`, `oracle_views.sql`) contain valid Oracle DDL, PL/SQL budget-breach logic, and >= 10 analytical queries.
6. `notebooks/Personal_Expense_Tracker_and_Budget_Dashboard_Analysis.ipynb` executes cleanly from top to bottom.
7. `app/streamlit_app.py` runs without errors and dynamically updates all KPIs, charts, insights, and CSV exports on filter changes (including empty selections).
