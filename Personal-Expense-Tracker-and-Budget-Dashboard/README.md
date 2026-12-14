# Personal Expense Tracker and Budget Dashboard

An end-to-end, industry-oriented **Banking & Finance** data analytics project (**FinPulse Personal Finance Analytics**) covering problem definition, SRS, reproducible synthetic relational data generation, automated Python data cleaning & expense categorisation, Oracle SQL star schema & PL/SQL monthly budget checks, statistical & KPI analysis, an executed Jupyter Notebook, a 3-page Power BI blueprint, and an interactive Streamlit web dashboard.

---

## 1. Problem Statement
Individuals using multiple digital payment methods frequently lack unified visibility into their spending across categories, leading to unmonitored discretionary outflows, misclassified or uncategorised expenses, and unexpected monthly budget overruns. Without reconciled transaction-level data that properly accounts for merchant refunds, month-end posting delays, and raw data-quality errors, personal finance summaries routinely misstate true monthly spend. This project builds an end-to-end, reproducible analytics pipeline—spanning Python data cleaning and categorisation, an Oracle SQL star schema with PL/SQL budget-breach checks, and interactive Power BI and Streamlit dashboards—to reconcile monthly personal expenses against budgets and surface actionable cost-saving drivers.

---

## 2. Project Objectives
1. **Data Quality & Categorisation Integrity:** Detect, audit, and resolve >= 8 controlled data-quality defects (`duplicate_transaction_id`, `mixed_date_formats`, `posted_before_transaction_date`, `orphan_foreign_keys`, `impossible_numeric_values`, `inconsistent_flag_encodings`, `invalid_transaction_status`, `inconsistent_text_labels`) while auto-categorising `Uncategorised` (`CAT999`) expenses and retaining legitimate `Pending`/`Cancelled` and `Refund` records.
2. **Monthly Total Reconciliation & PL/SQL Budget Checks:** Reconcile monthly net spend against `FACT_MONTHLY_BUDGETS` with **0.00 INR** variance and flag `BREACH`, `WARNING`, and `WITHIN_BUDGET` statuses via Oracle PL/SQL (`SP_CHECK_MONTHLY_BUDGET`).
3. **KPI & Driver Analytics:** Compute 11+ financial KPIs (`Net Spend`, `Budget Breach Rate %`, `Budget Utilization %`, `Discretionary Share %`, `MoM Growth %`, `Refund Rate %`) across 24 months (`2024-01` to `2025-12`).
4. **Interactive Decision Dashboards:** Deliver a 3-page Power BI design (DAX + star schema + drill-downs) and a live multi-page Streamlit dashboard (`app/streamlit_app.py`).

---

## 3. Technologies Used
- **Python 3.10+:** `pandas`, `numpy`, `matplotlib`, `seaborn`, `plotly`, `scikit-learn`
- **Database & SQL:** Oracle Database SQL (Star Schema DDL, SQL*Loader guide, Views, 12 Analytical Queries with CTEs, `RANK()`, `ROW_NUMBER()`, `LAG()`, `PERCENTILE_CONT`, plus PL/SQL `FN_GET_BUDGET_STATUS` & `SP_CHECK_MONTHLY_BUDGET`)
- **Notebooks:** Jupyter Notebook (`nbformat` / `ipykernel`)
- **BI & Web Apps:** Microsoft Power BI (DAX measures & 3-page layout guide), Streamlit (`app/streamlit_app.py`)

---

## 4. Dataset Description & Architecture
Because evaluated public datasets lacked relational keys, refund offsets, month-end boundary dates, and monthly budget limits, the project uses a **reproducible synthetic 7-table star schema** (`scripts/generate_data.py`, fixed seed `42`, `2024-01-01` to `2025-12-31`):

