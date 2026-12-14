# Power BI Dashboard Build Guide & Layout Specification

> **Environment Note:** Power BI Desktop is not installed in the current automated build environment, so a `.pbix` binary file has not been generated or claimed. Instead, all Power BI-ready cleaned star-schema CSVs (`data/clean/*.csv`), verified DAX measures (`docs/powerbi_measures.dax`), data model relationships, and exact 3-page layout instructions are provided below so you can assemble and save `Personal_Expense_Tracker_Dashboard.pbix` in ~15 minutes.

---

## 1. Data Loading & Star Schema Model Setup
1. Open **Power BI Desktop** -> **Get Data** -> **Text/CSV** and import all 7 tables from `data/clean/`:
   - `dim_date.csv`
   - `dim_users.csv`
   - `dim_categories.csv`
   - `dim_accounts.csv`
   - `dim_merchants.csv`
   - `fact_budgets.csv`
   - `fact_transactions.csv`
2. In **Transform Data (Power Query)**:
   - Confirm headers are promoted and types are exact: `date_key` / `transaction_date_key` / `posted_date_key` / `month_start_date_key` as **Whole Number**, `transaction_date` / `posted_date` / `full_date` / `onboarding_date` as **Date**, `amount_inr` / `signed_amount_inr` / `budget_limit_inr` / `monthly_income_inr` as **Decimal Number**.
   - **Mark `dim_date` as Date Table:** Table Tools -> Mark as Date Table -> select `full_date`.
3. In **Model View**, verify these **1-to-Many (`1:*`)** single-direction relationships:
   - `dim_date[date_key]` -> `fact_transactions[transaction_date_key]` (**Active**)
   - `dim_date[date_key]` -> `fact_transactions[posted_date_key]` (**Inactive**, role-playing)
   - `dim_date[date_key]` -> `fact_budgets[month_start_date_key]` (**Active**)
   - `dim_users[user_id]` -> `fact_transactions[user_id]`
   - `dim_users[user_id]` -> `fact_budgets[user_id]`
   - `dim_categories[category_id]` -> `fact_transactions[category_id]`
   - `dim_categories[category_id]` -> `fact_budgets[category_id]`
   - `dim_accounts[account_id]` -> `fact_transactions[account_id]`
   - `dim_merchants[merchant_id]` -> `fact_transactions[merchant_id]`
4. **Create Drill-Down Hierarchies:**
   - On `dim_date`: `Calendar Hierarchy` (`year` -> `quarter_label` -> `year_month` -> `full_date`).
   - On `dim_categories`: `Category Hierarchy` (`expense_type` -> `category_name` -> `sub_category`).
5. Create a dedicated `_Measures` table (Enter Data -> blank table) and paste every DAX measure from [powerbi_measures.dax](powerbi_measures.dax). Format currency measures as `₹#,##0` and percentage measures as `0.0%`.

---

## 2. Visual Theme & Shared Slicers
- **Color Palette:** Primary Blue `#1F6FEB`, Accent Coral (Breach/Discretionary) `#E07A5F`, Positive/Budget Green `#2CA02C`, Neutral Slate `#475569`, Light Canvas `#F8FAFC`, Card Background `#FFFFFF` with subtle border `#E2E8F0`.
- **Shared Slicer Pane (Top or Left Panel, synced across Pages 1–3):**
  1. `dim_date[year_month]` (Dropdown / Between date slider on `full_date`)
  2. `dim_categories[category_name]` (Multi-select dropdown)
  3. `dim_users[user_segment]` (Tile/Dropdown)
  4. `dim_users[city_tier]` (Horizontal tile)
  5. `dim_accounts[payment_channel]` (Dropdown)
  6. `fact_transactions[transaction_status]` (Dropdown)

---

## 3. Three-Page Dashboard Layout

### Page 1: Executive Overview
- **Top Row — 4 KPI Cards:**
  1. `Net Spend (INR)` (with callout vs `Total Gross Expense (INR)`)
  2. `Budget Breach Rate %` (with `Budget Breach Count` detail label)
  3. `Budget Utilization %` (against `Total Budget Limit (INR)`)
  4. `MoM Spend Growth %` (with `Total Refunds (INR)` secondary card or subtitle)
- **Middle Main Visual — Trend Chart (Line + Clustered Column or Multi-Line):**
  - X-Axis: `Calendar Hierarchy` (`year` -> `quarter_label` -> `year_month`, drill-down enabled!)
  - Values: `Net Spend (INR)`, `Total Gross Expense (INR)`, `Total Budget Limit (INR)`
- **Bottom Row — 3 Breakdown Charts:**
  1. **Category Pie / Donut Chart** *(Acceptance Criteria from Project Spec)*: Legend = `dim_categories[category_name]`, Values = `Net Spend (INR)`
  2. **Essential vs. Discretionary Clustered Bar:** Axis = `dim_categories[category_name]`, Legend = `dim_categories[expense_type]`, Values = `Net Spend (INR)`
  3. **Monthly Refund & Unsettled Volume Column Chart:** Axis = `dim_date[year_month]`, Values = `Total Refunds (INR)` and `Refund Rate %`

### Page 2: Performance and Drivers
- **Top Left — Breach Rate by Category (Horizontal Bar):** Axis = `Category Hierarchy` (`category_name` > `sub_category`, drill-down enabled), Value = `Budget Breach Rate %` + conditional formatting (>30% coral).
- **Top Right — Segment Comparison (Clustered Column + Line):** X-Axis = `dim_users[user_segment]`, Column = `Net Spend (INR)`, Line = `Budget Breach Rate %`.
- **Bottom Left — Top 10 & Bottom 10 Merchants (Table / Bar with TopN Filter):** `dim_merchants[merchant_name]` ranked by `Net Spend (INR)`.
- **Bottom Right — Channel Friction Analysis (Clustered Bar):** Axis = `dim_accounts[payment_channel]`, Values = `Average Expense (INR)` and `Median Expense (INR)`.

### Page 3: Segments, Geography & Transaction Details
- **Top Left — City Tier Spend & Ticket Distribution (Clustered Bar):** Axis = `dim_users[city_tier]`, Values = `Net Spend (INR)` and `Average Expense (INR)`.
- **Top Right — Weekend vs. Weekday & Seasonality Matrix:** Rows = `dim_date[season]`, Columns = `dim_date[is_weekend]`, Values = `Net Spend (INR)` & `Total Settled Transactions`.
- **Bottom Full-Width — Reconciled Audit & Transaction Detail Table:**
  - Columns: `transaction_id`, `transaction_date`, `posted_date`, `user_id`, `user_segment`, `category_name`, `merchant_name`, `payment_channel`, `transaction_type`, `transaction_status`, `amount_inr`, `signed_amount_inr`, `categorisation_source`.
  - Add conditional formatting highlighting `Refunded` rows in soft green and `was_uncategorised = Y` rows for quick auditability.

---

## 4. Save & Validate `.pbix`
1. Click **File -> Save As** -> `Personal_Expense_Tracker_Dashboard.pbix`.
2. Verify Page 1 KPI `Net Spend (INR)` and monthly totals match `reports/monthly_reconciliation.csv` and `reports/kpis.json` with zero discrepancy.
3. Test all 5+ slicers and both drill-down hierarchies (`Calendar Hierarchy` and `Category Hierarchy`).
