"""
Personal Expense Tracker & Budget Dashboard — Interactive Streamlit Web App.

Reads cleaned star-schema CSVs from data/clean/ via relative paths, provides
multi-page navigation, dynamic sidebar filters, live KPI cards, Plotly visuals,
data-driven computed insights, empty-filter protection, and CSV export.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

# ==============================================================================
# PAGE CONFIG & RELATIVE PATHS
# ==============================================================================
st.set_page_config(
    page_title="Personal Expense Tracker & Budget Dashboard",
    page_icon="💳",
    layout="wide",
    initial_sidebar_state="expanded",
)

BASE_DIR = Path(__file__).resolve().parent.parent
CLEAN_DIR = BASE_DIR / "data" / "clean"


def safe_div(num: float, den: float, scale: float = 1.0) -> float | None:
    """Zero-division guard returning None when denominator <= 0."""
    if den is None or pd.isna(den) or den <= 0:
        return None
    return float(num / den) * scale


def format_inr(val: float | None) -> str:
    """Format numeric INR values cleanly with commas."""
    if val is None or pd.isna(val):
        return "N/A"
    return f"₹{val:,.0f}"


@st.cache_data
def load_clean_data() -> dict[str, pd.DataFrame]:
    """Load all 7 cleaned CSV tables from data/clean/ using relative paths."""
    tables = {
        "dim_date": pd.read_csv(CLEAN_DIR / "dim_date.csv"),
        "dim_categories": pd.read_csv(CLEAN_DIR / "dim_categories.csv"),
        "dim_users": pd.read_csv(CLEAN_DIR / "dim_users.csv"),
        "dim_accounts": pd.read_csv(CLEAN_DIR / "dim_accounts.csv"),
        "dim_merchants": pd.read_csv(CLEAN_DIR / "dim_merchants.csv"),
        "fact_budgets": pd.read_csv(CLEAN_DIR / "fact_budgets.csv"),
        "fact_transactions": pd.read_csv(CLEAN_DIR / "fact_transactions.csv"),
    }
    tables["fact_transactions"]["transaction_date_dt"] = pd.to_datetime(
        tables["fact_transactions"]["transaction_date"]
    )
    tables["fact_transactions"]["year_month"] = (
        tables["fact_transactions"]["transaction_date"].str.slice(0, 7)
    )
    return tables


def build_enriched_transactions(tables: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Join fact_transactions with dimension attributes for slicing."""
    txns = (
        tables["fact_transactions"]
        .merge(
            tables["dim_categories"][
                ["category_id", "category_name", "sub_category", "expense_type", "is_fixed_cost"]
            ],
            on="category_id",
            how="left",
        )
        .merge(
            tables["dim_users"][
                ["user_id", "user_segment", "age_group", "city", "city_tier", "income_bracket"]
            ],
            on="user_id",
            how="left",
        )
        .merge(
            tables["dim_accounts"][["account_id", "payment_channel", "bank_or_provider"]],
            on="account_id",
            how="left",
        )
        .merge(
            tables["dim_merchants"][["merchant_id", "merchant_name", "merchant_type"]],
            on="merchant_id",
            how="left",
        )
        .merge(
            tables["dim_date"][["date_key", "is_month_end", "is_weekend", "season"]],
            left_on="transaction_date_key",
            right_on="date_key",
            how="left",
        )
    )
    return txns


