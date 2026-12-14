"""
Synthetic Relational Data Generator for Personal Expense Tracker & Budget Dashboard.

Generates 7 interconnected CSVs in data/raw/ with fixed random seed (42),
24 months of realistic spending drivers and seasonality, key domain test cases
(uncategorised expenses, refund entries, month-end boundary dates), and
controlled data-quality defects logged to reports/injected_issues_manifest.csv.
"""

from __future__ import annotations

import os
import random
from datetime import date, datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

# ==============================================================================
# CONFIGURATION (Fixed seed, row counts, and date range)
# ==============================================================================
RANDOM_SEED = 42
START_DATE = date(2024, 1, 1)
END_DATE = date(2025, 12, 31)
N_USERS = 120
N_BASE_TRANSACTIONS = 36000

BASE_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = BASE_DIR / "data" / "raw"
REPORTS_DIR = BASE_DIR / "reports"


def set_seeds(seed: int = RANDOM_SEED) -> np.random.Generator:
    """Fix Python and NumPy random seeds for 100% reproducibility."""
    random.seed(seed)
    np.random.seed(seed)
    return np.random.default_rng(seed)


def get_season(month_num: int) -> str:
    """Map calendar month to Indian consumer spending season."""
    if month_num in (12, 1, 2):
        return "Winter"
    if month_num in (3, 4, 5):
        return "Summer"
    if month_num in (6, 7, 8, 9):
        return "Monsoon"
    return "Festive"


def build_dim_date(start: date, end: date) -> pd.DataFrame:
    """Build complete calendar dimension covering start..end inclusive."""
    rows = []
    curr = start
    while curr <= end:
        next_day = curr + timedelta(days=1)
        is_month_end = "Y" if next_day.month != curr.month else "N"
        is_weekend = "Y" if curr.weekday() >= 5 else "N"
        quarter = (curr.month - 1) // 3 + 1
        rows.append(
            {
                "date_key": int(curr.strftime("%Y%m%d")),
                "full_date": curr.strftime("%Y-%m-%d"),
                "year": curr.year,
                "quarter": quarter,
                "quarter_label": f"Q{quarter}-{curr.year}",
                "month_num": curr.month,
                "month_name": curr.strftime("%b"),
                "year_month": curr.strftime("%Y-%m"),
                "day_of_month": curr.day,
                "day_of_week": curr.weekday() + 1,  # 1=Mon .. 7=Sun
                "day_name": curr.strftime("%A"),
                "is_weekend": is_weekend,
                "is_month_end": is_month_end,
                "season": get_season(curr.month),
            }
        )
        curr = next_day
    return pd.DataFrame(rows)


def build_dim_categories() -> pd.DataFrame:
    """Build 22 sub-categories across 11 categories including Uncategorised."""
    cat_specs = [
        ("CAT001", "Housing & Rent", "Monthly Rent", "Essential", "Y"),
        ("CAT002", "Housing & Rent", "Home Maintenance", "Essential", "N"),
        ("CAT003", "Groceries", "Supermarket & Kirana", "Essential", "N"),
        ("CAT004", "Groceries", "Fresh Produce & Dairy", "Essential", "N"),
        ("CAT005", "Dining & Food Delivery", "Food Delivery Apps", "Discretionary", "N"),
        ("CAT006", "Dining & Food Delivery", "Restaurants & Cafes", "Discretionary", "N"),
        ("CAT007", "Transport & Fuel", "Cab & Metro Transit", "Essential", "N"),
        ("CAT008", "Transport & Fuel", "Fuel & Vehicle Care", "Essential", "N"),
        ("CAT009", "Utilities & Bills", "Electricity & Water", "Essential", "Y"),
        ("CAT010", "Utilities & Bills", "Internet & Mobile", "Essential", "Y"),
        ("CAT011", "Shopping & Lifestyle", "Apparel & Footwear", "Discretionary", "N"),
        ("CAT012", "Shopping & Lifestyle", "Electronics & Gadgets", "Discretionary", "N"),
        ("CAT013", "Shopping & Lifestyle", "Personal Care", "Discretionary", "N"),
        ("CAT014", "Healthcare", "Pharmacy & Medicines", "Essential", "N"),
        ("CAT015", "Healthcare", "Doctor & Diagnostics", "Essential", "N"),
        ("CAT016", "Entertainment & Subscriptions", "OTT & Music Streaming", "Discretionary", "Y"),
        ("CAT017", "Entertainment & Subscriptions", "Movies & Events", "Discretionary", "N"),
        ("CAT018", "Education & Upskilling", "Online Courses & Books", "Essential", "N"),
        ("CAT019", "Education & Upskilling", "Tuition & Exam Fees", "Essential", "Y"),
        ("CAT020", "Travel", "Flights & Rail", "Discretionary", "N"),
        ("CAT021", "Travel", "Hotels & Stays", "Discretionary", "N"),
        ("CAT999", "Uncategorised", "Pending Classification", "Unclassified", "N"),
    ]
    return pd.DataFrame(
        cat_specs,
        columns=[
            "category_id",
            "category_name",
            "sub_category",
            "expense_type",
            "is_fixed_cost",
        ],
    )


