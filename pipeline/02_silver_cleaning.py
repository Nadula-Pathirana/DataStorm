"""
Data Storm 7.0 — Silver Layer Cleaning
Phase 02: Deep Cleaning + Anomaly Detection + Business Flags
"""

from pathlib import Path
import pandas as pd
import numpy as np
import json
from datetime import datetime

# =========================
# PATH CONFIG
# =========================

BASE = Path("data/bronze")
SILVER = Path("data/silver")
REJECTED = Path("data/rejected")

SILVER.mkdir(parents=True, exist_ok=True)
REJECTED.mkdir(parents=True, exist_ok=True)

# =========================
# UTILITIES
# =========================

def save_parquet(df, path):
    df.to_parquet(path, index=False)

def save_json(data, path):
    with open(path, "w") as f:
        json.dump(data, f, indent=2)
def make_json_safe(obj):
    """
    Convert numpy / pandas types into native Python types
    so JSON serialization never fails.
    """

    if isinstance(obj, dict):
        return {k: make_json_safe(v) for k, v in obj.items()}

    if isinstance(obj, list):
        return [make_json_safe(i) for i in obj]

    if isinstance(obj, (np.int64, np.int32)):
        return int(obj)

    if isinstance(obj, (np.float64, np.float32)):
        return float(obj)

    if isinstance(obj, np.bool_):
        return bool(obj)

    return obj
# =========================
# TRANSACTIONS CLEANING
# =========================

def clean_transactions(df):

    report = {
        "duplicates_removed": 0,
        "volume_imputed": 0,
        "bill_imputed": 0,
        "capped_outlets": 0,
        "price_anomalies": 0
    }

    key = ["Outlet_ID", "Year", "Month", "Distributor_ID", "SKU_ID"]

    # -------------------------
    # DUPLICATES
    # -------------------------
    df = df.sort_values("Volume_Liters", ascending=False)
    before = len(df)
    df = df.drop_duplicates(subset=key, keep="first")
    report["duplicates_removed"] = before - len(df)

    # -------------------------
    # VOLUME IMPUTATION
    # -------------------------
    df["Volume_Liters"] = df.groupby(["Outlet_ID", "SKU_ID"])["Volume_Liters"] \
        .transform(lambda x: x.fillna(x.median()))

    vol_missing = df["Volume_Liters"].isna().sum()
    df["Volume_Liters"] = df["Volume_Liters"].fillna(0)
    report["volume_imputed"] = int(vol_missing)

    # -------------------------
    # BILL IMPUTATION
    # -------------------------
    df["price_per_liter"] = df["Total_Bill_Value"] / df["Volume_Liters"].replace(0, np.nan)

    sku_price = df.groupby("SKU_ID")["price_per_liter"].transform("median")

    df["Total_Bill_Value"] = df["Total_Bill_Value"].fillna(
        df["Volume_Liters"] * sku_price
    )

    report["bill_imputed"] = int(df["Total_Bill_Value"].isna().sum())

    # -------------------------
    # ZERO SALES FLAGS
    # -------------------------
    df["is_zero_sales_month"] = df["Volume_Liters"] == 0

    zero_rate = df.groupby("Outlet_ID")["is_zero_sales_month"].mean()
    df = df.merge(zero_rate.rename("zero_sales_rate"), on="Outlet_ID", how="left")

    df["high_zero_rate_outlet"] = df["zero_sales_rate"] > 0.3

    # -------------------------
    # ARTIFICIAL CAPPING
    # -------------------------
    def cap_detector(g):
        max_v = g["Volume_Liters"].max()
        if max_v == 0:
            return False

        cap_ratio = (g["Volume_Liters"] >= 0.95 * max_v).mean()
        cv = g["Volume_Liters"].std() / (g["Volume_Liters"].mean() + 1e-6)

        return (cap_ratio > 0.4) or (cv < 0.05)

    cap_flags = (
    df.groupby(["Outlet_ID", "SKU_ID"], group_keys=False)
      .apply(lambda g: pd.Series({
          "is_artificially_capped": cap_detector(g)
      }))
      .reset_index()
)
    cap_flags.columns = ["Outlet_ID", "SKU_ID", "is_artificially_capped"]

    df = df.merge(cap_flags, on=["Outlet_ID", "SKU_ID"], how="left")

    report["capped_outlets"] = int(cap_flags["is_artificially_capped"].sum())

    # -------------------------
    # PRICE ANOMALY
    # -------------------------
    sku_mean = df.groupby("SKU_ID")["price_per_liter"].transform("mean")
    sku_std = df.groupby("SKU_ID")["price_per_liter"].transform("std")

    df["price_z"] = (df["price_per_liter"] - sku_mean) / (sku_std + 1e-6)

    df["price_anomaly"] = abs(df["price_z"]) > 3

    report["price_anomalies"] = int(df["price_anomaly"].sum())

    return df, report

# =========================
# OUTLETS CLEANING
# =========================

