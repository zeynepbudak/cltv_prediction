"""
Customer Lifetime Value (CLTV) Prediction with BG-NBD and Gamma-Gamma
====================================================================

Predicts how much each FLO customer will spend in the next 6 months and
splits the customers into four value segments (A = highest, D = lowest).

    CLTV = expected number of purchases (BG-NBD) x expected average spend (Gamma-Gamma)

Usage:
    python cltv_prediction.py --data data/flo_data_20K.csv
"""

import argparse
from pathlib import Path

import pandas as pd
from lifetimes import BetaGeoFitter, GammaGammaFitter

pd.set_option("display.width", 200)
pd.set_option("display.max_columns", None)
pd.set_option("display.float_format", lambda x: f"{x:.2f}")

ORDER_COLS = ["order_num_total_ever_online", "order_num_total_ever_offline"]
VALUE_COLS = ["customer_value_total_ever_online", "customer_value_total_ever_offline"]
MONTHS = 6


# -----------------------------------------------------------------------------
# 1. Data preparation
# -----------------------------------------------------------------------------
def cap_outliers(series, lower_q=0.01, upper_q=0.99):
    """Cap extreme values at quantile limits +/- 1.5 x the range between them.

    The limits are rounded, because purchase counts must stay whole numbers.
    """
    q1, q3 = series.quantile(lower_q), series.quantile(upper_q)
    spread = q3 - q1
    return series.clip(lower=round(q1 - 1.5 * spread), upper=round(q3 + 1.5 * spread))


def prepare_data(df):
    """Cap outliers, add total orders / total spend and convert date columns."""
    df = df.copy()
    for col in ORDER_COLS + VALUE_COLS:
        df[col] = cap_outliers(df[col])
    df["order_num_total"] = df[ORDER_COLS].sum(axis=1)
    df["customer_value_total"] = df[VALUE_COLS].sum(axis=1)
    date_columns = [col for col in df.columns if "date" in col]
    df[date_columns] = df[date_columns].apply(pd.to_datetime)
    return df


# -----------------------------------------------------------------------------
# 2. CLTV data structure
# -----------------------------------------------------------------------------
def create_cltv_data(df, analysis_date=None):
    """Build the summary table that the BG-NBD and Gamma-Gamma models need.

    frequency  number of REPEAT purchases (total purchases - 1)
    recency    weeks between the first and the last purchase
    T          weeks between the first purchase and the analysis date (customer age)
    monetary   average spend per purchase
    """
    if analysis_date is None:
        # Two days after the last purchase in the data
        analysis_date = df["last_order_date"].max() + pd.Timedelta(days=2)

    cltv = pd.DataFrame({
        "customer_id": df["master_id"],
        "frequency": df["order_num_total"] - 1,
        "recency_weekly": (df["last_order_date"] - df["first_order_date"]).dt.days / 7,
        "T_weekly": (analysis_date - df["first_order_date"]).dt.days / 7,
        "monetary_avg": df["customer_value_total"] / df["order_num_total"],
    })
    # Both models need at least one repeat purchase.
    return cltv[cltv["frequency"] > 0].reset_index(drop=True)


# -----------------------------------------------------------------------------
# 3. Models and CLTV
# -----------------------------------------------------------------------------
def fit_models(cltv):
    """Fit BG-NBD (number of purchases) and Gamma-Gamma (spend per purchase)."""
    bgf = BetaGeoFitter(penalizer_coef=0.001)
    bgf.fit(cltv["frequency"], cltv["recency_weekly"], cltv["T_weekly"])

    ggf = GammaGammaFitter(penalizer_coef=0.01)
    ggf.fit(cltv["frequency"], cltv["monetary_avg"])
    return bgf, ggf


def predict_cltv(cltv, bgf, ggf, months=MONTHS):
    """Add expected purchases, expected average spend, CLTV and segment."""
    cltv = cltv.copy()
    args = (cltv["frequency"], cltv["recency_weekly"], cltv["T_weekly"])
    cltv["exp_purchases_3_month"] = bgf.predict(4 * 3, *args)
    cltv["exp_purchases_6_month"] = bgf.predict(4 * 6, *args)
    cltv["exp_average_value"] = ggf.conditional_expected_average_profit(cltv["frequency"], cltv["monetary_avg"])
    cltv["cltv"] = ggf.customer_lifetime_value(
        bgf, *args, cltv["monetary_avg"],
        time=months,          # months
        freq="W",             # recency and T are given in weeks
        discount_rate=0.01,   # monthly discount rate
    )
    cltv["segment"] = pd.qcut(cltv["cltv"], 4, labels=["D", "C", "B", "A"])
    return cltv


def main():
    parser = argparse.ArgumentParser(description="CLTV prediction with BG-NBD and Gamma-Gamma")
    parser.add_argument("--data", default="data/flo_data_20K.csv", help="Path to the input CSV")
    parser.add_argument("--output", default="output", help="Folder for the result files")
    args = parser.parse_args()

    df = prepare_data(pd.read_csv(args.data))
    cltv = create_cltv_data(df)
    print(f"Customers with at least one repeat purchase: {len(cltv)} of {len(df)}")

    # Gamma-Gamma assumes that spend per purchase does not depend on how often a customer buys.
    corr = cltv[["frequency", "monetary_avg"]].corr().iloc[0, 1]
    print(f"Correlation of frequency and average spend: {corr:.2f} (should be close to 0)")

    bgf, ggf = fit_models(cltv)
    cltv = predict_cltv(cltv, bgf, ggf)

    print("\nTop 10 customers by 6-month CLTV:")
    print(cltv.sort_values("cltv", ascending=False).head(10).to_string(index=False))

    print("\nSegment summary:")
    summary = cltv.groupby("segment", observed=True).agg(
        customers=("customer_id", "count"),
        recency_weeks=("recency_weekly", "mean"),
        customer_age_weeks=("T_weekly", "mean"),
        repeat_purchases=("frequency", "mean"),
        avg_spend=("monetary_avg", "mean"),
        exp_purchases_6m=("exp_purchases_6_month", "mean"),
        cltv_6m=("cltv", "mean"),
    )
    print(summary.sort_index(ascending=False))

    output = Path(args.output)
    output.mkdir(exist_ok=True)
    cltv.to_csv(output / "cltv_predictions.csv", index=False)
    summary.to_csv(output / "cltv_segment_summary.csv")
    print(f"\nResults saved to {output}/")


if __name__ == "__main__":
    main()