def build_dim_users(rng: np.random.Generator, n_users: int) -> pd.DataFrame:
    """Generate synthetic user profiles across 4 segments and 3 city tiers."""
    segments = ["Student", "Early Career", "Mid-Career Professional", "Freelancer"]
    seg_probs = [0.20, 0.35, 0.30, 0.15]

    cities = [
        ("Mumbai", "Tier 1"),
        ("Bengaluru", "Tier 1"),
        ("Delhi NCR", "Tier 1"),
        ("Hyderabad", "Tier 1"),
        ("Pune", "Tier 2"),
        ("Jaipur", "Tier 2"),
        ("Ahmedabad", "Tier 2"),
        ("Kochi", "Tier 2"),
        ("Indore", "Tier 3"),
        ("Lucknow", "Tier 3"),
        ("Coimbatore", "Tier 3"),
    ]

    income_ranges = {
        "Student": (12000, 26000),
        "Early Career": (36000, 78000),
        "Mid-Career Professional": (88000, 210000),
        "Freelancer": (45000, 145000),
    }
    age_groups_by_seg = {
        "Student": ["18-24"],
        "Early Career": ["18-24", "25-34"],
        "Mid-Career Professional": ["25-34", "35-44", "45-54"],
        "Freelancer": ["25-34", "35-44"],
    }

    rows = []
    for idx in range(1, n_users + 1):
        seg = rng.choice(segments, p=seg_probs)
        city, tier = cities[rng.integers(0, len(cities))]
        low_inc, high_inc = income_ranges[seg]
        tier_inc_adj = {"Tier 1": 1.15, "Tier 2": 1.00, "Tier 3": 0.85}[tier]
        monthly_income = round(
            float(rng.uniform(low_inc, high_inc) * tier_inc_adj), -2
        )

        if monthly_income < 35000:
            bracket = "< 35K"
        elif monthly_income < 75000:
            bracket = "35K - 75K"
        elif monthly_income < 130000:
            bracket = "75K - 130K"
        else:
            bracket = "130K+"

        age_grp = rng.choice(age_groups_by_seg[seg])
        savings_goal = int(rng.choice([15, 20, 25, 30, 35]))
        onboard_days = int(rng.integers(0, 365))
        onboard_date = (date(2023, 1, 1) + timedelta(days=onboard_days)).strftime(
            "%Y-%m-%d"
        )

        rows.append(
            {
                "user_id": f"USR{idx:03d}",
                "user_segment": seg,
                "age_group": age_grp,
                "city": city,
                "city_tier": tier,
                "monthly_income_inr": monthly_income,
                "income_bracket": bracket,
                "savings_goal_pct": savings_goal,
                "onboarding_date": onboard_date,
            }
        )
    return pd.DataFrame(rows)


def build_dim_accounts(
    rng: np.random.Generator, dim_users: pd.DataFrame
) -> pd.DataFrame:
    """Create 2 to 3 payment accounts per user across UPI, Card, Bank, and Cash."""
    banks_upi = ["PhonePe / HDFC", "Google Pay / ICICI", "Paytm / Axis", "BHIM / SBI"]
    banks_card = ["HDFC Bank", "ICICI Bank", "SBI Card", "Axis Bank", "Kotak Mahindra"]
    banks_savings = ["HDFC Savings", "SBI Savings", "ICICI Savings", "Axis Savings"]

    rows = []
    acc_counter = 1
    for _, u in dim_users.iterrows():
        # Every user gets a UPI wallet and a Savings/Debit account
        specs = [
            ("UPI Wallet", rng.choice(banks_upi), "Digital UPI"),
            ("Debit Card", rng.choice(banks_card), "Card"),
        ]
        # Most Early/Mid/Freelancer users also hold a Credit Card or Cash wallet
        if u["user_segment"] != "Student" or rng.random() < 0.30:
            specs.append(("Credit Card", rng.choice(banks_card), "Card"))
        if rng.random() < 0.55:
            specs.append(("Cash", "Cash Wallet", "Cash"))
        else:
            specs.append(("Savings Bank", rng.choice(banks_savings), "NetBanking"))

        for acc_type, bank, channel in specs:
            is_active = "Y" if rng.random() < 0.94 else "N"
            rows.append(
                {
                    "account_id": f"ACC{acc_counter:04d}",
                    "user_id": u["user_id"],
                    "account_type": acc_type,
                    "bank_or_provider": bank,
                    "payment_channel": channel,
                    "is_active": is_active,
                }
            )
            acc_counter += 1
    return pd.DataFrame(rows)


