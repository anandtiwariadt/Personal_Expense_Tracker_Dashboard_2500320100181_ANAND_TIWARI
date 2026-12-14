# Problem Statement & KPI Framework

## 1. Problem Statement
Individuals using multiple digital payment methods frequently lack unified visibility into their spending across categories, leading to unmonitored discretionary outflows, misclassified or uncategorised expenses, and unexpected monthly budget overruns. Without reconciled transaction-level data that properly accounts for merchant refunds, month-end posting delays, and raw data-quality errors, personal finance summaries routinely misstate true monthly spend. This project builds an end-to-end, reproducible analytics pipeline—spanning Python data cleaning and categorisation, an Oracle SQL star schema with PL/SQL budget-breach checks, and interactive Power BI and Streamlit dashboards—to reconcile monthly personal expenses against budgets and surface actionable cost-saving drivers.

---

## 2. Measurable Project Objectives
1. **Data Quality & Categorisation Integrity:** Build an automated Python cleaning pipeline (`scripts/clean_data.py`) that detects, logs, and resolves at least 8 injected defect types (duplicates, invalid dates, orphan keys, inconsistent flags/labels, impossible numbers, and uncategorised transactions) while preserving 100% of legitimate `Pending`/`Cancelled` and `Refund` records.
2. **Monthly Total Reconciliation & PL/SQL Budget Checks:** Design a 7-table Oracle star schema (`FACT_TRANSACTIONS`, `FACT_MONTHLY_BUDGETS`, and 5 dimension tables) where monthly net spend totals match cleaned CSV source totals to `0.00` variance, and implement an Oracle PL/SQL budget-check routine that flags `BREACH`, `WARNING`, and `WITHIN_BUDGET` statuses.
3. **KPI & Driver Analytics:** Compute 11 clearly defined financial KPIs (including budget breach rate, budget utilization, discretionary share, refund rate, and MoM growth) across 24 months (`2024-01` to `2025-12`) and identify top overspending drivers by segment, payment channel, and seasonality.
4. **Interactive Decision Dashboards:** Deliver a 3-page Power BI design (with DAX measures, slicers, and drill-down) and a live multi-page Streamlit web application (`app/streamlit_app.py`) where every filter dynamically updates all KPIs, charts, insights, and downloadable data tables.

---

## 3. Five Key Business Questions
1. **Volume & Trend over Time:** How do total gross expenses, refunds, net monthly spend, and transaction volume evolve across the 24 months from January 2024 to December 2025, including festive-season peaks and month-end boundary clustering?
2. **Rate & Budget Compliance:** What percentage of monthly category budgets are breached overall (`Budget Breach Rate %`), and how does budget utilization vary across `Essential` vs. `Discretionary` categories?
3. **Segment Comparison:** How do spending levels, discretionary shares, and budget breach rates differ across user segments (`Student`, `Early Career`, `Mid-Career Professional`, `Freelancer`) and city tiers (`Tier 1`, `Tier 2`, `Tier 3`)?
4. **Driver / Channel Relationship:** Do frictionless digital channels (`Credit Card`, `Digital UPI`) correlate with higher average transaction values and higher category budget breach rates than `Debit Card`, `NetBanking`, or `Cash`?
5. **Top & Bottom Performers:** Which spending categories, merchants, and user-month cohorts represent the top 5 drivers of budget overruns versus the bottom 5 lowest-variance categories?

---

## 4. Project Scope and Limitations
### Scope
- 24 months of synthetic personal expense, refund, and monthly budget data (`2024-01-01` to `2025-12-31`) across 120 synthetic users in Indian cities.
- End-to-end pipeline: synthetic generation with controlled defects -> Python cleaning & categorisation -> Oracle SQL star schema & PL/SQL budget verification -> Python KPI/chart generation -> Jupyter Notebook -> Power BI DAX & layout blueprint -> Streamlit dashboard -> business insights.
- Explicit validation of key test cases: `Uncategorised` expense resolution, `Refund` netting, and month-end boundary dates (`28/29/30/31` and cross-month `posted_date`).

### Limitations
- Data is **synthetic**; observed patterns reflect realistic domain rules embedded in the generator rather than real consumer banking records.
- Oracle SQL and Power BI Desktop are not installed in the local execution environment; therefore, Oracle DDL/PL/SQL/queries and Power BI `.dax` / build blueprints are thoroughly authored and cross-checked against Python aggregations, while live execution is demonstrated in Python, Jupyter, and Streamlit.
- Multi-currency exchange rates, tax deductions, investment portfolio returns, and real-time bank API sync are outside the scope of this project.

---

## 5. Measurable KPIs (Definitions, Formulas & Edge-Case Guards)

> **Zero-Division & Null Policy:** Every rate checks `denominator > 0` (returning `NULL` in SQL / `None` or `0.0` with a guard in Python and `DIVIDE(num, den, BLANK())` in DAX). `Pending` and `Cancelled` rows have `signed_amount_inr = NULL` and are excluded from settled spend numerators and denominators, never coerced to zero.

| KPI | Formula | Numerator | Denominator | Period |
|---|---|---|---|---|
| **Total Settled Transactions** | `COUNT(settled txns)` | Transactions with status `Completed` or `Refunded` | N/A (count) | Period / Month |
| **Total Gross Expense (INR)** | `SUM(amount_inr)` | Completed `Expense` rows | N/A (sum) | Period / Month |
| **Total Refund Amount (INR)** | `SUM(amount_inr)` | `Refunded` `Refund` rows | N/A (sum) | Period / Month |
| **Net Spend (INR)** | `SUM(signed_amount_inr)` | Settled `Expense` minus settled `Refund` | N/A (net sum) | Period / Month |
| **Average Expense (INR)** | `SUM(expense) / COUNT(expense)` | Completed `Expense` amount | Completed `Expense` count (> 0) | Period / Month |
| **Median Expense (INR)** | `PERCENTILE_CONT(0.5)` | 50th percentile of completed `Expense` amount | N/A (quantile) | Period / Month |
| **Budget Utilization Rate (%)** | `(Net Spend / Total Budget) * 100` | Net monthly category spend | Sum of `budget_limit_inr` (> 0) | Monthly |
| **Budget Breach Rate (%)** | `(Breached Rows / Active Budget Rows) * 100` | `(user, category, month)` pairs where `Net Spend > Budget Limit` | Total `(user, category, month)` budget pairs (> 0) | Monthly / Overall |
| **Discretionary Spend Share (%)** | `(Discretionary Net Spend / Total Net Spend) * 100` | Net spend in `Discretionary` categories | Total net spend (> 0) | Period / Month |
| **Top Category Share (%)** | `(Top Category Net Spend / Total Net Spend) * 100` | Net spend of highest-spend category | Total net spend (> 0) | Period / Month |
| **MoM Spend Growth (%)** | `((Spend_t - Spend_{t-1}) / Spend_{t-1}) * 100` | `Net Spend_t - Net Spend_{t-1}` | `Net Spend_{t-1}` (> 0) | Monthly |
| **Refund Rate (%)** | `(Refund Txns / Settled Txns) * 100` | Count of `Refunded` transactions | Settled transaction count (> 0) | Period / Month |
| **Uncategorised Expense Rate (%)** | `(Uncategorised Expenses / Completed Expenses) * 100` | Completed `Expense` rows initially/finally marked `Uncategorised` | Completed `Expense` count (> 0) | Period / Month |