def build_filtered_budget_reconciliation(
    filtered_settled: pd.DataFrame,
    fact_budgets: pd.DataFrame,
    dim_users: pd.DataFrame,
    dim_categories: pd.DataFrame,
    selected_months: list[str],
    selected_segments: list[str],
    selected_tiers: list[str],
    selected_categories: list[str],
) -> pd.DataFrame:
    """Compute filtered monthly budget utilization & breach status dynamically."""
    bdg = (
        fact_budgets.merge(
            dim_users[["user_id", "user_segment", "city_tier"]],
            on="user_id",
            how="left",
        )
        .merge(
            dim_categories[["category_id", "category_name", "sub_category", "expense_type"]],
            on="category_id",
            how="left",
        )
    )
    bdg = bdg[
        bdg["budget_month"].isin(selected_months)
        & bdg["user_segment"].isin(selected_segments)
        & bdg["city_tier"].isin(selected_tiers)
        & bdg["category_name"].isin(selected_categories)
    ].copy()

    if bdg.empty:
        return bdg

    if filtered_settled.empty:
        bdg["settled_txn_count"] = 0
        bdg["net_spend_inr"] = 0.0
    else:
        spend_agg = (
            filtered_settled.groupby(["user_id", "category_id", "year_month"], as_index=False)
            .agg(
                settled_txn_count=("transaction_id", "count"),
                net_spend_inr=("signed_amount_inr", "sum"),
            )
        )
        bdg = bdg.merge(
            spend_agg,
            left_on=["user_id", "category_id", "budget_month"],
            right_on=["user_id", "category_id", "year_month"],
            how="left",
        )
        bdg["settled_txn_count"] = bdg["settled_txn_count"].fillna(0).astype(int)
        bdg["net_spend_inr"] = bdg["net_spend_inr"].fillna(0.0)

    bdg["utilization_pct"] = np.where(
        bdg["budget_limit_inr"] > 0,
        (bdg["net_spend_inr"] / bdg["budget_limit_inr"]) * 100.0,
        np.nan,
    )
    bdg["is_budget_breach"] = (bdg["net_spend_inr"] > bdg["budget_limit_inr"]).astype(int)
    return bdg


# ==============================================================================
# LOAD DATA
# ==============================================================================
tables = load_clean_data()
txns_all = build_enriched_transactions(tables)

# ==============================================================================
# SIDEBAR NAVIGATION & FILTERS
# ==============================================================================
st.sidebar.title("💳 FinPulse Analytics")
page = st.sidebar.radio(
    "Navigate Section",
    ["Overview", "Performance & Drivers", "Insights & Test Cases", "Data Explorer"],
)

st.sidebar.markdown("---")
st.sidebar.subheader("Interactive Filters")

min_dt = txns_all["transaction_date_dt"].min().date()
max_dt = txns_all["transaction_date_dt"].max().date()
date_range = st.sidebar.date_input(
    "Transaction Date Range",
    value=(min_dt, max_dt),
    min_value=min_dt,
    max_value=max_dt,
)
if isinstance(date_range, tuple) and len(date_range) == 2:
    start_dt, end_dt = pd.Timestamp(date_range[0]), pd.Timestamp(date_range[1])
else:
    start_dt, end_dt = pd.Timestamp(date_range[0]), pd.Timestamp(date_range[0])

all_categories = sorted(txns_all["category_name"].dropna().unique().tolist())
sel_categories = st.sidebar.multiselect(
    "Expense Category", options=all_categories, default=all_categories
)

all_segments = sorted(txns_all["user_segment"].dropna().unique().tolist())
sel_segments = st.sidebar.multiselect(
    "User Segment", options=all_segments, default=all_segments
)

all_tiers = sorted(txns_all["city_tier"].dropna().unique().tolist())
sel_tiers = st.sidebar.multiselect(
    "City Tier", options=all_tiers, default=all_tiers
)

all_channels = sorted(txns_all["payment_channel"].dropna().unique().tolist())
sel_channels = st.sidebar.multiselect(
    "Payment Channel", options=all_channels, default=all_channels
)

all_statuses = sorted(txns_all["transaction_status"].dropna().unique().tolist())
sel_statuses = st.sidebar.multiselect(
    "Transaction Status", options=all_statuses, default=all_statuses
)

# Apply filters
mask = (
    (txns_all["transaction_date_dt"] >= start_dt)
    & (txns_all["transaction_date_dt"] <= end_dt)
    & (txns_all["category_name"].isin(sel_categories))
    & (txns_all["user_segment"].isin(sel_segments))
    & (txns_all["city_tier"].isin(sel_tiers))
    & (txns_all["payment_channel"].isin(sel_channels))
    & (txns_all["transaction_status"].isin(sel_statuses))
)
filtered_txns = txns_all.loc[mask].copy()

# Header
st.title("Personal Expense Tracker & Budget Dashboard")
st.caption(
    "Data Source: Synthetic relational personal-finance & budget dataset (seed=42, 2024-01 to 2025-12) "
    "built for FinPulse Personal Finance Analytics. All user profiles and transactions are 100% synthetic."
)

# Empty filter guard
if filtered_txns.empty:
    st.warning(
        "No transactions match the current filter selection. Please widen your date range or select additional categories, segments, channels, or statuses."
    )
    st.stop()

# Derived filtered subsets
settled_df = filtered_txns[filtered_txns["transaction_status"].isin(["Completed", "Refunded"])].copy()
completed_exp_df = filtered_txns[
    (filtered_txns["transaction_status"] == "Completed")
    & (filtered_txns["transaction_type"] == "Expense")
].copy()
refund_df = filtered_txns[filtered_txns["transaction_status"] == "Refunded"].copy()