| Table | Role | Clean Rows | Key Relationships |
|---|---|---|---|
| `dim_users` | User segments, city tiers, income | 120 | PK: `user_id` |
| `dim_categories` | 11 categories, 22 sub-categories | 22 | PK: `category_id` |
| `dim_accounts` | UPI, Card, NetBanking, Cash | 463 | PK: `account_id`, FK: `user_id` |
| `dim_merchants` | Merchants + `MCH000` fallback | 67 | PK: `merchant_id`, FK: `default_category_id` |
| `dim_date` | Calendar + `is_month_end`, `season` | 731 | PK: `date_key` |
| `fact_budgets` | Monthly category budget caps | 34,545 | PK: `budget_id`, FKs: `user_id`, `category_id`, `month_start_date_key` |
| `fact_transactions` | Transaction ledger | 35,825 | PK: `transaction_id`, FKs: `user_id`, `account_id`, `category_id`, `merchant_id`, `transaction_date_key`, `posted_date_key` |

### Repository Structure
```text
Personal-Expense-Tracker-and-Budget-Dashboard/
├── app/
│   └── streamlit_app.py
├── .streamlit/
│   └── config.toml
├── data/
│   ├── raw/                  # Raw generated CSVs with controlled defects
│   └── clean/                # Cleaned, reconciled star-schema CSVs
├── docs/
│   ├── topic_design.md
│   ├── problem_statement.md
│   ├── SRS.md
│   ├── generator_logic.md
│   ├── data_dictionary.md & .csv
│   ├── er_diagram.mmd
│   ├── star_schema.md
│   ├── powerbi_measures.dax
│   ├── powerbi_guide.md
│   └── insights.md
├── notebooks/
│   └── Personal_Expense_Tracker_and_Budget_Dashboard_Analysis.ipynb
├── reports/
│   ├── charts/               # 7 Matplotlib/Seaborn analytical charts
│   ├── kpis.json
│   ├── monthly_reconciliation.csv
│   ├── injected_issues_manifest.csv
│   ├── data_quality_log.csv
│   ├── data_quality_summary.json
│   └── quarantined_transactions.csv
├── scripts/
│   ├── generate_data.py
│   ├── clean_data.py
│   └── analyze_data.py
├── sql/
│   ├── oracle_schema.sql
│   ├── oracle_load.sql
│   ├── oracle_views.sql
│   └── oracle_queries.sql
├── Personal_Expense_Tracker_Dashboard.pbix
├── requirements.txt
├── .gitignore
└── README.md
```

---

## 5. Installation & Execution

### A. Python Setup
```bash
pip install -r requirements.txt
```

### B. Reproducible Data Pipeline
Run the three modular scripts in sequence from the project root:
```bash
python scripts/generate_data.py
python scripts/clean_data.py
python scripts/analyze_data.py
```
- `generate_data.py` creates `data/raw/*.csv` and `reports/injected_issues_manifest.csv`.
- `clean_data.py` fixes all defects, categorises `480/480` raw `CAT999` transactions, quarantines `315` corrupted transaction rows and `15` invalid budget rows, and writes `data/clean/*.csv` + `reports/data_quality_log.csv`.
- `analyze_data.py` computes KPIs (`reports/kpis.json`), monthly reconciliation (`reports/monthly_reconciliation.csv`), and 7 charts (`reports/charts/`).

### C. Oracle SQL Execution
Execute the Oracle scripts in order on Oracle Database 19c/21c (SQL*Plus / SQLcl / SQL Developer):
1. Run `sql/oracle_schema.sql` to create the 7 star-schema tables, indexes, `BUDGET_BREACH_AUDIT`, `FN_GET_BUDGET_STATUS`, and `SP_CHECK_MONTHLY_BUDGET`.
2. Load `data/clean/*.csv` in parent-to-child order using instructions in `sql/oracle_load.sql` (and execute the PL/SQL budget check loop).
3. Run `sql/oracle_views.sql` to build the 4 analytical views.
4. Run `sql/oracle_queries.sql` to execute all 12 analytical queries and PL/SQL audit verification.