def build_dim_merchants() -> pd.DataFrame:
    """Create realistic Indian & global consumer merchants mapped to categories."""
    merchant_specs = [
        # Housing & Rent
        ("UrbanNest Rentals", "CAT001", "Utility Provider", "Tier 1-2"),
        ("NoBroker Pay", "CAT001", "Online", "All Tiers"),
        ("MyGate Society Maintenance", "CAT002", "Utility Provider", "Tier 1-2"),
        ("Urban Company Home", "CAT002", "Online", "Tier 1-2"),
        # Groceries
        ("Blinkit", "CAT003", "Online", "Tier 1-2"),
        ("BigBasket", "CAT003", "Online", "Tier 1-2"),
        ("DMart Ready", "CAT003", "Offline Retail", "All Tiers"),
        ("Reliance Smart", "CAT003", "Offline Retail", "All Tiers"),
        ("Local Kirana Mart", "CAT003", "Offline Retail", "All Tiers"),
        ("Country Delight", "CAT004", "Subscription", "Tier 1-2"),
        ("Zepto Fresh", "CAT004", "Online", "Tier 1-2"),
        ("Mother Dairy Booth", "CAT004", "Offline Retail", "All Tiers"),
        # Dining & Food Delivery
        ("Swiggy", "CAT005", "Online", "All Tiers"),
        ("Zomato", "CAT005", "Online", "All Tiers"),
        ("EatClub", "CAT005", "Online", "Tier 1-2"),
        ("Starbucks India", "CAT006", "Offline Retail", "Tier 1-2"),
        ("Third Wave Coffee", "CAT006", "Offline Retail", "Tier 1-2"),
        ("Barbeque Nation", "CAT006", "Offline Retail", "All Tiers"),
        ("Local Udupi Cafe", "CAT006", "Offline Retail", "All Tiers"),
        # Transport & Fuel
        ("Uber India", "CAT007", "Online", "All Tiers"),
        ("Ola Cabs", "CAT007", "Online", "All Tiers"),
        ("Rapido Bike", "CAT007", "Online", "All Tiers"),
        ("Metro Rail Card", "CAT007", "Offline Retail", "Tier 1-2"),
        ("IndianOil Fuel", "CAT008", "Offline Retail", "All Tiers"),
        ("HPCL Petrol Pump", "CAT008", "Offline Retail", "All Tiers"),
        ("Shell Fuel Station", "CAT008", "Offline Retail", "Tier 1-2"),
        # Utilities & Bills
        ("BESCOM / State Power", "CAT009", "Utility Provider", "All Tiers"),
        ("Tata Power", "CAT009", "Utility Provider", "Tier 1-2"),
        ("Mahanagar Gas", "CAT009", "Utility Provider", "All Tiers"),
        ("JioFiber Broadband", "CAT010", "Subscription", "All Tiers"),
        ("Airtel Postpaid", "CAT010", "Subscription", "All Tiers"),
        ("ACT Fibernet", "CAT010", "Subscription", "Tier 1-2"),
        # Shopping & Lifestyle
        ("Myntra", "CAT011", "Online", "All Tiers"),
        ("Ajio", "CAT011", "Online", "All Tiers"),
        ("Zudio Retail", "CAT011", "Offline Retail", "All Tiers"),
        ("Westside", "CAT011", "Offline Retail", "All Tiers"),
        ("Amazon India", "CAT012", "Online", "All Tiers"),
        ("Flipkart", "CAT012", "Online", "All Tiers"),
        ("Croma Electronics", "CAT012", "Offline Retail", "Tier 1-2"),
        ("Nykaa", "CAT013", "Online", "All Tiers"),
        ("Mamaearth Store", "CAT013", "Online", "All Tiers"),
        # Healthcare
        ("Apollo Pharmacy", "CAT014", "Offline Retail", "All Tiers"),
        ("PharmEasy", "CAT014", "Online", "All Tiers"),
        ("Tata 1mg", "CAT014", "Online", "All Tiers"),
        ("Practo Clinic", "CAT015", "Online", "Tier 1-2"),
        ("Dr Lal PathLabs", "CAT015", "Offline Retail", "All Tiers"),
        ("Manipal Diagnostics", "CAT015", "Offline Retail", "Tier 1-2"),
        # Entertainment & Subscriptions
        ("Netflix India", "CAT016", "Subscription", "All Tiers"),
        ("Spotify India", "CAT016", "Subscription", "All Tiers"),
        ("Amazon Prime", "CAT016", "Subscription", "All Tiers"),
        ("Disney+ Hotstar", "CAT016", "Subscription", "All Tiers"),
        ("BookMyShow", "CAT017", "Online", "All Tiers"),
        ("PVR Inox", "CAT017", "Offline Retail", "All Tiers"),
        # Education & Upskilling
        ("Coursera", "CAT018", "Online", "All Tiers"),
        ("Udemy", "CAT018", "Online", "All Tiers"),
        ("Crossword Bookstore", "CAT018", "Offline Retail", "All Tiers"),
        ("University / Exam Portal", "CAT019", "Utility Provider", "All Tiers"),
        ("NPTEL Certification", "CAT019", "Online", "All Tiers"),
        # Travel
        ("IndiGo Airlines", "CAT020", "Online", "All Tiers"),
        ("IRCTC Rail", "CAT020", "Online", "All Tiers"),
        ("RedBus", "CAT020", "Online", "All Tiers"),
        ("MakeMyTrip Hotels", "CAT021", "Online", "All Tiers"),
        ("Airbnb India", "CAT021", "Online", "Tier 1-2"),
        ("Treebo Hotels", "CAT021", "Offline Retail", "All Tiers"),
        # P2P / Unclear merchants
        ("UPI P2P Transfer", "CAT999", "P2P / Unverified", "All Tiers"),
        ("Merchant QR Pay", "CAT999", "P2P / Unverified", "All Tiers"),
    ]
    rows = []
    for i, (name, cat_id, mtype, avail) in enumerate(merchant_specs, start=1):
        rows.append(
            {
                "merchant_id": f"MCH{i:03d}",
                "merchant_name": name,
                "default_category_id": cat_id,
                "merchant_type": mtype,
                "city_tier_availability": avail,
            }
        )
    return pd.DataFrame(rows)