selected_months = sorted(
    pd.date_range(start_dt, end_dt, freq="MS").strftime("%Y-%m").unique().tolist()
    or filtered_txns["year_month"].unique().tolist()
)
# Ensure months covered by start_dt..end_dt even when start_dt > 1st of month
month_span = sorted(
    set(
        pd.period_range(start=start_dt.to_period("M"), end=end_dt.to_period("M"), freq="M")
        .astype(str)
        .tolist()
    )
)

bdg_rec = build_filtered_budget_reconciliation(
    settled_df,
    tables["fact_budgets"],
    tables["dim_users"],
    tables["dim_categories"],
    month_span,
    sel_segments,
    sel_tiers,
    sel_categories,
)
active_bdg = bdg_rec[bdg_rec["settled_txn_count"] > 0] if not bdg_rec.empty else bdg_rec

# Core KPI computations (zero-division guarded)
net_spend = float(settled_df["signed_amount_inr"].sum()) if not settled_df.empty else 0.0
gross_exp = float(completed_exp_df["amount_inr"].sum()) if not completed_exp_df.empty else 0.0
total_refunds = float(refund_df["amount_inr"].sum()) if not refund_df.empty else 0.0
avg_exp = float(completed_exp_df["amount_inr"].mean()) if not completed_exp_df.empty else None
med_exp = float(completed_exp_df["amount_inr"].median()) if not completed_exp_df.empty else None
refund_rate = safe_div(len(refund_df), len(settled_df), 100.0)

breach_cnt = int(active_bdg["is_budget_breach"].sum()) if not active_bdg.empty else 0
active_bdg_cnt = int(len(active_bdg)) if not active_bdg.empty else 0
breach_rate = safe_div(breach_cnt, active_bdg_cnt, 100.0)

active_bdg_limit = float(active_bdg["budget_limit_inr"].sum()) if not active_bdg.empty else 0.0
active_bdg_spend = float(active_bdg["net_spend_inr"].sum()) if not active_bdg.empty else 0.0
util_rate = safe_div(active_bdg_spend, active_bdg_limit, 100.0)

