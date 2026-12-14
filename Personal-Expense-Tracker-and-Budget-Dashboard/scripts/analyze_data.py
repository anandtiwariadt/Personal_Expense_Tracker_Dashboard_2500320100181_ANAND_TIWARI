"""
KPI Computation, Budget Reconciliation, Statistical Analysis & Chart Generation.

Reads cleaned tables exclusively from data/clean/, computes all documented KPIs
with strict zero-division guards, reconciles monthly totals against budgets,
generates 7 publication-quality charts in reports/charts/, runs an optional
clearly-labeled scikit-learn budget-breach classification baseline, and saves
all metrics to reports/kpis.json.
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import numpy as np
import pandas as pd
import seaborn as sns
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import classification_report, f1_score, precision_score, recall_score, roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

BASE_DIR = Path(__file__).resolve().parent.parent
CLEAN_DIR = BASE_DIR / "data" / "clean"
REPORTS_DIR = BASE_DIR / "reports"
CHARTS_DIR = REPORTS_DIR / "charts"

sns.set_theme(style="whitegrid", palette="deep")
plt.rcParams.update(
    {
        "figure.dpi": 140,
        "axes.titlesize": 13,
        "axes.titleweight": "bold",
        "axes.labelsize": 10,
        "xtick.labelsize": 9,
        "ytick.labelsize": 9,
    }
)


def safe_div(num: float, den: float, scale: float = 1.0) -> float | None:
    """Zero-division guard returning None when denominator <= 0."""
    if den is None or pd.isna(den) or den <= 0:
        return None
    return round(float(num / den) * scale, 2)


def build_budget_reconciliation(
    txns: pd.DataFrame,
    budgets: pd.DataFrame,
    users: pd.DataFrame,
    cats: pd.DataFrame,
) -> pd.DataFrame:
    """
    Reconcile settled monthly spend against monthly category budgets at the
    (user_id, category_id, budget_month) grain.
    """
    settled = txns[txns["transaction_status"].isin(["Completed", "Refunded"])].copy()
    settled["year_month"] = settled["transaction_date"].str.slice(0, 7)
    settled["gross_expense_col"] = np.where(
        settled["transaction_type"] == "Expense", settled["amount_inr"], 0.0
    )
    settled["refund_amount_col"] = np.where(
        settled["transaction_type"] == "Refund", settled["amount_inr"], 0.0
    )

    monthly_cat_spend = (
        settled.groupby(["user_id", "category_id", "year_month"], as_index=False)
        .agg(
            settled_txn_count=("transaction_id", "count"),
            gross_expense_inr=("gross_expense_col", "sum"),
            refund_amount_inr=("refund_amount_col", "sum"),
            net_spend_inr=("signed_amount_inr", "sum"),
        )
    )

    rec = (
        budgets.merge(
            monthly_cat_spend,
            left_on=["user_id", "category_id", "budget_month"],
            right_on=["user_id", "category_id", "year_month"],
            how="left",
        )
        .merge(
            users[["user_id", "user_segment", "city_tier", "income_bracket", "monthly_income_inr"]],
            on="user_id",
            how="left",
        )
        .merge(
            cats[["category_id", "category_name", "sub_category", "expense_type", "is_fixed_cost"]],
            on="category_id",
            how="left",
        )
    )

    for col in ["settled_txn_count", "gross_expense_inr", "refund_amount_inr", "net_spend_inr"]:
        rec[col] = rec[col].fillna(0.0)

    rec["settled_txn_count"] = rec["settled_txn_count"].astype(int)
    rec["utilization_pct"] = np.where(
        rec["budget_limit_inr"] > 0,
        (rec["net_spend_inr"] / rec["budget_limit_inr"]) * 100.0,
        np.nan,
    )
    rec["is_budget_breach"] = (rec["net_spend_inr"] > rec["budget_limit_inr"]).astype(int)
    rec["variance_inr"] = (rec["net_spend_inr"] - rec["budget_limit_inr"]).round(2)
    rec["budget_status"] = np.where(
        rec["utilization_pct"] > 100.0,
        "BREACH",
        np.where(
            rec["utilization_pct"] >= rec["alert_threshold_pct"],
            "WARNING",
            "WITHIN_BUDGET",
        ),
    )
    return rec


def run_stretch_classifier(rec_df: pd.DataFrame, settled_txns: pd.DataFrame, accounts: pd.DataFrame) -> dict:
    """
    Optional stretch baseline: predict is_budget_breach on active user-category-months
    using scikit-learn RandomForestClassifier with class_weight='balanced'.
    Strictly descriptive of synthetic associations; never for individual decisions.
    """
    # Filter to active budgeted category-months where at least 1 transaction occurred
    active = rec_df[rec_df["settled_txn_count"] > 0].copy()
    active["month_num"] = active["budget_month"].str.slice(5, 7).astype(int)
    active["is_festive_season"] = active["month_num"].isin([10, 11, 12]).astype(int)

    # Compute primary payment channel per user-category-month
    settled = settled_txns.merge(accounts[["account_id", "payment_channel"]], on="account_id", how="left")
    settled["year_month"] = settled["transaction_date"].str.slice(0, 7)
    dom_chan = (
        settled.groupby(["user_id", "category_id", "year_month", "payment_channel"], as_index=False)
        .size()
        .sort_values("size", ascending=False)
        .drop_duplicates(["user_id", "category_id", "year_month"])
        .rename(columns={"payment_channel": "primary_channel"})
    )
    active = active.merge(
        dom_chan[["user_id", "category_id", "year_month", "primary_channel"]],
        left_on=["user_id", "category_id", "budget_month"],
        right_on=["user_id", "category_id", "year_month"],
        how="left",
    )
    active["primary_channel"] = active["primary_channel"].fillna("Digital UPI")

    feature_cols_num = ["monthly_income_inr", "budget_limit_inr", "month_num", "is_festive_season"]
    feature_cols_cat = ["user_segment", "city_tier", "category_name", "expense_type", "primary_channel"]
    X = active[feature_cols_num + feature_cols_cat]
    y = active["is_budget_breach"]

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.25, random_state=42, stratify=y
    )

    pre = ColumnTransformer(
        transformers=[
            ("num", "passthrough", feature_cols_num),
            ("cat", OneHotEncoder(handle_unknown="ignore"), feature_cols_cat),
        ]
    )
    clf = Pipeline(
        steps=[
            ("prep", pre),
            (
                "rf",
                RandomForestClassifier(
                    n_estimators=120,
                    max_depth=10,
                    class_weight="balanced",
                    random_state=42,
                    n_jobs=1,
                ),
            ),
        ]
    )
    clf.fit(X_train, y_train)
    y_pred = clf.predict(X_test)
    y_prob = clf.predict_proba(X_test)[:, 1]

    feat_names = feature_cols_num + list(
        clf.named_steps["prep"].named_transformers_["cat"].get_feature_names_out(feature_cols_cat)
    )
    importances = clf.named_steps["rf"].feature_importances_
    imp_df = (
        pd.DataFrame({"feature": feat_names, "importance": importances})
        .sort_values("importance", ascending=False)
        .head(10)
    )

    # Save stretch feature importance chart
    fig, ax = plt.subplots(figsize=(8.5, 4.8))
    sns.barplot(data=imp_df, x="importance", y="feature", hue="feature", legend=False, palette="viridis", ax=ax)
    ax.set_title("Stretch Classifier: Top 10 Drivers of Budget Breach\n(Synthetic Data Associations Only — Not for Individual Decisions)")
    ax.set_xlabel("Random Forest Feature Importance")
    ax.set_ylabel("")
    plt.tight_layout()
    plt.savefig(CHARTS_DIR / "07_stretch_breach_feature_importance.png")
    plt.close(fig)

    return {
        "disclaimer": "Optional stretch model trained on synthetic user-category-month data; describes synthetic associations only and must never drive individual credit or financial decisions.",
        "model": "RandomForestClassifier (class_weight='balanced')",
        "sample_rows_active_budgets": int(len(active)),
        "positive_breach_rate_pct": round(float(y.mean() * 100), 2),
        "precision_breach": round(float(precision_score(y_test, y_pred, zero_division=0)), 4),
        "recall_breach": round(float(recall_score(y_test, y_pred, zero_division=0)), 4),
        "f1_breach": round(float(f1_score(y_test, y_pred, zero_division=0)), 4),
        "roc_auc": round(float(roc_auc_score(y_test, y_prob)), 4),
        "top_features": [
            {"feature": r["feature"], "importance": round(float(r["importance"]), 4)}
            for _, r in imp_df.iterrows()
        ],
    }


def generate_charts(
    settled: pd.DataFrame,
    completed_exp: pd.DataFrame,
    rec_df: pd.DataFrame,
    monthly_df: pd.DataFrame,
    merchants: pd.DataFrame,
    accounts: pd.DataFrame,
) -> None:
    """Create 6 core analytical PNG charts in reports/charts/."""

    # 1. Monthly Spend vs Budget Trend over 24 Months
    fig, ax = plt.subplots(figsize=(11, 5.2))
    x = np.arange(len(monthly_df))
    ax.plot(x, monthly_df["net_spend_inr"] / 1e5, marker="o", linewidth=2.3, color="#1f77b4", label="Net Spend (₹ Lakhs)")
    ax.plot(x, monthly_df["gross_expense_inr"] / 1e5, linestyle="--", linewidth=1.6, color="#ff7f0e", label="Gross Expense (₹ Lakhs)")
    ax.plot(x, monthly_df["total_budget_inr"] / 1e5, linestyle=":", linewidth=2.0, color="#2ca02c", label="Allocated Budget (₹ Lakhs)")

    # Highlight festive Oct-Nov peaks
    for idx, ym in enumerate(monthly_df["year_month"]):
        if ym.endswith("-10") or ym.endswith("-11"):
            ax.axvspan(idx - 0.35, idx + 0.35, color="#fdebd0", alpha=0.55)

    ax.set_xticks(x)
    ax.set_xticklabels(monthly_df["year_month"], rotation=45, ha="right")
    ax.set_ylabel("Amount (INR Lakhs)")
    ax.set_title("Monthly Personal Expense, Gross Spend & Budget Trend (2024–2025)\nShaded: Festive Season (Oct–Nov)")
    ax.legend(loc="upper left")
    plt.tight_layout()
    plt.savefig(CHARTS_DIR / "01_monthly_spend_vs_budget_trend.png")
    plt.close(fig)

    # 2. Distribution by Main Category (Horizontal Bar)
    cat_agg = (
        settled.groupby(["category_name", "expense_type"], as_index=False)
        .agg(net_spend_inr=("signed_amount_inr", "sum"))
        .sort_values("net_spend_inr", ascending=True)
    )
    fig, ax = plt.subplots(figsize=(9.5, 5.5))
    palette_map = {"Essential": "#2b5c8f", "Discretionary": "#e07a5f", "Unclassified": "#7f8c8d"}
    colors = [palette_map.get(et, "#555") for et in cat_agg["expense_type"]]
    bars = ax.barh(cat_agg["category_name"], cat_agg["net_spend_inr"] / 1e5, color=colors)
    total_net = cat_agg["net_spend_inr"].sum()
    for bar, val in zip(bars, cat_agg["net_spend_inr"]):
        pct = (val / total_net) * 100.0 if total_net > 0 else 0.0
        ax.text(bar.get_width() + 0.4, bar.get_y() + bar.get_height() / 2, f"₹{val/1e5:.1f}L ({pct:.1f}%)", va="center", fontsize=8.5)
    ax.set_xlabel("Net Spend (INR Lakhs)")
    ax.set_title("Net Spend Distribution by Expense Category (Essential vs. Discretionary)")
    ax.set_xlim(0, (cat_agg["net_spend_inr"].max() / 1e5) * 1.24)
    from matplotlib.patches import Patch
    ax.legend(handles=[Patch(color="#2b5c8f", label="Essential"), Patch(color="#e07a5f", label="Discretionary")], loc="lower right")
    plt.tight_layout()
    plt.savefig(CHARTS_DIR / "02_category_spend_distribution.png")
    plt.close(fig)

    # 3. Budget Breach Rate (%) by Category (Active Budgeted Pairs)
    active_rec = rec_df[rec_df["settled_txn_count"] > 0]
    cat_breach = (
        active_rec.groupby(["category_name", "expense_type"], as_index=False)
        .agg(
            active_budgets=("budget_id", "count"),
            breaches=("is_budget_breach", "sum"),
        )
    )
    cat_breach["breach_rate_pct"] = (cat_breach["breaches"] / cat_breach["active_budgets"]) * 100.0
    cat_breach = cat_breach.sort_values("breach_rate_pct", ascending=False)

    fig, ax = plt.subplots(figsize=(9.5, 5.2))
    sns.barplot(
        data=cat_breach,
        x="breach_rate_pct",
        y="category_name",
        hue="expense_type",
        palette={"Essential": "#2b5c8f", "Discretionary": "#e07a5f"},
        dodge=False,
        ax=ax,
    )
    for p in ax.patches:
        w = p.get_width()
        if w > 0:
            ax.text(w + 0.6, p.get_y() + p.get_height() / 2, f"{w:.1f}%", va="center", fontsize=8.5)
    ax.set_xlabel("Budget Breach Rate (%) among Active Category-Months")
    ax.set_ylabel("")
    ax.set_title("Monthly Budget Breach Rate (%) by Category & Essentiality")
    ax.set_xlim(0, cat_breach["breach_rate_pct"].max() * 1.18)
    ax.legend(title="Expense Type", loc="lower right")
    plt.tight_layout()
    plt.savefig(CHARTS_DIR / "03_budget_breach_rate_by_category.png")
    plt.close(fig)

    # 4. Distribution of Transaction Amounts Split by Expense vs Refund (Box + Strip Summary)
    fig, ax = plt.subplots(figsize=(8.5, 5.0))
    plot_df = settled.copy()
    plot_df["log_amount"] = np.log10(plot_df["amount_inr"])
    sns.boxplot(
        data=plot_df,
        x="transaction_type",
        y="amount_inr",
        hue="transaction_type",
        legend=False,
        palette={"Expense": "#1f77b4", "Refund": "#2ca02c"},
        showfliers=False,
        ax=ax,
    )
    ax.yaxis.set_major_formatter(mticker.StrMethodFormatter("₹{x:,.0f}"))
    ax.set_xlabel("Transaction Type")
    ax.set_ylabel("Transaction Amount (INR, outliers hidden)")
    ax.set_title("Transaction Value Distribution: Completed Expenses vs. Merchant Refunds")
    plt.tight_layout()
    plt.savefig(CHARTS_DIR / "04_expense_vs_refund_distribution.png")
    plt.close(fig)

    # 5. Top 8 and Bottom 8 Merchants by Net Spend
    mch_spend = (
        settled[settled["merchant_id"] != "MCH000"]
        .merge(merchants[["merchant_id", "merchant_name"]], on="merchant_id", how="left")
        .groupby("merchant_name", as_index=False)
        .agg(net_spend_inr=("signed_amount_inr", "sum"))
        .sort_values("net_spend_inr", ascending=False)
    )
    top8 = mch_spend.head(8).assign(group="Top 8 Merchants")
    bot8 = mch_spend.tail(8).assign(group="Bottom 8 Merchants")
    tb = pd.concat([top8, bot8]).sort_values("net_spend_inr", ascending=True)

    fig, ax = plt.subplots(figsize=(9.5, 6.0))
    sns.barplot(
        data=tb,
        x="net_spend_inr",
        y="merchant_name",
        hue="group",
        palette={"Top 8 Merchants": "#1f77b4", "Bottom 8 Merchants": "#95a5a6"},
        dodge=False,
        ax=ax,
    )
    ax.xaxis.set_major_formatter(mticker.StrMethodFormatter("₹{x:,.0f}"))
    ax.set_xlabel("Total Net Spend (INR)")
    ax.set_ylabel("")
    ax.set_title("Top 8 vs. Bottom 8 Merchants by Net Spend (2024–2025)")
    ax.legend(title="Rank Tier", loc="lower right")
    plt.tight_layout()
    plt.savefig(CHARTS_DIR / "05_top_bottom_merchants_ranking.png")
    plt.close(fig)

    # 6. Two-Dimension Relationship Heatmap: User Segment x Payment Channel Avg Ticket & Txn Share
    seg_chan = (
        completed_exp.merge(accounts[["account_id", "payment_channel"]], on="account_id", how="left")
        .pivot_table(
            index="user_segment",
            columns="payment_channel",
            values="amount_inr",
            aggfunc="mean",
        )
    )
    fig, ax = plt.subplots(figsize=(8.8, 4.8))
    sns.heatmap(seg_chan, annot=True, fmt=",.0f", cmap="YlGnBu", linewidths=0.5, ax=ax)
    ax.set_title("Relationship View: Mean Expense Ticket Size (INR) by Segment & Channel")
    ax.set_xlabel("Payment Channel")
    ax.set_ylabel("User Segment")
    plt.tight_layout()
    plt.savefig(CHARTS_DIR / "06_segment_channel_heatmap.png")
    plt.close(fig)


def main() -> None:
    """Compute all KPIs, reconcile monthly totals, generate charts, and save JSON."""
    CHARTS_DIR.mkdir(parents=True, exist_ok=True)

    dim_date = pd.read_csv(CLEAN_DIR / "dim_date.csv")
    dim_categories = pd.read_csv(CLEAN_DIR / "dim_categories.csv")
    dim_users = pd.read_csv(CLEAN_DIR / "dim_users.csv")
    dim_accounts = pd.read_csv(CLEAN_DIR / "dim_accounts.csv")
    dim_merchants = pd.read_csv(CLEAN_DIR / "dim_merchants.csv")
    fact_budgets = pd.read_csv(CLEAN_DIR / "fact_budgets.csv")
    fact_txns = pd.read_csv(CLEAN_DIR / "fact_transactions.csv")

    # Enrich transactions with category & user & date flags
    txns_enr = (
        fact_txns.merge(
            dim_categories[["category_id", "category_name", "sub_category", "expense_type"]],
            on="category_id",
            how="left",
        )
        .merge(
            dim_users[["user_id", "user_segment", "city_tier", "income_bracket"]],
            on="user_id",
            how="left",
        )
        .merge(
            dim_date[["date_key", "year_month", "is_month_end", "season"]],
            left_on="transaction_date_key",
            right_on="date_key",
            how="left",
        )
    )

    settled = txns_enr[txns_enr["transaction_status"].isin(["Completed", "Refunded"])].copy()
    completed_exp = txns_enr[
        (txns_enr["transaction_status"] == "Completed") & (txns_enr["transaction_type"] == "Expense")
    ].copy()
    refunds = txns_enr[txns_enr["transaction_status"] == "Refunded"].copy()
    unsettled = txns_enr[txns_enr["transaction_status"].isin(["Pending", "Cancelled"])].copy()

    # Budget reconciliation table
    rec_df = build_budget_reconciliation(txns_enr, fact_budgets, dim_users, dim_categories)
    active_rec = rec_df[rec_df["settled_txn_count"] > 0]

    # Monthly series with MoM growth
    settled["gross_expense_col"] = np.where(
        settled["transaction_type"] == "Expense", settled["amount_inr"], 0.0
    )
    settled["refund_amount_col"] = np.where(
        settled["transaction_type"] == "Refund", settled["amount_inr"], 0.0
    )
    monthly_txn = (
        settled.groupby("year_month", as_index=False)
        .agg(
            settled_txns=("transaction_id", "count"),
            gross_expense_inr=("gross_expense_col", "sum"),
            refund_amount_inr=("refund_amount_col", "sum"),
            net_spend_inr=("signed_amount_inr", "sum"),
        )
        .sort_values("year_month")
    )
    monthly_bdg = (
        rec_df.groupby("budget_month", as_index=False)
        .agg(
            total_budget_inr=("budget_limit_inr", "sum"),
            active_budgets=("settled_txn_count", lambda s: int((s > 0).sum())),
            breached_budgets=("is_budget_breach", "sum"),
        )
    )
    monthly_df = monthly_txn.merge(monthly_bdg, left_on="year_month", right_on="budget_month", how="left")
    monthly_df["prev_net_spend"] = monthly_df["net_spend_inr"].shift(1)
    monthly_df["mom_growth_pct"] = np.where(
        monthly_df["prev_net_spend"] > 0,
        ((monthly_df["net_spend_inr"] - monthly_df["prev_net_spend"]) / monthly_df["prev_net_spend"]) * 100.0,
        np.nan,
    )
    monthly_df.to_csv(REPORTS_DIR / "monthly_reconciliation.csv", index=False)

    # Core scalar metrics
    total_gross = float(completed_exp["amount_inr"].sum())
    total_refund = float(refunds["amount_inr"].sum())
    net_spend = float(settled["signed_amount_inr"].sum())
    reconciliation_diff = round((total_gross - total_refund) - net_spend, 4)

    # Category shares
    cat_net = (
        settled.groupby(["category_name", "expense_type"], as_index=False)
        .agg(net_spend_inr=("signed_amount_inr", "sum"))
        .sort_values("net_spend_inr", ascending=False)
    )
    top_cat_row = cat_net.iloc[0]
    disc_spend = float(cat_net.loc[cat_net["expense_type"] == "Discretionary", "net_spend_inr"].sum())
    ess_spend = float(cat_net.loc[cat_net["expense_type"] == "Essential", "net_spend_inr"].sum())

    # Month-end & cross-month boundary test cases
    month_end_txns = int((txns_enr["is_month_end"] == "Y").sum())
    settled_with_posted = settled[settled["posted_date"].notna()].copy()
    cross_month_txns = int(
        (
            settled_with_posted["posted_date"].str.slice(0, 7)
            != settled_with_posted["transaction_date"].str.slice(0, 7)
        ).sum()
    )

    # Generate 6 core charts + 1 stretch chart
    generate_charts(settled, completed_exp, rec_df, monthly_df, dim_merchants, dim_accounts)
    stretch_metrics = run_stretch_classifier(rec_df, settled, dim_accounts)

    # Segment summary
    seg_summary = (
        settled.groupby("user_segment", as_index=False)
        .agg(
            settled_txns=("transaction_id", "count"),
            net_spend_inr=("signed_amount_inr", "sum"),
            avg_txn_inr=("amount_inr", "mean"),
        )
        .merge(
            active_rec.groupby("user_segment", as_index=False).agg(
                active_budgets=("budget_id", "count"),
                breaches=("is_budget_breach", "sum"),
            ),
            on="user_segment",
            how="left",
        )
    )
    seg_summary["breach_rate_pct"] = (seg_summary["breaches"] / seg_summary["active_budgets"]) * 100.0

    # Channel summary
    chan_summary = (
        completed_exp.merge(dim_accounts[["account_id", "payment_channel"]], on="account_id", how="left")
        .groupby("payment_channel", as_index=False)
        .agg(
            completed_txns=("transaction_id", "count"),
            gross_spend_inr=("amount_inr", "sum"),
            avg_ticket_inr=("amount_inr", "mean"),
        )
        .sort_values("gross_spend_inr", ascending=False)
    )

    # Assemble KPIs JSON
    kpis = {
        "metadata": {
            "project": "Personal Expense Tracker and Budget Dashboard",
            "data_source": "Synthetic relational dataset (seed=42, 2024-01 to 2025-12)",
            "currency": "INR",
            "reconciliation_diff_inr": reconciliation_diff,
        },
        "core_kpis": {
            "total_clean_transactions": int(len(txns_enr)),
            "total_settled_transactions": int(len(settled)),
            "total_completed_expenses": int(len(completed_exp)),
            "total_refund_transactions": int(len(refunds)),
            "total_pending_cancelled_transactions": int(len(unsettled)),
            "total_gross_expense_inr": round(total_gross, 2),
            "total_refund_amount_inr": round(total_refund, 2),
            "net_spend_inr": round(net_spend, 2),
            "avg_expense_inr": round(float(completed_exp["amount_inr"].mean()), 2),
            "median_expense_inr": round(float(completed_exp["amount_inr"].median()), 2),
            "refund_rate_pct": safe_div(len(refunds), len(settled), 100.0),
            "discretionary_spend_share_pct": safe_div(disc_spend, net_spend, 100.0),
            "essential_spend_share_pct": safe_div(ess_spend, net_spend, 100.0),
            "top_category_name": str(top_cat_row["category_name"]),
            "top_category_net_spend_inr": round(float(top_cat_row["net_spend_inr"]), 2),
            "top_category_share_pct": safe_div(float(top_cat_row["net_spend_inr"]), net_spend, 100.0),
            "total_budget_allocated_all_rows_inr": round(float(rec_df["budget_limit_inr"].sum()), 2),
            "active_budget_allocated_inr": round(float(active_rec["budget_limit_inr"].sum()), 2),
            "overall_budget_utilization_pct": safe_div(net_spend, float(rec_df["budget_limit_inr"].sum()), 100.0),
            "active_budget_utilization_pct": safe_div(float(active_rec["net_spend_inr"].sum()), float(active_rec["budget_limit_inr"].sum()), 100.0),
            "active_budget_pairs_count": int(len(active_rec)),
            "budget_breach_count": int(active_rec["is_budget_breach"].sum()),
            "budget_breach_rate_pct": safe_div(int(active_rec["is_budget_breach"].sum()), len(active_rec), 100.0),
            "latest_month": str(monthly_df.iloc[-1]["year_month"]),
            "latest_month_net_spend_inr": round(float(monthly_df.iloc[-1]["net_spend_inr"]), 2),
            "latest_mom_growth_pct": round(float(monthly_df.iloc[-1]["mom_growth_pct"]), 2),
        },
        "test_cases_audit": {
            "originally_uncategorised_count": int((txns_enr["was_uncategorised"] == "Y").sum()),
            "resolved_uncategorised_count": int(((txns_enr["was_uncategorised"] == "Y") & (txns_enr["category_id"] != "CAT999")).sum()),
            "remaining_uncategorised_count": int((txns_enr["category_id"] == "CAT999").sum()),
            "month_end_boundary_txns": month_end_txns,
            "cross_month_settlement_txns": cross_month_txns,
        },
        "segment_breakdown": [
            {
                "user_segment": str(r["user_segment"]),
                "settled_txns": int(r["settled_txns"]),
                "net_spend_inr": round(float(r["net_spend_inr"]), 2),
                "avg_txn_inr": round(float(r["avg_txn_inr"]), 2),
                "breach_rate_pct": round(float(r["breach_rate_pct"]), 2),
            }
            for _, r in seg_summary.iterrows()
        ],
        "channel_breakdown": [
            {
                "payment_channel": str(r["payment_channel"]),
                "completed_txns": int(r["completed_txns"]),
                "gross_spend_inr": round(float(r["gross_spend_inr"]), 2),
                "avg_ticket_inr": round(float(r["avg_ticket_inr"]), 2),
            }
            for _, r in chan_summary.iterrows()
        ],
        "monthly_trend": [
            {
                "year_month": str(r["year_month"]),
                "net_spend_inr": round(float(r["net_spend_inr"]), 2),
                "total_budget_inr": round(float(r["total_budget_inr"]), 2),
                "mom_growth_pct": None if pd.isna(r["mom_growth_pct"]) else round(float(r["mom_growth_pct"]), 2),
            }
            for _, r in monthly_df.iterrows()
        ],
        "stretch_classifier": stretch_metrics,
    }

    with open(REPORTS_DIR / "kpis.json", "w", encoding="utf-8") as f:
        json.dump(kpis, f, indent=2)

    print("Analysis & visualization complete!")
    print(f"  Net Spend (INR):      {net_spend:,.2f} (reconciliation diff: {reconciliation_diff})")
    print(f"  Active Breach Rate:   {kpis['core_kpis']['budget_breach_rate_pct']}% ({kpis['core_kpis']['budget_breach_count']:,}/{kpis['core_kpis']['active_budget_pairs_count']:,})")
    print(f"  Top Category:         {kpis['core_kpis']['top_category_name']} ({kpis['core_kpis']['top_category_share_pct']}%)")
    print(f"  Stretch RF F1 / AUC:  {stretch_metrics['f1_breach']} / {stretch_metrics['roc_auc']}")
    print(f"  Saved KPIs to {REPORTS_DIR / 'kpis.json'} and 7 charts to {CHARTS_DIR}")


if __name__ == "__main__":
    main()
