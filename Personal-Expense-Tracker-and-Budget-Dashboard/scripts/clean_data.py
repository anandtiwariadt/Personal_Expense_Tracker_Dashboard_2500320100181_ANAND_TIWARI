"""
Automated Data Cleaning, Validation, and Expense Categorisation Pipeline.

Reads raw tables from data/raw/, detects and resolves injected and organic
data-quality issues, performs Python rule-based expense categorisation for
Uncategorised transactions, preserves legitimate Pending/Cancelled/Refund rows,
writes cleaned CSVs to data/clean/, and produces:
  - reports/data_quality_log.csv
  - reports/quarantined_transactions.csv
  - reports/data_quality_summary.json
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import numpy as np
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = BASE_DIR / "data" / "raw"
CLEAN_DIR = BASE_DIR / "data" / "clean"
REPORTS_DIR = BASE_DIR / "reports"

VALID_STATUSES = {"Completed", "Refunded", "Pending", "Cancelled"}
VALID_PAYMENT_MODES = {
    "upi wallet": "UPI Wallet",
    "debit card": "Debit Card",
    "credit card": "Credit Card",
    "savings bank": "Savings Bank",
    "cash": "Cash",
}

KEYWORD_RULES: list[tuple[str, str]] = [
    (r"rent|nobroker|maintenance|society|urbannest", "CAT001"),
    (r"blinkit|bigbasket|dmart|reliance|kirana|grocery|produce|dairy|zepto", "CAT003"),
    (r"swiggy|zomato|eatclub|food delivery", "CAT005"),
    (r"starbucks|coffee|cafe|barbeque|restaurant", "CAT006"),
    (r"uber|ola|rapido|metro|cab|transit", "CAT007"),
    (r"fuel|petrol|indianoil|hpcl|shell", "CAT008"),
    (r"bescom|power|electricity|gas|water", "CAT009"),
    (r"jiofiber|airtel|act fibernet|broadband|mobile|internet", "CAT010"),
    (r"myntra|ajio|zudio|westside|apparel|footwear", "CAT011"),
    (r"amazon india|flipkart|croma|electronics|gadget", "CAT012"),
    (r"nykaa|mamaearth|personal care", "CAT013"),
    (r"apollo|pharmeasy|1mg|pharmacy|medicine", "CAT014"),
    (r"practo|lal pathlabs|manipal|doctor|diagnostics", "CAT015"),
    (r"netflix|spotify|prime|hotstar|streaming|ott", "CAT016"),
    (r"bookmyshow|pvr|inox|movies|events", "CAT017"),
    (r"coursera|udemy|crossword|courses|books", "CAT018"),
    (r"university|exam|nptel|tuition", "CAT019"),
    (r"indigo|irctc|redbus|flights|rail", "CAT020"),
    (r"makemytrip|airbnb|treebo|hotel|stays", "CAT021"),
]


def standardize_flag(series: pd.Series) -> tuple[pd.Series, int]:
    """Convert mixed boolean encodings (1/0/True/False/yes/no/Y/N) to 'Y'/'N'."""
    true_vals = {"y", "yes", "1", "true", "t"}
    false_vals = {"n", "no", "0", "false", "f"}

    raw_str = series.astype(str).str.strip()
    non_canonical = ~raw_str.isin(["Y", "N"])
    changed_count = int(non_canonical.sum())

    lower_str = raw_str.str.lower()
    flag_map = {v: "Y" for v in true_vals} | {v: "N" for v in false_vals}
    mapped = lower_str.map(flag_map)
    return mapped.astype("object"), changed_count


def parse_mixed_date(val: object) -> pd.Timestamp | pd.NaT:
    """Parse canonical ISO and non-standard date strings into pd.Timestamp."""
    if pd.isna(val):
        return pd.NaT
    s = str(val).strip()
    if not s or s.lower() == "nan":
        return pd.NaT
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%b-%Y", "%Y/%m/%d", "%d-%m-%Y"):
        try:
            return pd.to_datetime(s, format=fmt)
        except ValueError:
            continue
    return pd.to_datetime(s, errors="coerce")


def categorize_uncategorised_row(
    row: pd.Series,
    merchant_cat_map: dict[str, str],
) -> tuple[str, str]:
    """
    Classify CAT999 rows using merchant lookup first, then keyword rules on notes.
    Returns (resolved_category_id, categorisation_source).
    """
    mid = str(row["merchant_id"])
    m_cat = merchant_cat_map.get(mid, "CAT999")
    if m_cat != "CAT999":
        return m_cat, "Merchant Lookup"

    note_txt = str(row.get("notes", "") or "").lower()
    for pattern, target_cat in KEYWORD_RULES:
        if re.search(pattern, note_txt):
            return target_cat, "Keyword Rule"

    return "CAT999", "Remained Uncategorised"


def main() -> None:
    """Execute full cleaning workflow and save cleaned tables + quality reports."""
    CLEAN_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    dq_log: list[dict] = []

    # 1. Load raw tables
    dim_date = pd.read_csv(RAW_DIR / "dim_date.csv")
    dim_categories = pd.read_csv(RAW_DIR / "dim_categories.csv")
    dim_users = pd.read_csv(RAW_DIR / "dim_users.csv")
    dim_accounts = pd.read_csv(RAW_DIR / "dim_accounts.csv")
    dim_merchants = pd.read_csv(RAW_DIR / "dim_merchants.csv")
    fact_budgets = pd.read_csv(RAW_DIR / "fact_budgets.csv")
    fact_txns = pd.read_csv(RAW_DIR / "fact_transactions.csv")

    raw_txn_count = len(fact_txns)
    raw_budget_count = len(fact_budgets)

    # --------------------------------------------------------------------------
    # 2. Clean Dimension Tables
    # --------------------------------------------------------------------------
    # dim_users: impute missing city_tier from city
    city_to_tier = {
        "Mumbai": "Tier 1",
        "Bengaluru": "Tier 1",
        "Delhi NCR": "Tier 1",
        "Hyderabad": "Tier 1",
        "Pune": "Tier 2",
        "Jaipur": "Tier 2",
        "Ahmedabad": "Tier 2",
        "Kochi": "Tier 2",
        "Indore": "Tier 3",
        "Lucknow": "Tier 3",
        "Coimbatore": "Tier 3",
    }
    missing_tier_mask = dim_users["city_tier"].isna()
    n_missing_tier = int(missing_tier_mask.sum())
    if n_missing_tier > 0:
        dim_users.loc[missing_tier_mask, "city_tier"] = dim_users.loc[
            missing_tier_mask, "city"
        ].map(city_to_tier)
        dq_log.append(
            {
                "table_name": "dim_users",
                "issue": "missing_city_tier",
                "rule_applied": "Imputed missing city_tier using canonical city-to-tier mapping",
                "rows_affected": n_missing_tier,
                "action_type": "Corrected",
            }
        )

    # dim_accounts: standardize is_active flag
    dim_accounts["is_active"], n_acc_flags = standardize_flag(dim_accounts["is_active"])
    dq_log.append(
        {
            "table_name": "dim_accounts",
            "issue": "inconsistent_flag_encodings",
            "rule_applied": "Standardized is_active flags to canonical Y/N",
            "rows_affected": n_acc_flags,
            "action_type": "Corrected",
        }
    )

    # dim_merchants: add MCH000 fallback row for orphan merchant_id mapping
    if "MCH000" not in set(dim_merchants["merchant_id"]):
        unknown_mch = pd.DataFrame(
            [
                {
                    "merchant_id": "MCH000",
                    "merchant_name": "Unknown / Unverified Merchant",
                    "default_category_id": "CAT999",
                    "merchant_type": "P2P / Unverified",
                    "city_tier_availability": "All Tiers",
                }
            ]
        )
        dim_merchants = pd.concat([unknown_mch, dim_merchants], ignore_index=True)

    # --------------------------------------------------------------------------
    # 3. Clean fact_budgets (exclude impossible budget_limit_inr <= 0)
    # --------------------------------------------------------------------------
    invalid_bdg_mask = fact_budgets["budget_limit_inr"].isna() | (
        fact_budgets["budget_limit_inr"] <= 0
    )
    n_invalid_bdg = int(invalid_bdg_mask.sum())
    fact_budgets_clean = fact_budgets.loc[~invalid_bdg_mask].copy()
    dq_log.append(
        {
            "table_name": "fact_budgets",
            "issue": "impossible_numeric_values",
            "rule_applied": "Excluded budget rows with budget_limit_inr <= 0 to prevent zero-division in utilization KPIs",
            "rows_affected": n_invalid_bdg,
            "action_type": "Excluded",
        }
    )

    # --------------------------------------------------------------------------
    # 4. Clean fact_transactions
    # --------------------------------------------------------------------------
    txns = fact_txns.copy()
    quarantine_parts: list[pd.DataFrame] = []

    # 4a. Deduplicate by transaction_id
    dup_mask = txns.duplicated(subset=["transaction_id"], keep="first")
    n_dups = int(dup_mask.sum())
    if n_dups > 0:
        q_dup = txns.loc[dup_mask].copy()
        q_dup["quarantine_reason"] = "duplicate_transaction_id"
        quarantine_parts.append(q_dup)
        txns = txns.loc[~dup_mask].copy()
    dq_log.append(
        {
            "table_name": "fact_transactions",
            "issue": "duplicate_transaction_id",
            "rule_applied": "Kept first canonical record per transaction_id; quarantined duplicate rows",
            "rows_affected": n_dups,
            "action_type": "Excluded",
        }
    )

    # 4b. Referential integrity: orphan user_id / account_id -> quarantine; orphan merchant_id -> MCH000
    valid_users = set(dim_users["user_id"])
    valid_accounts = set(dim_accounts["account_id"])
    valid_merchants = set(dim_merchants["merchant_id"])

    orphan_user_mask = ~txns["user_id"].isin(valid_users) | ~txns["account_id"].isin(
        valid_accounts
    )
    n_orphan_users = int(orphan_user_mask.sum())
    if n_orphan_users > 0:
        q_ou = txns.loc[orphan_user_mask].copy()
        q_ou["quarantine_reason"] = "orphan_user_or_account_fk"
        quarantine_parts.append(q_ou)
        txns = txns.loc[~orphan_user_mask].copy()
    dq_log.append(
        {
            "table_name": "fact_transactions",
            "issue": "orphan_user_or_account_fk",
            "rule_applied": "Quarantined transactions referencing missing user_id or account_id to enforce FK integrity",
            "rows_affected": n_orphan_users,
            "action_type": "Excluded",
        }
    )

    orphan_mch_mask = ~txns["merchant_id"].isin(valid_merchants)
    n_orphan_mch = int(orphan_mch_mask.sum())
    if n_orphan_mch > 0:
        txns.loc[orphan_mch_mask, "merchant_id"] = "MCH000"
    dq_log.append(
        {
            "table_name": "fact_transactions",
            "issue": "orphan_merchant_fk",
            "rule_applied": "Mapped unknown merchant_id values to MCH000 (Unknown / Unverified Merchant) and retained rows",
            "rows_affected": n_orphan_mch,
            "action_type": "Corrected",
        }
    )

    # 4c. Validate transaction_status (quarantine invalid statuses)
    txns["transaction_status"] = (
        txns["transaction_status"].astype(str).str.strip().str.title()
    )
    inv_status_mask = ~txns["transaction_status"].isin(VALID_STATUSES)
    n_inv_status = int(inv_status_mask.sum())
    if n_inv_status > 0:
        q_st = txns.loc[inv_status_mask].copy()
        q_st["quarantine_reason"] = "invalid_transaction_status"
        quarantine_parts.append(q_st)
        txns = txns.loc[~inv_status_mask].copy()
    dq_log.append(
        {
            "table_name": "fact_transactions",
            "issue": "invalid_transaction_status",
            "rule_applied": "Quarantined rows with non-canonical status (UNKNOWN_ERR, Error, Voided)",
            "rows_affected": n_inv_status,
            "action_type": "Excluded",
        }
    )

    # 4d. Validate numeric ranges (quarantine amount <= 0 or extreme glitch >= 1,000,000)
    txns["amount_inr"] = pd.to_numeric(txns["amount_inr"], errors="coerce")
    bad_amt_mask = (
        txns["amount_inr"].isna()
        | (txns["amount_inr"] <= 0)
        | (txns["amount_inr"] >= 1000000)
    )
    n_bad_amt = int(bad_amt_mask.sum())
    if n_bad_amt > 0:
        q_amt = txns.loc[bad_amt_mask].copy()
        q_amt["quarantine_reason"] = "impossible_numeric_amount"
        quarantine_parts.append(q_amt)
        txns = txns.loc[~bad_amt_mask].copy()
    dq_log.append(
        {
            "table_name": "fact_transactions",
            "issue": "impossible_numeric_values",
            "rule_applied": "Quarantined transactions with amount_inr <= 0 or extreme glitch outliers >= 1,000,000 INR",
            "rows_affected": n_bad_amt,
            "action_type": "Excluded",
        }
    )

    # 4e. Standardize date formats & fix posted_date < transaction_date
    iso_pattern = re.compile(r"^\d{4}-\d{2}-\d{2}$")
    non_iso_mask = ~txns["transaction_date"].astype(str).str.match(iso_pattern)
    n_mixed_dates = int(non_iso_mask.sum())

    parsed_txn_dt = txns["transaction_date"].apply(parse_mixed_date)
    txns["transaction_date"] = parsed_txn_dt.dt.strftime("%Y-%m-%d")
    txns["transaction_date_key"] = parsed_txn_dt.dt.strftime("%Y%m%d").astype(int)

    dq_log.append(
        {
            "table_name": "fact_transactions",
            "issue": "mixed_date_formats",
            "rule_applied": "Parsed DD/MM/YYYY, DD-Mon-YYYY, and YYYY/MM/DD to canonical YYYY-MM-DD and rebuilt date_key",
            "rows_affected": n_mixed_dates,
            "action_type": "Corrected",
        }
    )

    # Parse posted_date where not legitimately missing (Pending / Cancelled)
    settled_mask = txns["transaction_status"].isin(["Completed", "Refunded"])
    parsed_posted_dt = txns["posted_date"].apply(parse_mixed_date)
    neg_lag_mask = settled_mask & parsed_posted_dt.notna() & (parsed_posted_dt < parsed_txn_dt)
    n_neg_lag = int(neg_lag_mask.sum())
    if n_neg_lag > 0:
        parsed_posted_dt.loc[neg_lag_mask] = parsed_txn_dt.loc[neg_lag_mask]

    # Legitimately empty posted_date for Pending / Cancelled
    unsettled_mask = txns["transaction_status"].isin(["Pending", "Cancelled"])
    parsed_posted_dt.loc[unsettled_mask] = pd.NaT

    txns["posted_date"] = parsed_posted_dt.dt.strftime("%Y-%m-%d")
    txns.loc[parsed_posted_dt.isna(), "posted_date"] = np.nan
    txns["posted_date_key"] = pd.to_numeric(
        parsed_posted_dt.dt.strftime("%Y%m%d"), errors="coerce"
    ).astype("Int64")

    dq_log.append(
        {
            "table_name": "fact_transactions",
            "issue": "posted_before_transaction_date",
            "rule_applied": "Detected negative settlement lags (posted_date < transaction_date) and aligned posted_date to transaction_date",
            "rows_affected": n_neg_lag,
            "action_type": "Corrected",
        }
    )

    # 4f. Standardize payment_mode (impute missing from dim_accounts) & text labels
    acc_type_map = dim_accounts.set_index("account_id")["account_type"].to_dict()
    miss_pm_mask = txns["payment_mode"].isna()
    n_miss_pm = int(miss_pm_mask.sum())
    if n_miss_pm > 0:
        txns.loc[miss_pm_mask, "payment_mode"] = txns.loc[miss_pm_mask, "account_id"].map(
            acc_type_map
        )

    pm_norm = txns["payment_mode"].astype(str).str.strip().str.replace(r"\s+", " ", regex=True)
    pm_changed_mask = pm_norm != txns["payment_mode"].astype(str)
    pm_mapped = pm_norm.str.lower().map(VALID_PAYMENT_MODES).fillna(pm_norm)
    n_pm_std = int((pm_mapped != txns["payment_mode"].astype(str)).sum()) - n_miss_pm
    txns["payment_mode"] = pm_mapped

    dq_log.append(
        {
            "table_name": "fact_transactions",
            "issue": "missing_payment_mode",
            "rule_applied": "Imputed missing payment_mode from dim_accounts.account_type via account_id",
            "rows_affected": n_miss_pm,
            "action_type": "Corrected",
        }
    )

    # 4g. Standardize boolean flags
    txns["is_recurring"], n_rec_flags = standardize_flag(txns["is_recurring"])
    txns["is_weekend_txn"], n_wk_flags = standardize_flag(txns["is_weekend_txn"])
    dq_log.append(
        {
            "table_name": "fact_transactions",
            "issue": "inconsistent_flag_encodings",
            "rule_applied": "Standardized is_recurring and is_weekend_txn flags (1/0/True/False/yes/no) to Y/N",
            "rows_affected": n_rec_flags + n_wk_flags,
            "action_type": "Corrected",
        }
    )

    # 4h. Standardize raw_category_name & perform Python expense categorisation on CAT999
    cat_name_map = dim_categories.set_index("category_id")["category_name"].to_dict()
    merchant_cat_map = dim_merchants.set_index("merchant_id")["default_category_id"].to_dict()

    # Track text normalization issues on raw_category_name before mapping
    raw_cat_clean = (
        txns["raw_category_name"]
        .astype(str)
        .str.strip()
        .str.replace(r"\s+", " ", regex=True)
    )
    expected_cat_name = txns["category_id"].map(cat_name_map)
    n_inconsistent_cat_lbl = int(
        ((raw_cat_clean != txns["raw_category_name"].astype(str)) | (raw_cat_clean != expected_cat_name))
        .sum()
    )

    uncat_mask = txns["category_id"] == "CAT999"
    n_uncat_total = int(uncat_mask.sum())

    txns["was_uncategorised"] = np.where(uncat_mask, "Y", "N")
    txns["categorisation_source"] = "Original"

    resolved_merchant = 0
    resolved_keyword = 0
    remained_uncat = 0

    for idx in txns.index[uncat_mask]:
        new_cid, src = categorize_uncategorised_row(txns.loc[idx], merchant_cat_map)
        txns.loc[idx, "category_id"] = new_cid
        txns.loc[idx, "categorisation_source"] = src
        if src == "Merchant Lookup":
            resolved_merchant += 1
        elif src == "Keyword Rule":
            resolved_keyword += 1
        else:
            remained_uncat += 1

    # Sync canonical raw_category_name after categorization
    txns["raw_category_name"] = txns["category_id"].map(cat_name_map)

    dq_log.append(
        {
            "table_name": "fact_transactions",
            "issue": "inconsistent_text_labels",
            "rule_applied": "Trimmed whitespace, standardized case, and aligned raw_category_name & payment_mode to canonical taxonomy",
            "rows_affected": max(0, n_inconsistent_cat_lbl + max(0, n_pm_std)),
            "action_type": "Corrected",
        }
    )
    dq_log.append(
        {
            "table_name": "fact_transactions",
            "issue": "uncategorised_expenses_resolved",
            "rule_applied": f"Categorised raw CAT999 entries ({resolved_merchant} via merchant lookup, {resolved_keyword} via keyword rules, {remained_uncat} remained CAT999)",
            "rows_affected": n_uncat_total,
            "action_type": "Corrected",
        }
    )

    # 4i. Recompute & verify signed_amount_inr (NULL for Pending/Cancelled; negative for Refund)
    txns["signed_amount_inr"] = np.where(
        txns["transaction_status"] == "Completed",
        txns["amount_inr"],
        np.where(
            txns["transaction_status"] == "Refunded",
            -txns["amount_inr"],
            np.nan,
        ),
    )

    # Clean notes whitespace while keeping missing notes as NaN (not 'nan' or empty)
    n_missing_notes = int(txns["notes"].isna().sum())
    txns.loc[txns["notes"].notna(), "notes"] = (
        txns.loc[txns["notes"].notna(), "notes"].astype(str).str.strip()
    )
    dq_log.append(
        {
            "table_name": "fact_transactions",
            "issue": "missing_notes_retained",
            "rule_applied": "Retained legitimate missing free-text notes as NULL without dropping transactions",
            "rows_affected": n_missing_notes,
            "action_type": "Retained",
        }
    )

    # Log non-error control cases
    n_pending_cancelled = int(unsettled_mask.sum())
    n_refunds = int((txns["transaction_status"] == "Refunded").sum())
    dq_log.append(
        {
            "table_name": "fact_transactions",
            "issue": "legitimate_pending_cancelled_retained",
            "rule_applied": "Retained Pending/Cancelled rows with NULL posted_date & NULL signed_amount_inr (never coerced to 0)",
            "rows_affected": n_pending_cancelled,
            "action_type": "Retained",
        }
    )
    dq_log.append(
        {
            "table_name": "fact_transactions",
            "issue": "legitimate_refund_entries_retained",
            "rule_applied": "Retained Refunded entries with negative signed_amount_inr to offset gross category spend",
            "rows_affected": n_refunds,
            "action_type": "Retained",
        }
    )

    # Sort cleanly by transaction_date, transaction_id
    txns = txns.sort_values(["transaction_date", "transaction_id"]).reset_index(drop=True)

    # --------------------------------------------------------------------------
    # 5. Validate Referential Integrity & Export Clean Files
    # --------------------------------------------------------------------------
    assert set(txns["user_id"]).issubset(set(dim_users["user_id"]))
    assert set(txns["account_id"]).issubset(set(dim_accounts["account_id"]))
    assert set(txns["category_id"]).issubset(set(dim_categories["category_id"]))
    assert set(txns["merchant_id"]).issubset(set(dim_merchants["merchant_id"]))
    assert set(txns["transaction_date_key"]).issubset(set(dim_date["date_key"]))
    assert fact_budgets_clean["budget_limit_inr"].gt(0).all()

    dim_date.to_csv(CLEAN_DIR / "dim_date.csv", index=False)
    dim_categories.to_csv(CLEAN_DIR / "dim_categories.csv", index=False)
    dim_users.to_csv(CLEAN_DIR / "dim_users.csv", index=False)
    dim_accounts.to_csv(CLEAN_DIR / "dim_accounts.csv", index=False)
    dim_merchants.to_csv(CLEAN_DIR / "dim_merchants.csv", index=False)
    fact_budgets_clean.to_csv(CLEAN_DIR / "fact_budgets.csv", index=False)
    txns.to_csv(CLEAN_DIR / "fact_transactions.csv", index=False)

    dq_df = pd.DataFrame(dq_log)
    dq_df.to_csv(REPORTS_DIR / "data_quality_log.csv", index=False)

    if quarantine_parts:
        quarantine_df = pd.concat(quarantine_parts, ignore_index=True)
    else:
        quarantine_df = pd.DataFrame()
    quarantine_df.to_csv(REPORTS_DIR / "quarantined_transactions.csv", index=False)

    excluded_txn_count = len(quarantine_df)
    summary = {
        "fact_transactions": {
            "original_row_count": raw_txn_count,
            "cleaned_row_count": len(txns),
            "excluded_row_count": excluded_txn_count,
            "duplicate_count": n_dups,
            "orphan_fk_excluded": n_orphan_users,
            "invalid_status_excluded": n_inv_status,
            "impossible_numeric_excluded": n_bad_amt,
            "orphan_merchant_mapped": n_orphan_mch,
            "mixed_dates_parsed": n_mixed_dates,
            "negative_lag_corrected": n_neg_lag,
            "missing_payment_mode_imputed": n_miss_pm,
            "missing_notes_retained": n_missing_notes,
            "uncategorised_total": n_uncat_total,
            "uncategorised_resolved_merchant": resolved_merchant,
            "uncategorised_resolved_keyword": resolved_keyword,
            "uncategorised_remaining": remained_uncat,
            "pending_cancelled_retained": n_pending_cancelled,
            "refunds_retained": n_refunds,
        },
        "fact_budgets": {
            "original_row_count": raw_budget_count,
            "cleaned_row_count": len(fact_budgets_clean),
            "excluded_invalid_budgets": n_invalid_bdg,
        },
    }
    with open(REPORTS_DIR / "data_quality_summary.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    print("Cleaning completed successfully!")
    print(f"  fact_transactions: {raw_txn_count:,} raw -> {len(txns):,} clean ({excluded_txn_count} quarantined)")
    print(f"  fact_budgets:      {raw_budget_count:,} raw -> {len(fact_budgets_clean):,} clean ({n_invalid_bdg} excluded)")
    print(f"  Uncategorised resolved: {resolved_merchant + resolved_keyword}/{n_uncat_total} (merchant={resolved_merchant}, keyword={resolved_keyword}, remaining={remained_uncat})")
    print(f"  Logs saved to: {REPORTS_DIR}")


if __name__ == "__main__":
    main()
