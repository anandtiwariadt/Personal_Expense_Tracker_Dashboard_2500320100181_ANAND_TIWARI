# Synthetic Data Generator Logic (`scripts/generate_data.py`)

## 1. Configuration & Reproducibility
- **Random Seed:** `RANDOM_SEED = 42` (`numpy.random.default_rng(42)` and Python `random.seed(42)`).
- **Date Range:** `2024-01-01` to `2025-12-31` (24 full calendar months, 731 days including leap day `2024-02-29` and all month-end boundaries).
- **Base Scale:**
  - `120` users (`DIM_USERS`)
  - `22` sub-categories across `11` categories (`DIM_CATEGORIES`, including `CAT999` = `Uncategorised`)
  - `~300` payment accounts (`DIM_ACCOUNTS`)
  - `85` merchants (`DIM_MERCHANTS`)
  - `731` calendar days (`DIM_DATE`)
  - `~13,000+` monthly user-category budget records (`FACT_MONTHLY_BUDGETS`)
  - `24,000` base financial transactions + controlled injected data-quality defects (`FACT_TRANSACTIONS`)

---

## 2. Driver & Seasonality Design
Transaction frequency, ticket amounts, payment modes, and budget breaches are driven by realistic personal finance dynamics:

1. **User Segment & Income Drivers:**
   - `Student` (monthly income INR 12k–25k): Lower total spend, higher share of `Dining & Food Delivery`, `Education & Upskilling`, and `Entertainment & Subscriptions`; high Digital UPI usage.
   - `Early Career` (INR 35k–75k): Moderate rent, strong discretionary spending on `Dining & Food Delivery` and `Shopping & Lifestyle`; elevated weekend overspending.
   - `Mid-Career Professional` (INR 85k–220k): Highest absolute spend (`Housing & Rent`, `Groceries`, `Healthcare`, `Travel`), heavy `Credit Card` usage, lower overall breach rate due to larger budgets, though high-ticket travel/shopping causes periodic spikes.
   - `Freelancer` (INR 45k–140k): Higher spending volatility (`sigma` multiplier `1.35x`) and higher budget breach probability (`+20%` discretionary variance).
2. **City Tier Multiplier:**
   - `Tier 1` (`Mumbai`, `Bengaluru`, `Delhi NCR`, `Hyderabad`): `1.30x` cost multiplier (especially housing/dining).
   - `Tier 2` (`Pune`, `Jaipur`, `Ahmedabad`, `Kochi`, `Chandigarh`): `1.00x` baseline.
   - `Tier 3` (`Indore`, `Lucknow`, `Coimbatore`, `Nagpur`): `0.80x` cost multiplier.
3. **Channel & Payment Friction:**
   - `Credit Card` and `Digital UPI` carry `1.18x` and `1.08x` higher discretionary ticket multipliers than `Cash` (`0.85x`), reflecting lower psychological spending friction.
4. **Calendar, Payday & Month-End Effects:**
   - **Weekends (Sat/Sun):** `+30%` transaction frequency for `Dining & Food Delivery`, `Shopping & Lifestyle`, and `Entertainment & Subscriptions`.
   - **Payday Window (Days 1–7):** `+25%` spending activity and fixed rent/EMI postings.
   - **Month-End Boundary Dates (Days 28–31):** Clustering of recurring utility bills, subscription renewals, and late-month discretionary catch-up, plus realistic `1–2` day settlement lags so `posted_date` crosses into the next calendar month on ~18% of month-end transactions.
5. **Annual Seasonality:**
   - **Oct–Nov (Festive / Diwali Peak):** `+42%` volume & ticket multiplier on `Shopping & Lifestyle`, `Dining & Food Delivery`, and `Travel`.
   - **Dec (Year-End Holidays):** `+28%` multiplier on `Travel` and `Entertainment & Subscriptions`.
   - **Jun–Jul (Monsoon / Academic Term):** `+22%` multiplier on `Education & Upskilling` and `Healthcare`.
6. **Random Noise:** Log-normal amount dispersion (`sigma = 0.35` to `0.55` by category) ensures natural right-skewed expense distributions.

---

## 3. Outcomes & Exception Mix
- **Transaction Types & Statuses:**
  - `Expense / Completed` (~91% of base rows)
  - `Refund / Refunded` (~4% of base rows; positive `amount_inr`, negative `signed_amount_inr`, offsets category spend)
  - `Expense / Pending` (~2.5% of base rows; `posted_date` empty, `signed_amount_inr` empty)
  - `Expense / Cancelled` (~2.5% of base rows; `posted_date` empty, `signed_amount_inr` empty)
- **Budget Calibration:** `budget_limit_inr` is set from each user's expected segment/tier/category spend multiplied by a tight discipline factor (`0.95` to `1.15` for discretionary, `1.05` to `1.20` for essential) so roughly 22%–32% of user-category-months naturally breach budget, especially during festive months or for high-discretionary segments.

---

## 4. Controlled Data-Quality Defect Injection
After generating clean baseline tables, `generate_data.py` injects 10 documented issue classes into `data/raw/` and logs exact injected row counts to `reports/injected_issues_manifest.csv`:
1. `duplicate_transaction_id` (~140 rows)
2. `missing_non_key_fields` (~320 missing `payment_mode`, ~400 missing `notes`, ~12 missing `city_tier`)
3. `inconsistent_category_and_text_labels` (~240 inconsistent `raw_category_name` / `payment_mode` / `transaction_status` casing & spacing)
4. `invalid_transaction_status` (~75 invalid status strings like `UNKNOWN_ERR`, `Voided`)
5. `mixed_date_formats` (~220 dates formatted as `DD/MM/YYYY`, `DD-Mon-YYYY`, `YYYY/MM/DD`)
6. `posted_before_transaction_date` (~65 rows with `posted_date < transaction_date`)
7. `impossible_numeric_values` (~55 negative/zero completed expenses, ~25 extreme outliers, ~15 zero/negative budget limits)
8. `orphan_foreign_keys` (~25 orphan `merchant_id`, ~20 orphan `user_id`)
9. `inconsistent_flag_encodings` (~350 mixed `1/0/True/False/yes/no/y/n` flags)
10. `uncategorised_expenses` (~480 legitimate expenses tagged `CAT999` / `Uncategorised` for Python categorisation)

Legitimate `Pending`, `Cancelled`, `Refunded`, and month-end boundary rows are also counted in the manifest as non-error control cases so the cleaning script verifies zero false removals.