def build_fact_budgets(
    rng: np.random.Generator,
    dim_users: pd.DataFrame,
    dim_categories: pd.DataFrame,
    dim_date: pd.DataFrame,
) -> pd.DataFrame:
    """
    Generate monthly budgets at (user_id, category_id, budget_month) grain.
    Aggregates budgets at the major category level (representative primary sub-category
    or budgeted sub-category) across 24 months.
    """
    # Choose one representative category_id per parent category for budget allocation
    # Wait: linking transactions by category_id means budgets at category_id level
    # must align with transactions, OR let's assign budgets to the 10 primary categories
    # using their primary sub-categories or all active sub-categories?
    # Better: assign monthly budgets for a curated set of sub-categories per user,
    # OR assign budgets to all 21 non-uncategorised sub-categories? No, 120 * 21 * 24 = 60k.
    # Better yet: assign budgets to 10 main category representative IDs or let's pick
    # 10 core sub-categories per user! Wait: if a user spends on CAT003 and CAT004 (both Groceries),
    # in SQL/Power BI if budget is at category_name level or sub-category level, let's be exact:
    # Let's make FACT_MONTHLY_BUDGETS store budgets for each active category_id that the user uses!
    # Specifically, assign 10 primary sub-categories per user (1 per major category) OR
    # map each user to ~11 sub-categories so every transaction's category_id has a matching budget row!
    # Yes! If each transaction uses one of the user's budgeted sub-categories (or occasional unbudgeted),
    # then (user_id, category_id, year_month) joins cleanly 1-to-1!
    # Even cleaner: let's define 11 major categories, and in fact_budgets assign 1 row per
    # (user_id, category_id, budget_month) for the primary category_ids used by that user.
    months_df = (
        dim_date[dim_date["day_of_month"] == 1][["year_month", "date_key"]]
        .drop_duplicates()
        .sort_values("year_month")
    )

    # Monthly budget calibrated to expected monthly spend per category_id
    # (~12.5 txns/user/month across 12 budgeted categories)
    base_budget_amt = {
        "CAT001": 15500.0,  # Monthly Rent
        "CAT003": 4200.0,   # Supermarket & Kirana
        "CAT005": 1600.0,   # Food Delivery Apps
        "CAT006": 1500.0,   # Restaurants & Cafes
        "CAT007": 1200.0,   # Cab & Metro Transit
        "CAT009": 2100.0,   # Electricity & Water
        "CAT010": 1100.0,   # Internet & Mobile
        "CAT011": 2400.0,   # Apparel & Footwear
        "CAT014": 1100.0,   # Pharmacy & Medicines
        "CAT016": 750.0,    # OTT & Music Streaming
        "CAT018": 1400.0,   # Online Courses & Books
        "CAT020": 2800.0,   # Flights & Rail
    }
    valid_cat_ids = list(base_budget_amt.keys())

    rows = []
    b_idx = 1
    for _, u in dim_users.iterrows():
        seg = u["user_segment"]
        tier = u["city_tier"]
        seg_mult = {
            "Student": 0.65,
            "Early Career": 0.92,
            "Mid-Career Professional": 1.32,
            "Freelancer": 1.05,  # slightly tighter budgets relative to volatile spend
        }[seg]
        tier_mult = {"Tier 1": 1.22, "Tier 2": 1.00, "Tier 3": 0.84}[tier]

        for cat_id in valid_cat_ids:
            base_lim = base_budget_amt[cat_id] * seg_mult * tier_mult
            # Essential categories get a bit more headroom than discretionary
            if cat_id in ("CAT001", "CAT003", "CAT007", "CAT009", "CAT010", "CAT014"):
                base_lim *= 1.15
            else:
                base_lim *= 0.95

            base_lim = max(500.0, round(base_lim, -2))
            for _, m in months_df.iterrows():
                yr_mult = 1.04 if m["year_month"].startswith("2025") else 1.00
                noise = float(rng.uniform(0.94, 1.06))
                limit_amt = max(400.0, round(base_lim * yr_mult * noise, -1))
                alert_pct = int(rng.choice([80, 85, 90]))
                rows.append(
                    {
                        "budget_id": f"BDG{b_idx:06d}",
                        "user_id": u["user_id"],
                        "category_id": cat_id,
                        "budget_month": m["year_month"],
                        "month_start_date_key": int(m["date_key"]),
                        "budget_limit_inr": limit_amt,
                        "alert_threshold_pct": alert_pct,
                    }
                )
                b_idx += 1
    return pd.DataFrame(rows)