# ==============================================================================
# PAGE 1: OVERVIEW
# ==============================================================================
if page == "Overview":
    c1, c2, c3, c4 = st.columns(4)
    c1.metric(
        "Net Spend (INR)",
        format_inr(net_spend),
        delta=f"Gross: {format_inr(gross_exp)}",
    )
    c2.metric(
        "Budget Breach Rate",
        f"{breach_rate:.1f}%" if breach_rate is not None else "N/A",
        delta=f"{breach_cnt:,} / {active_bdg_cnt:,} active budgets",
        delta_color="inverse",
    )
    c3.metric(
        "Average Expense (Median)",
        format_inr(avg_exp),
        delta=f"Median: {format_inr(med_exp)}",
    )
    c4.metric(
        "Total Refunds",
        format_inr(total_refunds),
        delta=f"Refund Rate: {refund_rate:.2f}%" if refund_rate is not None else "Refund Rate: N/A",
    )

    st.markdown("---")
    col_left, col_right = st.columns([1.45, 1.0])

    with col_left:
        st.subheader("Monthly Net Spend vs. Allocated Budget")
        if settled_df.empty:
            st.info("No settled transactions (Completed/Refunded) in the current filter.")
        else:
            m_spend = (
                settled_df.groupby("year_month", as_index=False)
                .agg(net_spend_inr=("signed_amount_inr", "sum"))
                .sort_values("year_month")
            )
            if not bdg_rec.empty:
                m_bdg = (
                    bdg_rec.groupby("budget_month", as_index=False)
                    .agg(budget_limit_inr=("budget_limit_inr", "sum"))
                    .rename(columns={"budget_month": "year_month"})
                )
                m_plot = m_spend.merge(m_bdg, on="year_month", how="left")
            else:
                m_plot = m_spend.assign(budget_limit_inr=np.nan)

            fig_trend = go.Figure()
            fig_trend.add_trace(
                go.Scatter(
                    x=m_plot["year_month"],
                    y=m_plot["net_spend_inr"],
                    mode="lines+markers",
                    name="Net Spend (INR)",
                    line=dict(color="#1F6FEB", width=3),
                )
            )
            if m_plot["budget_limit_inr"].notna().any():
                fig_trend.add_trace(
                    go.Scatter(
                        x=m_plot["year_month"],
                        y=m_plot["budget_limit_inr"],
                        mode="lines",
                        name="Allocated Budget (INR)",
                        line=dict(color="#2CA02C", width=2, dash="dot"),
                    )
                )
            fig_trend.update_layout(
                xaxis_title="Month",
                yaxis_title="Amount (INR)",
                hovermode="x unified",
                margin=dict(l=10, r=10, t=20, b=10),
                legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
            )
            st.plotly_chart(fig_trend, use_container_width=True)

    with col_right:
        st.subheader("Category Spend Breakdown")
        if settled_df.empty:
            st.info("No settled transactions to break down by category.")
        else:
            cat_df = (
                settled_df.groupby(["category_name", "expense_type"], as_index=False)
                .agg(net_spend_inr=("signed_amount_inr", "sum"))
                .sort_values("net_spend_inr", ascending=False)
            )
            fig_pie = px.pie(
                cat_df,
                names="category_name",
                values="net_spend_inr",
                hole=0.42,
                color_discrete_sequence=px.colors.qualitative.Set2,
            )
            fig_pie.update_traces(textposition="inside", textinfo="percent+label")
            fig_pie.update_layout(
                showlegend=False,
                margin=dict(l=10, r=10, t=20, b=10),
            )
            st.plotly_chart(fig_pie, use_container_width=True)

    st.subheader("Net Spend by Category & Essentiality")
    if not settled_df.empty:
        cat_bar = (
            settled_df.groupby(["category_name", "expense_type"], as_index=False)
            .agg(
                net_spend_inr=("signed_amount_inr", "sum"),
                txn_count=("transaction_id", "count"),
            )
            .sort_values("net_spend_inr", ascending=True)
        )
        fig_bar = px.bar(
            cat_bar,
            x="net_spend_inr",
            y="category_name",
            color="expense_type",
            orientation="h",
            color_discrete_map={"Essential": "#1F6FEB", "Discretionary": "#E07A5F", "Unclassified": "#64748B"},
            labels={"net_spend_inr": "Net Spend (INR)", "category_name": "", "expense_type": "Expense Type"},
            hover_data=["txn_count"],
        )
        fig_bar.update_layout(margin=dict(l=10, r=10, t=10, b=10))
        st.plotly_chart(fig_bar, use_container_width=True)

