# Star Schema & Database Architecture (`star_schema.md`)

## 1. Architecture Overview
The Oracle Data Warehouse follows a **multi-fact Star Schema** anchored by a granular transaction fact table (`FACT_TRANSACTIONS`) and a monthly budget allocation fact table (`FACT_MONTHLY_BUDGETS`), surrounded by five conformed dimensions (`DIM_USERS`, `DIM_CATEGORIES`, `DIM_ACCOUNTS`, `DIM_MERCHANTS`, and `DIM_DATE`).

```mermaid
erDiagram
    DIM_USERS ||--o{ FACT_TRANSACTIONS : "user_id"
    DIM_ACCOUNTS ||--o{ FACT_TRANSACTIONS : "account_id"
    DIM_CATEGORIES ||--o{ FACT_TRANSACTIONS : "category_id"
    DIM_MERCHANTS ||--o{ FACT_TRANSACTIONS : "merchant_id"
    DIM_DATE ||--o{ FACT_TRANSACTIONS : "transaction_date_key / posted_date_key"
    DIM_USERS ||--o{ FACT_MONTHLY_BUDGETS : "user_id"
    DIM_CATEGORIES ||--o{ FACT_MONTHLY_BUDGETS : "category_id"
    DIM_DATE ||--o{ FACT_MONTHLY_BUDGETS : "month_start_date_key"
```

*(Full column-level Mermaid diagram is stored in [er_diagram.mmd](er_diagram.mmd).)*

---

## 2. Fact Table Grains
| Fact Table | Grain | Why Two Fact Tables? |
|---|---|---|
| **`FACT_TRANSACTIONS`** | **1 row per financial transaction** (`transaction_id`) | Captures every expense, refund, pending, or cancelled event with exact amounts, settlement lags, and categorisation audit columns. |
| **`FACT_MONTHLY_BUDGETS`** | **1 row per `(user_id, category_id, budget_month)`** (`budget_id`) | Stores monthly spending caps without repeating `budget_limit_inr` across individual transactions, preventing budget double-counting. |

---

## 3. Fact-to-Dimension Relationships & Role-Playing Date
- `FACT_TRANSACTIONS.user_id` -> `DIM_USERS.user_id` (Many-to-One)
- `FACT_TRANSACTIONS.account_id` -> `DIM_ACCOUNTS.account_id` (Many-to-One)
- `FACT_TRANSACTIONS.category_id` -> `DIM_CATEGORIES.category_id` (Many-to-One)
- `FACT_TRANSACTIONS.merchant_id` -> `DIM_MERCHANTS.merchant_id` (Many-to-One)
- `FACT_TRANSACTIONS.transaction_date_key` -> `DIM_DATE.date_key` (Many-to-One, **Active Relationship**)
- `FACT_TRANSACTIONS.posted_date_key` -> `DIM_DATE.date_key` (Many-to-One, **Role-Playing Relationship**, nullable for `Pending`/`Cancelled`)
- `FACT_MONTHLY_BUDGETS.user_id` -> `DIM_USERS.user_id` (Many-to-One)
- `FACT_MONTHLY_BUDGETS.category_id` -> `DIM_CATEGORIES.category_id` (Many-to-One)
- `FACT_MONTHLY_BUDGETS.month_start_date_key` -> `DIM_DATE.date_key` (Many-to-One)

**Month-End Boundary Handling:** Because `transaction_date_key` and `posted_date_key` are separate role-playing foreign keys to `DIM_DATE`, analysts can measure cash-basis spending (by `transaction_date`) separately from statement-settlement lag (when a `2024-02-29` card purchase posts on `2024-03-01`).

---

## 4. How to Recreate the Diagram in draw.io (`app.diagrams.net`)
1. Open [https://app.diagrams.net](https://app.diagrams.net) and create a new **Blank Diagram**.
2. Enable the **Entity Relation** shape library (`+ More Shapes` -> check `Entity Relation` under Software).
3. Place `FACT_TRANSACTIONS` (center-left) and `FACT_MONTHLY_BUDGETS` (center-right) as **Table** entities; highlight PKs (`transaction_id`, `budget_id`) in bold and FKs in italics.
4. Arrange the 5 dimension tables radially around the facts: `DIM_DATE` (top center), `DIM_USERS` (left), `DIM_CATEGORIES` (right), `DIM_ACCOUNTS` (bottom-left), `DIM_MERCHANTS` (bottom-right).
5. Draw **1-to-Many** crow's-foot connectors (`1` at dimension PK, `0..N` at fact FK). Use a dashed line for the role-playing `posted_date_key -> DIM_DATE.date_key` link.
6. Export as `docs/star_schema_diagram.png` or `.drawio` for presentation slides.