def build_base_transactions(
    rng: np.random.Generator,
    dim_users: pd.DataFrame,
    dim_categories: pd.DataFrame,
    dim_accounts: pd.DataFrame,
    dim_merchants: pd.DataFrame,
    dim_date: pd.DataFrame,
    n_txns: int,
) -> pd.DataFrame:
    """Generate clean baseline transactions driven by segment, channel, day, and season."""
    cat_lookup = dim_categories.set_index("category_id").to_dict("index")
    user_accounts = {
        uid: grp.to_dict("records")
        for uid, grp in dim_accounts.groupby("user_id")
    }
    merchants_by_cat = {
        cid: grp.to_dict("records")
        for cid, grp in dim_merchants.groupby("default_category_id")
    }
    all_merchants = dim_merchants.to_dict("records")

    # Map every sub-category to realistic ticket size (median INR) and sigma
    ticket_params = {
        "CAT001": (16500, 0.22),
        "CAT002": (1800, 0.45),
        "CAT003": (950, 0.50),
        "CAT004": (320, 0.40),
        "CAT005": (380, 0.45),
        "CAT006": (850, 0.50),
        "CAT007": (240, 0.45),
        "CAT008": (1450, 0.40),
        "CAT009": (1850, 0.35),
        "CAT010": (899, 0.25),
        "CAT011": (1950, 0.50),
        "CAT012": (4800, 0.65),
        "CAT013": (900, 0.45),
        "CAT014": (620, 0.45),
        "CAT015": (1500, 0.45),
        "CAT016": (499, 0.30),
        "CAT017": (680, 0.40),
        "CAT018": (1400, 0.55),
        "CAT019": (4200, 0.40),
        "CAT020": (4500, 0.50),
        "CAT021": (3600, 0.48),
    }

    # Category selection weights
    cat_ids = list(ticket_params.keys())
    base_cat_weights = np.array(
        [
            0.035, 0.015,  # Housing
            0.155, 0.065,  # Groceries
            0.145, 0.075,  # Dining
            0.115, 0.045,  # Transport
            0.035, 0.035,  # Utilities
            0.065, 0.035, 0.030,  # Shopping
            0.035, 0.015,  # Healthcare
            0.030, 0.025,  # Entertainment
            0.015, 0.008,  # Education
            0.014, 0.008,  # Travel
        ],
        dtype=float,
    )
    base_cat_weights /= base_cat_weights.sum()

    # Date sampling weights: higher on weekends, payday (days 1-7), month-end (28-31), Oct-Dec
    date_records = dim_date.to_dict("records")
    date_weights = []
    for d in date_records:
        w = 1.0
        if d["is_weekend"] == "Y":
            w *= 1.28
        if d["day_of_month"] <= 7:
            w *= 1.22
        if d["is_month_end"] == "Y" or d["day_of_month"] >= 28:
            w *= 1.25  # ensures plenty of month-end boundary test cases
        if d["month_num"] in (10, 11):
            w *= 1.35  # festive peak
        elif d["month_num"] == 12:
            w *= 1.20
        date_weights.append(w)
    date_weights = np.array(date_weights, dtype=float)
    date_weights /= date_weights.sum()

    date_by_full = {d["full_date"]: d for d in date_records}
    users_list = dim_users.to_dict("records")

    # Pre-sample indices for speed
    user_indices = rng.integers(0, len(users_list), size=n_txns)
    date_indices = rng.choice(len(date_records), size=n_txns, p=date_weights)

    rows = []
    for i in range(n_txns):
        u = users_list[user_indices[i]]
        d = date_records[date_indices[i]]
        accs = user_accounts[u["user_id"]]
        # Prefer active accounts
        active_accs = [a for a in accs if a["is_active"] == "Y"] or accs
        acc = active_accs[int(rng.integers(0, len(active_accs)))]

        # Segment & season skew on category choice
        w_cat = base_cat_weights.copy()
        if u["user_segment"] == "Student":
            w_cat[cat_ids.index("CAT005")] *= 1.45
            w_cat[cat_ids.index("CAT018")] *= 1.60
            w_cat[cat_ids.index("CAT001")] *= 0.55
        elif u["user_segment"] == "Freelancer":
            w_cat[cat_ids.index("CAT006")] *= 1.30
            w_cat[cat_ids.index("CAT020")] *= 1.40
        elif u["user_segment"] == "Mid-Career Professional":
            w_cat[cat_ids.index("CAT001")] *= 1.25
            w_cat[cat_ids.index("CAT012")] *= 1.30

        if d["month_num"] in (10, 11):
            w_cat[cat_ids.index("CAT011")] *= 1.60
            w_cat[cat_ids.index("CAT012")] *= 1.55
            w_cat[cat_ids.index("CAT020")] *= 1.45
        elif d["month_num"] == 12:
            w_cat[cat_ids.index("CAT020")] *= 1.40
            w_cat[cat_ids.index("CAT021")] *= 1.45
            w_cat[cat_ids.index("CAT017")] *= 1.35

        w_cat /= w_cat.sum()
        cat_id = rng.choice(cat_ids, p=w_cat)
        cat_info = cat_lookup[cat_id]

        # Pick merchant matching category (fallback to random)
        m_pool = merchants_by_cat.get(cat_id, all_merchants)
        merchant = m_pool[int(rng.integers(0, len(m_pool)))]

        # Compute realistic amount using segment, city tier, channel, season, and noise
        med_amt, sigma = ticket_params[cat_id]
        seg_mult = {
            "Student": 0.65,
            "Early Career": 0.92,
            "Mid-Career Professional": 1.32,
            "Freelancer": 1.12,
        }[u["user_segment"]]
        tier_mult = {"Tier 1": 1.25, "Tier 2": 1.00, "Tier 3": 0.82}[u["city_tier"]]
        chan_mult = {
            "Credit Card": 1.18,
            "UPI Wallet": 1.05,
            "Debit Card": 0.96,
            "Savings Bank": 1.05,
            "Cash": 0.82,
        }[acc["account_type"]]
        season_mult = 1.18 if d["month_num"] in (10, 11, 12) and cat_info["expense_type"] == "Discretionary" else 1.0

        # Freelancer volatility
        eff_sigma = sigma * (1.25 if u["user_segment"] == "Freelancer" else 1.0)
        raw_amt = med_amt * seg_mult * tier_mult * chan_mult * season_mult
        amt = float(raw_amt * np.exp(rng.normal(0, eff_sigma)))
        amt = round(max(45.0, min(amt, 125000.0)), 2)

        # Transaction type & status mix
        p_status = rng.random()
        if p_status < 0.910:
            txn_type = "Expense"
            status = "Completed"
        elif p_status < 0.952:
            txn_type = "Refund"
            status = "Refunded"
            amt = round(amt * float(rng.uniform(0.50, 1.00)), 2)
        elif p_status < 0.976:
            txn_type = "Expense"
            status = "Pending"
        else:
            txn_type = "Expense"
            status = "Cancelled"

        # Posted date & month-end boundary handling
        txn_dt = datetime.strptime(d["full_date"], "%Y-%m-%d").date()
        if status in ("Pending", "Cancelled"):
            posted_dt_str = np.nan
            posted_key = np.nan
            signed_amt = np.nan
        else:
            # 18% of card/online transactions post 1-2 days later (crossing month-end if near 28-31)
            lag_days = (
                int(rng.choice([0, 1, 2], p=[0.78, 0.16, 0.06]))
                if acc["account_type"] in ("Credit Card", "Debit Card")
                else 0
            )
            posted_dt = min(END_DATE, txn_dt + timedelta(days=lag_days))
            posted_dt_str = posted_dt.strftime("%Y-%m-%d")
            posted_key = int(posted_dt.strftime("%Y%m%d"))
            signed_amt = amt if txn_type == "Expense" else -amt

        is_rec = "Y" if cat_info["is_fixed_cost"] == "Y" and txn_type == "Expense" else "N"
        note_text = f"{cat_info['sub_category']} at {merchant['merchant_name']}"
        if txn_type == "Refund":
            note_text = f"Refund from {merchant['merchant_name']} ({cat_info['sub_category']})"

        rows.append(
            {
                "transaction_id": f"TXN{i + 1:06d}",
                "user_id": u["user_id"],
                "account_id": acc["account_id"],
                "category_id": cat_id,
                "raw_category_name": cat_info["category_name"],
                "merchant_id": merchant["merchant_id"],
                "transaction_date_key": int(d["date_key"]),
                "posted_date_key": posted_key,
                "transaction_date": d["full_date"],
                "posted_date": posted_dt_str,
                "transaction_type": txn_type,
                "amount_inr": amt,
                "signed_amount_inr": signed_amt,
                "payment_mode": acc["account_type"],
                "transaction_status": status,
                "is_recurring": is_rec,
                "is_weekend_txn": d["is_weekend"],
                "notes": note_text,
            }
        )

    return pd.DataFrame(rows)