# ==============================================================================
# PAGE 2: PERFORMANCE & DRIVERS
# ==============================================================================
elif page == "Performance & Drivers":
    col1, col2 = st.columns(2)

    with col1:
        st.subheader("Budget Breach Rate (%) by Category")
        if active_bdg.empty:
            st.info("No active budgeted category-months in the current filter.")
        else:
            cb = (
                active_bdg.groupby(["category_name", "expense_type"], as_index=False)
                .agg(
                    active_budgets=("budget_id", "count"),
                    breaches=("is_budget_breach", "sum"),
                )
            )
            cb["breach_rate_pct"] = (cb["breaches"] / cb["active_budgets"]) * 100.0
            cb = cb.sort_values("breach_rate_pct", ascending=True)
            fig_cb = px.bar(
                cb,
                x="breach_rate_pct",
                y="category_name",
                color="expense_type",
                orientation="h",
                color_discrete_map={"Essential": "#1F6FEB", "Discretionary": "#E07A5F"},
                labels={"breach_rate_pct": "Breach Rate (%)", "category_name": ""},
                hover_data=["breaches", "active_budgets"],
            )
            st.plotly_chart(fig_cb, use_container_width=True)

    with col2:
        st.subheader("Segment Comparison: Spend vs. Breach Rate")
        if settled_df.empty or active_bdg.empty:
            st.info("Insufficient segment or budget data in current filter.")
        else:
            seg_spend = (
                settled_df.groupby("user_segment", as_index=False)
                .agg(net_spend_inr=("signed_amount_inr", "sum"))
            )
            seg_bdg = (
                active_bdg.groupby("user_segment", as_index=False)
                .agg(
                    active_budgets=("budget_id", "count"),
                    breaches=("is_budget_breach", "sum"),
                )
            )
            seg_bdg["breach_rate_pct"] = (seg_bdg["breaches"] / seg_bdg["active_budgets"]) * 100.0
            seg_df = seg_spend.merge(seg_bdg, on="user_segment", how="outer").fillna(0)

            fig_seg = go.Figure()
            fig_seg.add_trace(
                go.Bar(
                    x=seg_df["user_segment"],
                    y=seg_df["net_spend_inr"],
                    name="Net Spend (INR)",
                    marker_color="#1F6FEB",
                    yaxis="y",
                )
            )
            fig_seg.add_trace(
                go.Scatter(
                    x=seg_df["user_segment"],
                    y=seg_df["breach_rate_pct"],
                    name="Breach Rate (%)",
                    mode="lines+markers",
                    marker=dict(color="#E07A5F", size=10),
                    yaxis="y2",
                )
            )
            fig_seg.update_layout(
                yaxis=dict(title="Net Spend (INR)"),
                yaxis2=dict(title="Breach Rate (%)", overlaying="y", side="right"),
                legend=dict(orientation="h", y=1.12),
            )
            st.plotly_chart(fig_seg, use_container_width=True)

    col3, col4 = st.columns(2)

    with col3:
        st.subheader("Payment Channel Friction (Mean Ticket vs. Volume)")
        if completed_exp_df.empty:
            st.info("No completed expense rows in current filter.")
        else:
            ch_df = (
                completed_exp_df.groupby("payment_channel", as_index=False)
                .agg(
                    avg_ticket_inr=("amount_inr", "mean"),
                    txn_count=("transaction_id", "count"),
                    gross_spend_inr=("amount_inr", "sum"),
                )
                .sort_values("avg_ticket_inr", ascending=False)
            )
            fig_ch = px.bar(
                ch_df,
                x="payment_channel",
                y="avg_ticket_inr",
                color="payment_channel",
                text_auto=".0f",
                labels={"avg_ticket_inr": "Mean Ticket (INR)", "payment_channel": "Payment Channel"},
                hover_data=["txn_count", "gross_spend_inr"],
            )
            fig_ch.update_layout(showlegend=False)
            st.plotly_chart(fig_ch, use_container_width=True)

    with col4:
        st.subheader("Top 10 Merchants by Net Spend")
        if settled_df.empty:
            st.info("No settled transactions in current filter.")
        else:
            mch_df = (
                settled_df[settled_df["merchant_id"] != "MCH000"]
                .groupby("merchant_name", as_index=False)
                .agg(net_spend_inr=("signed_amount_inr", "sum"), txns=("transaction_id", "count"))
                .sort_values("net_spend_inr", ascending=False)
                .head(10)
                .sort_values("net_spend_inr", ascending=True)
            )
            fig_mch = px.bar(
                mch_df,
                x="net_spend_inr",
                y="merchant_name",
                orientation="h",
                color_discrete_sequence=["#2CA02C"],
                labels={"net_spend_inr": "Net Spend (INR)", "merchant_name": ""},
                hover_data=["txns"],
            )
            st.plotly_chart(fig_mch, use_container_width=True)