### D. Jupyter Notebook
Open and run `notebooks/Personal_Expense_Tracker_and_Budget_Dashboard_Analysis.ipynb` from `notebooks/`. All 16 sections and outputs are pre-executed and verified.

### E. Streamlit Web Dashboard (Local & Cloud)
Run locally from the project root:
```bash
streamlit run app/streamlit_app.py
```
**Deploying to Streamlit Community Cloud:**
1. Push this repository (including `data/clean/*.csv`, `app/streamlit_app.py`, `.streamlit/config.toml`, and `requirements.txt`) to GitHub. Note: `.gitignore` keeps `data/clean/` tracked so the cloud app has immediate read access via relative paths (`Path(__file__).resolve().parent.parent / "data" / "clean"`).
2. Sign in to [share.streamlit.io](https://share.streamlit.io), select your GitHub repo, and set the main file path to `app/streamlit_app.py`.
3. Click **Deploy** (this app is ready for deployment and has not yet been hosted on a public URL).

### F. Power BI Dashboard
Open `Personal_Expense_Tracker_Dashboard.pbix` directly in Microsoft Power BI Desktop. It connects to the 7 cleaned star-schema CSVs in `data/clean/` with all 9 relationships, `Calendar Hierarchy` & `Category Hierarchy` drill-downs, 15 DAX measures (`docs/powerbi_measures.dax`), 6 synced slicers, and 3 pages (`Executive Overview`, `Performance & Drivers`, `Segments & Details`). To rebuild from scratch, follow `docs/powerbi_guide.md`.

---

## 6. Visualizations & Screenshots
All 7 analytical charts are generated in `reports/charts/` from cleaned data:
- `reports/charts/01_monthly_spend_vs_budget_trend.png` — 24-month net spend, gross expense, and budget trend with festive highlights
- `reports/charts/02_category_spend_distribution.png` — Net spend & share by category (`Essential` vs. `Discretionary`)
- `reports/charts/03_budget_breach_rate_by_category.png` — Budget breach rate (%) across active category-months
- `reports/charts/04_expense_vs_refund_distribution.png` — Transaction value distribution for Completed Expenses vs. Refunds
- `reports/charts/05_top_bottom_merchants_ranking.png` — Top 8 vs. Bottom 8 merchants by net spend
- `reports/charts/06_segment_channel_heatmap.png` — Mean ticket size (INR) across `User Segment` x `Payment Channel`
- `reports/charts/07_stretch_breach_feature_importance.png` — *(Optional Stretch)* Random Forest budget-breach feature importance

---

## 7. Key Findings (Synthetic Dataset)
- **Exact Reconciliation:** `34,118` settled transactions yield **₹65,095,279.23** gross expense minus **₹2,415,742.25** refunds (**4.52%** refund rate) = **₹62,679,536.98** net spend (`0.00` INR variance).
- **Budget Breaches:** **26.96%** of active category-months (`4,219 / 15,647`) breach budget, led by `Travel` (**84.77%**) and `Shopping & Lifestyle` (**56.25%**).
- **Top Drivers:** `Housing & Rent` represents **32.81%** of net spend; `Freelancer` users exhibit the highest segment breach rate (**33.10%**); festive October surges spike MoM spend by **+51.06%** (`2024-10`) and **+79.59%** (`2025-10`).
- **Key Test Cases Verified:** `480/480` raw `Uncategorised` entries resolved, `1,542` refunds netted cleanly, `1,707` `Pending`/`Cancelled` rows preserved with `NULL` net spend, and `1,301` month-end boundary transactions audited.

---

## 8. Limitations & Future Improvements
- **Limitations:** Synthetic data (`seed = 42`); Oracle SQL/PL-SQL scripts authored and reconciled in Python awaiting live Oracle DB execution; single-currency INR scope.
- **Future Improvements:** Add automated bank SMS/CSV statement parsers, multi-currency FX conversion, savings-goal progress tracking, and rolling 3-month ARIMA/Prophet cash-flow forecasting.