def clean_outlets(df):

    report = {"cooler_imputed": 0}

    for col in df.select_dtypes(include="object").columns:
        df[col] = df[col].str.strip()

    df["Outlet_Size"] = df["Outlet_Size"].str.title()

    # cooler imputation
    before = df["Cooler_Count"].isna().sum()

    df["Cooler_Count"] = df.groupby(["Outlet_Size", "Outlet_Type"])["Cooler_Count"] \
        .transform(lambda x: x.fillna(x.median()))

    df["Cooler_Count"] = df["Cooler_Count"].fillna(0)

    report["cooler_imputed"] = before

    # cap extreme values
    cap = df["Cooler_Count"].quantile(0.99)
    df["Cooler_Count"] = np.where(df["Cooler_Count"] > cap, cap, df["Cooler_Count"])

    # group rare types
    counts = df["Outlet_Type"].value_counts()
    rare = counts[counts < 10].index

    df["Outlet_Type"] = df["Outlet_Type"].replace(rare, "Other")

    return df, report

# =========================
# COORDINATES CLEANING
# =========================

def clean_coordinates(df, master_df=None):
    df["Latitude"] = pd.to_numeric(df["Latitude"], errors="coerce")
    df["Longitude"] = pd.to_numeric(df["Longitude"], errors="coerce")
    
    invalid_coords = (
        (df["Latitude"] < 5.9) | (df["Latitude"] > 9.9) |
        (df["Longitude"] < 79.5) | (df["Longitude"] > 82.0) |
        df["Latitude"].isna() | df["Longitude"].isna()
    )
    
    if master_df is not None and "Distributor_ID" in master_df.columns:
        # Calculate regional center points dynamically per distributor area
        regional_medians = master_df.groupby("Distributor_ID")[["Latitude", "Longitude"]].median()
        
        for idx in df[invalid_coords].index:
            oid = df.loc[idx, "Outlet_ID"]
            dist_id = master_df.loc[master_df["Outlet_ID"] == oid, "Distributor_ID"].values
            
            if len(dist_id) > 0 and dist_id[0] in regional_medians.index:
                df.loc[idx, "Latitude"] = regional_medians.loc[dist_id[0], "Latitude"]
                df.loc[idx, "Longitude"] = regional_medians.loc[dist_id[0], "Longitude"]
            else:
                df.loc[idx, "Latitude"] = 7.8731
                df.loc[idx, "Longitude"] = 80.7718
    else:
        df.loc[invalid_coords, "Latitude"] = 7.8731
        df.loc[invalid_coords, "Longitude"] = 80.7718
        
    return df

# =========================
# MASTER BUILDER
# =========================

def build_master(t, o, c, s, h):

    df = t.merge(o, on="Outlet_ID", how="left")
    df = df.merge(c, on="Outlet_ID", how="left")
    df = df.merge(s, on=["Distributor_ID", "Year", "Month"], how="left")

    # normalize holiday date column safely

    h = h.copy()

    # try detect date column
    date_col = None
    for c in h.columns:
        if "date" in c.lower():
            date_col = c
            break

    if date_col is None:
        raise ValueError("No date column found in holiday dataset")

    h[date_col] = pd.to_datetime(h[date_col], errors="coerce")

    h["Year"] = h[date_col].dt.year
    h["Month"] = h[date_col].dt.month

    hol = h.groupby(["Year", "Month"]).size().reset_index(name="holidays_in_month")

    df = df.merge(hol, on=["Year", "Month"], how="left")

    df["seasonality_score"] = df["Seasonality_Index"].map({
        "Favorable": 1.0,
        "Moderate": 0.5,
        "Un-Favorable": 0.0
    })

    return df

# =========================
# MAIN PIPELINE
# =========================

def main():

    print("\n SILVER LAYER STARTED\n")

    # LOAD
    transactions = pd.read_parquet(BASE/"transactions.parquet")
    outlets = pd.read_parquet(BASE/"outlets.parquet")
    coords = pd.read_parquet(BASE/"coordinates.parquet")
    seasonality = pd.read_parquet(BASE/"seasonality.parquet")
    holidays = pd.read_parquet(BASE/"holidays.parquet")

    # CLEAN
    transactions, tr_rep = clean_transactions(transactions)
    outlets, out_rep = clean_outlets(outlets)
    coords, co_rep = clean_coordinates(coords)

    # MASTER
    master = build_master(transactions, outlets, coords, seasonality, holidays)

    # SAVE
    save_parquet(transactions, SILVER/"transactions_clean.parquet")
    save_parquet(outlets, SILVER/"outlets_clean.parquet")
    save_parquet(master, SILVER/"master_merged.parquet")

    # REPORT
    report = {
        "transactions": tr_rep,
        "outlets": out_rep,
        "coordinates": co_rep,
        "master_rows": len(master)
    }

    save_json(make_json_safe(report), SILVER/"cleaning_report.json")

    print("\n SILVER LAYER COMPLETE")

if __name__ == "__main__":
    main()