def inject_defects(
    rng: np.random.Generator,
    dim_users: pd.DataFrame,
    dim_accounts: pd.DataFrame,
    fact_budgets: pd.DataFrame,
    fact_txns: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """
    Inject 10 controlled data-quality defect categories and document exact counts
    in reports/injected_issues_manifest.csv.
    """
    manifest: list[dict] = []

    txns = fact_txns.copy()
    users = dim_users.copy()
    accounts = dim_accounts.copy()
    budgets = fact_budgets.copy()

    # Work with object dtype on columns receiving mixed formats/strings
    for col in [
        "transaction_date",
        "posted_date",
        "raw_category_name",
        "payment_mode",
        "transaction_status",
        "is_recurring",
        "is_weekend_txn",
        "notes",
    ]:
        txns[col] = txns[col].astype("object")
    accounts["is_active"] = accounts["is_active"].astype("object")
    users["city_tier"] = users["city_tier"].astype("object")

    n_base = len(txns)
    completed_idx = txns.index[txns["transaction_status"] == "Completed"].tolist()

    # 1. Uncategorised expenses (Key Test Case: legitimate expenses tagged CAT999)
    uncat_idx = rng.choice(completed_idx, size=480, replace=False)
    txns.loc[uncat_idx, "category_id"] = "CAT999"
    txns.loc[uncat_idx, "raw_category_name"] = rng.choice(
        ["Uncategorised", "uncategorized", "UNCATEGORISED", "Misc / Unknown"],
        size=len(uncat_idx),
    )
    manifest.append(
        {
            "issue_code": "uncategorised_expenses",
            "table_name": "fact_transactions",
            "rows_injected": len(uncat_idx),
            "expected_handling": "Re-categorise via merchant lookup & keyword rules; preserve audit flag",
        }
    )

    # Refresh remaining clean completed rows for non-overlapping defects where helpful
    rem_completed = list(set(completed_idx) - set(uncat_idx))

    # 2. Inconsistent category & text labels (case, spaces, spelling)
    label_idx = rng.choice(rem_completed, size=240, replace=False)
    half = len(label_idx) // 2
    messy_cats = {
        "Groceries": ["groceries ", " GROCERIES", "Grocery"],
        "Dining & Food Delivery": ["dining & food delivery", "Food & Dining ", "DINING"],
        "Transport & Fuel": ["transport & fuel ", "Transport", "TRANSPORT & FUEL"],
        "Utilities & Bills": ["utilities & bills", "Utilities ", "UTILITIES"],
        "Shopping & Lifestyle": ["shopping & lifestyle ", "Shopping", "SHOPPING & LIFESTYLE"],
    }
    for idx in label_idx[:half]:
        orig = txns.loc[idx, "raw_category_name"]
        if orig in messy_cats:
            txns.loc[idx, "raw_category_name"] = rng.choice(messy_cats[orig])
        else:
            txns.loc[idx, "raw_category_name"] = f"  {str(orig).lower()} "
    for idx in label_idx[half:]:
        pm = str(txns.loc[idx, "payment_mode"])
        txns.loc[idx, "payment_mode"] = rng.choice(
            [f" {pm.lower()} ", pm.upper(), pm.replace(" ", "  ")]
        )
    manifest.append(
        {
            "issue_code": "inconsistent_text_labels",
            "table_name": "fact_transactions",
            "rows_injected": len(label_idx),
            "expected_handling": "Strip whitespace, standardize case, map synonyms to canonical labels",
        }
    )

    # 3. Missing values in non-key fields
    miss_pm_idx = rng.choice(txns.index, size=320, replace=False)
    txns.loc[miss_pm_idx, "payment_mode"] = np.nan

    miss_notes_idx = rng.choice(txns.index, size=400, replace=False)
    txns.loc[miss_notes_idx, "notes"] = np.nan

    miss_tier_idx = rng.choice(users.index, size=12, replace=False)
    users.loc[miss_tier_idx, "city_tier"] = np.nan
    manifest.append(
        {
            "issue_code": "missing_non_key_fields",
            "table_name": "fact_transactions,dim_users",
            "rows_injected": len(miss_pm_idx) + len(miss_notes_idx) + len(miss_tier_idx),
            "expected_handling": "Impute payment_mode from dim_accounts, city_tier from city, retain missing notes as None",
        }
    )

    # 4. Invalid categorical values (transaction_status)
    inv_status_idx = rng.choice(rem_completed, size=75, replace=False)
    txns.loc[inv_status_idx, "transaction_status"] = rng.choice(
        ["UNKNOWN_ERR", "Error", "Voided"], size=len(inv_status_idx)
    )
    manifest.append(
        {
            "issue_code": "invalid_transaction_status",
            "table_name": "fact_transactions",
            "rows_injected": len(inv_status_idx),
            "expected_handling": "Flag invalid status, nullify signed_amount_inr, exclude from settled spend totals",
        }
    )

    # 5. Mixed / non-ISO date formats
    rem2 = list(set(rem_completed) - set(inv_status_idx))
    date_fmt_idx = rng.choice(rem2, size=220, replace=False)
    for j, idx in enumerate(date_fmt_idx):
        dt = datetime.strptime(str(txns.loc[idx, "transaction_date"]), "%Y-%m-%d")
        if j % 3 == 0:
            txns.loc[idx, "transaction_date"] = dt.strftime("%d/%m/%Y")
        elif j % 3 == 1:
            txns.loc[idx, "transaction_date"] = dt.strftime("%d-%b-%Y")
        else:
            txns.loc[idx, "transaction_date"] = dt.strftime("%Y/%m/%d")
    manifest.append(
        {
            "issue_code": "mixed_date_formats",
            "table_name": "fact_transactions",
            "rows_injected": len(date_fmt_idx),
            "expected_handling": "Parse multi-format dates to canonical YYYY-MM-DD and recompute date_key",
        }
    )

    # 6. End/posted date earlier than transaction date (negative duration)
    rem3 = list(set(rem2) - set(date_fmt_idx))
    neg_lag_idx = rng.choice(rem3, size=65, replace=False)
    for idx in neg_lag_idx:
        dt = datetime.strptime(str(txns.loc[idx, "transaction_date"]), "%Y-%m-%d").date()
        bad_posted = dt - timedelta(days=int(rng.integers(1, 5)))
        txns.loc[idx, "posted_date"] = bad_posted.strftime("%Y-%m-%d")
        txns.loc[idx, "posted_date_key"] = int(bad_posted.strftime("%Y%m%d"))
    manifest.append(
        {
            "issue_code": "posted_before_transaction_date",
            "table_name": "fact_transactions",
            "rows_injected": len(neg_lag_idx),
            "expected_handling": "Detect negative settlement lag and align posted_date to transaction_date",
        }
    )

    # 7. Impossible numeric values (negative/zero completed expenses, extreme outliers, invalid budgets)
    rem4 = list(set(rem3) - set(neg_lag_idx))
    neg_amt_idx = rng.choice(rem4, size=55, replace=False)
    for j, idx in enumerate(neg_amt_idx):
        if j < 40:
            txns.loc[idx, "amount_inr"] = -abs(float(txns.loc[idx, "amount_inr"]))
            txns.loc[idx, "signed_amount_inr"] = txns.loc[idx, "amount_inr"]
        else:
            txns.loc[idx, "amount_inr"] = 0.0
            txns.loc[idx, "signed_amount_inr"] = 0.0

    rem5 = list(set(rem4) - set(neg_amt_idx))
    outlier_idx = rng.choice(rem5, size=25, replace=False)
    txns.loc[outlier_idx, "amount_inr"] = 9999999.00
    txns.loc[outlier_idx, "signed_amount_inr"] = 9999999.00

    bad_bdg_idx = rng.choice(budgets.index, size=15, replace=False)
    budgets.loc[bad_bdg_idx[:8], "budget_limit_inr"] = -500.0
    budgets.loc[bad_bdg_idx[8:], "budget_limit_inr"] = 0.0

    manifest.append(
        {
            "issue_code": "impossible_numeric_values",
            "table_name": "fact_transactions,fact_budgets",
            "rows_injected": len(neg_amt_idx) + len(outlier_idx) + len(bad_bdg_idx),
            "expected_handling": "Exclude/quarantine impossible zero/negative expenses, extreme glitches (9999999), and invalid budgets <= 0",
        }
    )

    # 8. Orphan foreign keys (25 orphan merchant_id, 20 orphan user_id)
    rem6 = list(set(rem5) - set(outlier_idx))
    orphan_m_idx = rng.choice(rem6, size=25, replace=False)
    txns.loc[orphan_m_idx, "merchant_id"] = "MCH999"

    rem7 = list(set(rem6) - set(orphan_m_idx))
    orphan_u_idx = rng.choice(rem7, size=20, replace=False)
    txns.loc[orphan_u_idx, "user_id"] = "USR999"

    manifest.append(
        {
            "issue_code": "orphan_foreign_keys",
            "table_name": "fact_transactions",
            "rows_injected": len(orphan_m_idx) + len(orphan_u_idx),
            "expected_handling": "Map orphan merchant_id to MCH000 (Unknown Merchant); quarantine orphan user_id rows to preserve RI",
        }
    )

    # 9. Inconsistent flag encodings (Y/N/1/0/True/False/yes/no)
    flag_idx = rng.choice(txns.index, size=320, replace=False)
    true_variants = ["1", "True", "yes", "y", "TRUE"]
    false_variants = ["0", "False", "no", "n", "FALSE"]
    for idx in flag_idx:
        val_rec = txns.loc[idx, "is_recurring"]
        txns.loc[idx, "is_recurring"] = (
            rng.choice(true_variants) if val_rec == "Y" else rng.choice(false_variants)
        )
        val_wk = txns.loc[idx, "is_weekend_txn"]
        txns.loc[idx, "is_weekend_txn"] = (
            rng.choice(true_variants) if val_wk == "Y" else rng.choice(false_variants)
        )
    acc_flag_idx = rng.choice(accounts.index, size=30, replace=False)
    for idx in acc_flag_idx:
        val_act = accounts.loc[idx, "is_active"]
        accounts.loc[idx, "is_active"] = (
            rng.choice(true_variants) if val_act == "Y" else rng.choice(false_variants)
        )
    manifest.append(
        {
            "issue_code": "inconsistent_flag_encodings",
            "table_name": "fact_transactions,dim_accounts",
            "rows_injected": len(flag_idx) + len(acc_flag_idx),
            "expected_handling": "Standardize all boolean flags to canonical 'Y' / 'N'",
        }
    )

    # 10. Duplicate transaction_id records (append 140 duplicates)
    dup_source = txns.loc[rng.choice(rem7, size=140, replace=False)].copy()
    txns = pd.concat([txns, dup_source], ignore_index=True)
    # Shuffle rows so duplicates and defects are distributed realistically
    txns = txns.sample(frac=1.0, random_state=RANDOM_SEED).reset_index(drop=True)

    manifest.append(
        {
            "issue_code": "duplicate_transaction_id",
            "table_name": "fact_transactions",
            "rows_injected": len(dup_source),
            "expected_handling": "Deduplicate by transaction_id keeping first valid canonical row",
        }
    )

    # Non-error control test cases (must NOT be removed or misclassified as errors)
    n_pending = int((txns["transaction_status"] == "Pending").sum())
    n_cancelled = int((txns["transaction_status"] == "Cancelled").sum())
    n_refund = int((txns["transaction_status"] == "Refunded").sum())
    manifest.append(
        {
            "issue_code": "legitimate_pending_cancelled_empty_posted",
            "table_name": "fact_transactions",
            "rows_injected": n_pending + n_cancelled,
            "expected_handling": "Control case: retain rows with NULL posted_date and NULL signed_amount_inr (do not coerce to 0)",
        }
    )
    manifest.append(
        {
            "issue_code": "legitimate_refund_entries",
            "table_name": "fact_transactions",
            "rows_injected": n_refund,
            "expected_handling": "Control case: retain refunds with negative signed_amount_inr to offset spend",
        }
    )

    manifest_df = pd.DataFrame(manifest)
    manifest_df.attrs["base_txn_count"] = n_base
    return users, accounts, budgets, txns, manifest_df


def main() -> None:
    """Run full synthetic dataset generation and export raw CSVs + manifest."""
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    rng = set_seeds(RANDOM_SEED)

    dim_date = build_dim_date(START_DATE, END_DATE)
    dim_categories = build_dim_categories()
    dim_users = build_dim_users(rng, N_USERS)
    dim_accounts = build_dim_accounts(rng, dim_users)
    dim_merchants = build_dim_merchants()
    fact_budgets = build_fact_budgets(rng, dim_users, dim_categories, dim_date)
    fact_txns = build_base_transactions(
        rng,
        dim_users,
        dim_categories,
        dim_accounts,
        dim_merchants,
        dim_date,
        N_BASE_TRANSACTIONS,
    )

    users_raw, accounts_raw, budgets_raw, txns_raw, manifest_df = inject_defects(
        rng, dim_users, dim_accounts, fact_budgets, fact_txns
    )

    # Save raw CSV files
    dim_date.to_csv(RAW_DIR / "dim_date.csv", index=False)
    dim_categories.to_csv(RAW_DIR / "dim_categories.csv", index=False)
    users_raw.to_csv(RAW_DIR / "dim_users.csv", index=False)
    accounts_raw.to_csv(RAW_DIR / "dim_accounts.csv", index=False)
    dim_merchants.to_csv(RAW_DIR / "dim_merchants.csv", index=False)
    budgets_raw.to_csv(RAW_DIR / "fact_budgets.csv", index=False)
    txns_raw.to_csv(RAW_DIR / "fact_transactions.csv", index=False)
    manifest_df.to_csv(REPORTS_DIR / "injected_issues_manifest.csv", index=False)

    print(f"Generated raw tables in: {RAW_DIR}")
    print(f"  dim_date:          {len(dim_date):,} rows")
    print(f"  dim_categories:    {len(dim_categories):,} rows")
    print(f"  dim_users:         {len(users_raw):,} rows")
    print(f"  dim_accounts:      {len(accounts_raw):,} rows")
    print(f"  dim_merchants:     {len(dim_merchants):,} rows")
    print(f"  fact_budgets:      {len(budgets_raw):,} rows")
    print(f"  fact_transactions: {len(txns_raw):,} rows (base {N_BASE_TRANSACTIONS:,} + 140 duplicates)")
    print(f"Saved manifest to: {REPORTS_DIR / 'injected_issues_manifest.csv'}")


if __name__ == "__main__":
    main()