# ==============================================================================
# PAGE 3: INSIGHTS & TEST CASES (Dynamic Computed Insights!)
# ==============================================================================
elif page == "Insights & Test Cases":
    st.subheader("Dynamically Computed Insights (Updates with Sidebar Filters)")

    disc_spend = float(
        settled_df.loc[settled_df["expense_type"] == "Discretionary", "signed_amount_inr"].sum()
    ) if not settled_df.empty else 0.0
    disc_share = safe_div(disc_spend, net_spend, 100.0)

    top_cat_name = "N/A"
    top_cat_share = None
    if not settled_df.empty:
        c_grp = settled_df.groupby("category_name", as_index=False)["signed_amount_inr"].sum()
        if not c_grp.empty:
            top_row = c_grp.sort_values("signed_amount_inr", ascending=False).iloc[0]
            top_cat_name = str(top_row["category_name"])
            top_cat_share = safe_div(float(top_row["signed_amount_inr"]), net_spend, 100.0)

    top_breach_seg = "N/A"
    top_breach_val = None
    if not active_bdg.empty:
        s_grp = active_bdg.groupby("user_segment", as_index=False).agg(
            n=("budget_id", "count"), b=("is_budget_breach", "sum")
        )
        s_grp["rate"] = (s_grp["b"] / s_grp["n"]) * 100.0
        s_top = s_grp.sort_values("rate", ascending=False).iloc[0]
        top_breach_seg = str(s_top["user_segment"])
        top_breach_val = float(s_top["rate"])

    wk_avg = float(completed_exp_df.loc[completed_exp_df["is_weekend"] == "Y", "amount_inr"].mean()) if not completed_exp_df[completed_exp_df["is_weekend"] == "Y"].empty else None
    wd_avg = float(completed_exp_df.loc[completed_exp_df["is_weekend"] == "N", "amount_inr"].mean()) if not completed_exp_df[completed_exp_df["is_weekend"] == "N"].empty else None

    uncat_audit = int((filtered_txns["was_uncategorised"] == "Y").sum())
    month_end_cnt = int((filtered_txns["is_month_end"] == "Y").sum())
    cross_month_cnt = int(
        (
            filtered_txns["posted_date"].notna()
            & (filtered_txns["posted_date"].str.slice(0, 7) != filtered_txns["year_month"])
        ).sum()
    )
    pending_cancelled_cnt = int(
        filtered_txns["transaction_status"].isin(["Pending", "Cancelled"]).sum()
    )

    st.markdown(
        f"""
- **Net Spend & Refund Reconciliation:** Across **{len(filtered_txns):,}** filtered transactions (**{len(settled_df):,}** settled), total gross expenses are **{format_inr(gross_exp)}**, offset by **{format_inr(total_refunds)}** in merchant refunds ({len(refund_df):,} entries), yielding exact reconciled net spend of **{format_inr(net_spend)}**.
- **Top Spending Category & Discretionary Split:** **{top_cat_name}** leads net spend at **{f"{top_cat_share:.1f}%" if top_cat_share is not None else "N/A"}** of total outflow. Discretionary categories account for **{f"{disc_share:.1f}%" if disc_share is not None else "N/A"}** of net spend.
- **Budget Discipline:** Overall active budget utilization is **{f"{util_rate:.1f}%" if util_rate is not None else "N/A"}**, with **{breach_cnt:,}** breaches out of **{active_bdg_cnt:,}** active user-category-months (**{f"{breach_rate:.1f}%" if breach_rate is not None else "N/A"}** breach rate). The highest-breach user segment in this selection is **{top_breach_seg}** (**{f"{top_breach_val:.1f}%" if top_breach_val is not None else "N/A"}**).
- **Weekend vs. Weekday Ticket Behavior:** Mean completed expense on weekends is **{format_inr(wk_avg)}** vs. **{format_inr(wd_avg)}** on weekdays.
        """
    )

    st.markdown("---")
    st.subheader("Key Domain Test Cases Verification (Filtered Scope)")
    t1, t2, t3, t4 = st.columns(4)
    t1.metric("Originally Uncategorised (Resolved)", f"{uncat_audit:,}")
    t2.metric("Refund Entries Netted", f"{len(refund_df):,}")
    t3.metric("Month-End Boundary Txns", f"{month_end_cnt:,}")
    t4.metric("Cross-Month Posted / Unsettled", f"{cross_month_cnt:,} / {pending_cancelled_cnt:,}")

    if not settled_df.empty:
        fig_dist = px.box(
            settled_df,
            x="transaction_type",
            y="amount_inr",
            color="transaction_type",
            points=False,
            color_discrete_map={"Expense": "#1F6FEB", "Refund": "#2CA02C"},
            labels={"transaction_type": "Transaction Type", "amount_inr": "Amount (INR)"},
            title="Expense vs. Refund Amount Distribution (Outliers Hidden)",
        )
        fig_dist.update_yaxes(range=[0, settled_df["amount_inr"].quantile(0.95)])
        st.plotly_chart(fig_dist, use_container_width=True)

# ==============================================================================
# PAGE 4: DATA EXPLORER
# ==============================================================================
elif page == "Data Explorer":
    st.subheader(f"Filtered Transactions Table ({len(filtered_txns):,} rows)")
    display_cols = [
        "transaction_id",
        "transaction_date",
        "posted_date",
        "user_id",
        "user_segment",
        "city_tier",
        "category_name",
        "sub_category",
        "merchant_name",
        "payment_channel",
        "transaction_type",
        "transaction_status",
        "amount_inr",
        "signed_amount_inr",
        "categorisation_source",
        "was_uncategorised",
    ]
    st.dataframe(filtered_txns[display_cols].head(500), use_container_width=True)
    csv_bytes = filtered_txns[display_cols].to_csv(index=False).encode("utf-8")
    st.download_button(
        label="Download Filtered Transactions CSV",
        data=csv_bytes,
        file_name="filtered_personal_expenses.csv",
        mime="text/csv",
    )
