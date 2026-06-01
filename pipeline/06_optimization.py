"""
DataStorm v7.0 — Phase 06: Budget Optimization  (FAST VERSION)
LKR 5,000,000 trade spend across Western Province outlets.

Uses closed-form Lagrangian water-filling — runs in <1 second on 8,595 outlets.
No iterative scipy solver needed.

Math:
  Objective: maximize  sum_i  p_i * x_i / (k_i + x_i)
  Optimal solution (Lagrangian):  x_i* = sqrt(p_i * k_i / λ) - k_i
  Binary-search for λ such that  sum(clip(x_i*, 0, max_x)) = budget
"""

import pandas as pd
import numpy as np
import json, logging, time
from pathlib import Path

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger(__name__)

# ─────────────────────────────────────────────
# CONFIG
# ─────────────────────────────────────────────
CONFIG = {
    "total_budget_lkr":        5_000_000,
    "western_distributor_ids": ["DIST_W_01", "DIST_W_02", "DIST_W_03"],
    "min_spend_lkr":           500,
    "max_spend_multiplier":    5.0,
    "round_to_nearest":        100,
    "k_by_type": {
        "Grocery":  1.5,
        "Eatery":   1.2,
        "Pharmacy": 2.0,
        "Bar":      1.3,
        "Hotel":    2.5,
        "default":  1.5,
    },
    "sensitivity_budgets": [2_500_000, 5_000_000, 7_500_000],
}

BASE    = Path(__file__).resolve().parents[1]
OUTPUTS = BASE / "outputs";  OUTPUTS.mkdir(exist_ok=True)
SILVER  = BASE / "data/silver"
GOLD    = BASE / "data/gold"


# ══════════════════════════════════════════════
# A — LOAD DATA
# ══════════════════════════════════════════════
def load_western() -> pd.DataFrame:
    preds  = pd.read_csv(OUTPUTS / "teamname_predictions.csv")

    # final_model_input.parquet has a repetition-level corruption in pyarrow.
    # Read with fastparquet engine instead, falling back to pyarrow if needed.
    gold_path = GOLD / "final_model_input.parquet"
    try:
        gold = pd.read_parquet(gold_path, engine="fastparquet")
    except Exception:
        try:
            gold = pd.read_parquet(gold_path, engine="pyarrow")
        except Exception:
            log.warning("Gold parquet unreadable — using empty DataFrame for spatial cols.")
            gold = pd.DataFrame(columns=["Outlet_ID"])

    master = pd.read_parquet(SILVER / "master_merged.parquet")

    dist_map = master[["Outlet_ID","Distributor_ID"]].drop_duplicates("Outlet_ID")

    type_map = None
    for src in [master, gold]:
        if "Outlet_Type" in src.columns:
            type_map = src[["Outlet_ID","Outlet_Type"]].drop_duplicates("Outlet_ID")
            break

    df = preds.merge(dist_map, on="Outlet_ID", how="left")
    if type_map is not None:
        df = df.merge(type_map, on="Outlet_ID", how="left")
    else:
        df["Outlet_Type"] = "default"

    # Pull Outlet_Size + coordinates for reporting
    for col in ["Outlet_Size", "Latitude", "Longitude"]:
        for src in [gold, master]:
            if col in src.columns:
                tmp = src[["Outlet_ID", col]].drop_duplicates("Outlet_ID")
                df  = df.merge(tmp, on="Outlet_ID", how="left")
                break

    western = df[df["Distributor_ID"].isin(CONFIG["western_distributor_ids"])].copy()
    log.info(f"Western outlets: {len(western):,}  "
             f"| dist counts: {western['Distributor_ID'].value_counts().to_dict()}")

    if len(western) == 0:
        raise ValueError(f"No western outlets found. Check distributor IDs in CONFIG.")

    return western


# ══════════════════════════════════════════════
# B — PREPARE SCORES & K-VALUES
# ══════════════════════════════════════════════
def prepare(df: pd.DataFrame) -> pd.DataFrame:
    neg = (df["Maximum_Monthly_Liters"] < 0).sum()
    if neg:
        log.warning(f"{neg} negative predictions clipped to 0.")
    df["potential_score"] = df["Maximum_Monthly_Liters"].clip(lower=0)
    df["eligible"]        = df["potential_score"] > 0

    k_map = CONFIG["k_by_type"]
    df["k_value"] = df["Outlet_Type"].map(
        lambda t: k_map.get(str(t), k_map["default"])
    )

    log.info(f"Eligible: {df['eligible'].sum():,}  |  "
             f"Ineligible (zero): {(~df['eligible']).sum():,}")
    return df


# ══════════════════════════════════════════════
# C — FAST CLOSED-FORM WATER-FILLING ALLOCATOR
# ══════════════════════════════════════════════
def water_fill(potential: np.ndarray,
               k: np.ndarray,
               budget: float,
               max_x: float,
               tol: float = 1.0) -> np.ndarray:
    """
    Closed-form optimal allocation via Lagrangian multiplier binary search.

    For the objective  max Σ p_i * x_i / (k_i + x_i)
    the KKT conditions give:  x_i* = sqrt(p_i * k_i / λ) - k_i

    We binary-search λ until Σ clip(x_i*, 0, max_x) ≈ budget.
    Runs in O(n log(1/tol)) — microseconds for n=8595.
    """
    def total(lam: float) -> float:
        x = np.sqrt(potential * k / lam) - k
        return np.clip(x, 0, max_x).sum()

    # Find bracket: hi where total < budget, lo where total > budget
    lo, hi = 1e-14, 1e8
    # Expand hi if needed
    while total(hi) > budget:
        hi *= 10
    # Binary search
    for _ in range(120):
        mid = (lo + hi) / 2.0
        if total(mid) > budget:
            lo = mid
        else:
            hi = mid
        if (hi - lo) / (lo + 1e-30) < 1e-10:
            break

    lam_star = (lo + hi) / 2.0
    x = np.sqrt(potential * k / lam_star) - k
    x = np.clip(x, 0, max_x)
    return x


def allocate(eligible: pd.DataFrame, budget: float) -> np.ndarray:
    n         = len(eligible)
    potential = eligible["potential_score"].values
    k         = eligible["k_value"].values
    max_x     = (budget / n) * CONFIG["max_spend_multiplier"]

    log.info(f"Running water-fill allocator  (n={n:,}, budget={budget:,.0f}, max_per_outlet={max_x:,.0f})")
    t0    = time.time()
    alloc = water_fill(potential, k, budget, max_x)
    log.info(f"Solved in {time.time()-t0:.4f}s")

    # Zero out below minimum threshold
    alloc[alloc < CONFIG["min_spend_lkr"]] = 0

    # Round
    r = CONFIG["round_to_nearest"]
    alloc = np.round(alloc / r) * r

    # ── Redistribute leftover budget to funded outlets (up to 10 passes)
    # Ensures we deploy as close to the full 5M as possible.
    for _ in range(10):
        underspend = budget - alloc.sum()
        if underspend < r:
            break
        funded_mask = alloc > 0
        if funded_mask.sum() == 0:
            break
        funded_potential = np.where(funded_mask, potential, 0.0)
        if funded_potential.sum() == 0:
            break
        extra = (funded_potential / funded_potential.sum()) * underspend
        extra = np.round(extra / r) * r
        alloc = np.clip(alloc + extra, 0, max_x)
        alloc = np.round(alloc / r) * r

    # Trim any rounding overspend from the largest allocations
    over = alloc.sum() - budget
    if over > 0:
        for i in np.argsort(-alloc):
            if over <= 0:
                break
            cut = min(alloc[i], over)
            alloc[i] -= cut
            alloc[i] = round(alloc[i] / r) * r
            over = alloc.sum() - budget

    log.info(f"Total allocated: LKR {alloc.sum():,.0f}  |  "
             f"Funded outlets: {(alloc>0).sum():,}  |  "
             f"Underspend: LKR {budget - alloc.sum():,.0f}")
    return alloc


# ══════════════════════════════════════════════
# D — RESPONSE CURVE (for reporting inc. volume)
# ══════════════════════════════════════════════
def inc_vol(spend, potential, k):
    return np.where(spend > 0, potential * spend / (k + spend), 0.0)


# ══════════════════════════════════════════════
# E — SENSITIVITY
# ══════════════════════════════════════════════
def sensitivity(eligible: pd.DataFrame) -> dict:
    log.info("Running sensitivity analysis...")
    out = {}
    p = eligible["potential_score"].values
    k = eligible["k_value"].values
    n = len(eligible)
    for b in CONFIG["sensitivity_budgets"]:
        max_x = (b / n) * CONFIG["max_spend_multiplier"]
        x     = water_fill(p, k, b, max_x)
        x[x < CONFIG["min_spend_lkr"]] = 0
        vol   = inc_vol(x, p, k).sum()
        out[str(int(b))] = round(float(vol), 4)
        log.info(f"  LKR {b:>12,.0f}  →  inc. volume {vol:.4f}")
    return out


# ══════════════════════════════════════════════
# F — MAIN
# ══════════════════════════════════════════════
def main():
    t0     = time.time()
    budget = CONFIG["total_budget_lkr"]

    log.info("=" * 60)
    log.info("  PHASE 06 — BUDGET OPTIMIZATION  (fast water-fill)")
    log.info("=" * 60)

    # Load
    western  = load_western()
    western  = prepare(western)
    eligible = western[western["eligible"]].copy().reset_index(drop=True)

    if len(eligible) == 0:
        raise ValueError("Zero eligible outlets — all predictions are ≤ 0.")

    # Allocate
    alloc = allocate(eligible, budget)
    eligible["Trade_Spend_LKR"]    = alloc.astype(int)
    eligible["incremental_volume"] = inc_vol(
        alloc,
        eligible["potential_score"].values,
        eligible["k_value"].values,
    )
    eligible["roi_vol_per_lkr"] = np.where(
        eligible["Trade_Spend_LKR"] > 0,
        eligible["incremental_volume"] / eligible["Trade_Spend_LKR"],
        0.0,
    )

    # Merge allocations back to ALL western outlets
    western = western.merge(
        eligible[["Outlet_ID","Trade_Spend_LKR","incremental_volume","roi_vol_per_lkr"]],
        on="Outlet_ID", how="left"
    )
    western["Trade_Spend_LKR"]    = western["Trade_Spend_LKR"].fillna(0).astype(int)
    western["incremental_volume"] = western["incremental_volume"].fillna(0.0)
    western["roi_vol_per_lkr"]    = western["roi_vol_per_lkr"].fillna(0.0)

    # Sensitivity
    sens = sensitivity(eligible)

    # ── Print summary
    funded = western[western["Trade_Spend_LKR"] > 0]
    print("\n" + "=" * 60)
    print("  OPTIMIZATION SUMMARY")
    print("=" * 60)
    print(f"  Total budget:      LKR {budget:>12,.0f}")
    print(f"  Total allocated:   LKR {western['Trade_Spend_LKR'].sum():>12,.0f}")
    print(f"  Underspend:        LKR {budget - western['Trade_Spend_LKR'].sum():>12,.0f}")
    print(f"  Outlets considered:    {len(western):>10,}")
    print(f"  Outlets funded:        {len(funded):>10,}")
    print(f"  Outlets unfunded:      {len(western)-len(funded):>10,}")
    print(f"  Total inc. volume:     {western['incremental_volume'].sum():>13.4f}")

    print("\n  TOP 10 BY ALLOCATION:")
    show_cols = ["Outlet_ID","Distributor_ID","Trade_Spend_LKR",
                 "potential_score","incremental_volume"]
    if "Outlet_Type" in funded.columns:
        show_cols.insert(2,"Outlet_Type")
    show_cols = [c for c in show_cols if c in funded.columns]
    print(funded.nlargest(10,"Trade_Spend_LKR")[show_cols].to_string(index=False))

    print("\n  BY DISTRIBUTOR:")
    for d, g in western.groupby("Distributor_ID"):
        f = g[g["Trade_Spend_LKR"]>0]
        print(f"  {d}: LKR {g['Trade_Spend_LKR'].sum():>10,.0f}  "
              f"({len(f)} outlets funded)")

    print("\n  SENSITIVITY:")
    for b, v in sens.items():
        print(f"  LKR {int(b):>12,.0f}  →  inc. volume {v:.4f}")
    print("=" * 60)

    # ── Save submission CSV
    (western[["Outlet_ID","Trade_Spend_LKR"]]
     .sort_values("Trade_Spend_LKR", ascending=False)
     .to_csv(OUTPUTS / "teamname_budget_allocations.csv", index=False))
    log.info("✅ Saved: outputs/teamname_budget_allocations.csv")

    # ── Save detail CSV (for web app)
    detail_cols = ["Outlet_ID","Distributor_ID","potential_score",
                   "Trade_Spend_LKR","incremental_volume","roi_vol_per_lkr",
                   "Maximum_Monthly_Liters","eligible"]
    for opt in ["Outlet_Type","Outlet_Size","Latitude","Longitude"]:
        if opt in western.columns:
            detail_cols.append(opt)
    (western[[c for c in detail_cols if c in western.columns]]
     .to_csv(OUTPUTS / "budget_allocations_detail.csv", index=False))
    log.info("✅ Saved: outputs/budget_allocations_detail.csv")

    # ── Save report JSON
    funded_df = western[western["Trade_Spend_LKR"]>0]
    by_dist   = {
        d: {
            "total_spend_lkr":    int(g["Trade_Spend_LKR"].sum()),
            "outlet_count":       int(len(g)),
            "avg_spend":          round(float(g["Trade_Spend_LKR"].mean()), 2),
            "total_inc_volume":   round(float(g["incremental_volume"].sum()), 4),
        }
        for d, g in funded_df.groupby("Distributor_ID")
    }
    by_type = {}
    if "Outlet_Type" in funded_df.columns:
        by_type = {
            str(t): {
                "total_spend_lkr": int(g["Trade_Spend_LKR"].sum()),
                "outlet_count":    int(len(g)),
            }
            for t, g in funded_df.groupby("Outlet_Type")
        }

    report = {
        "total_budget_lkr":               int(budget),
        "total_allocated_lkr":            int(western["Trade_Spend_LKR"].sum()),
        "underspend_lkr":                 int(budget - western["Trade_Spend_LKR"].sum()),
        "outlets_considered":             int(len(western)),
        "outlets_funded":                 int(len(funded_df)),
        "outlets_unfunded":               int(len(western) - len(funded_df)),
        "total_projected_inc_volume":     round(float(western["incremental_volume"].sum()), 4),
        "budget_efficiency_vol_per_lkr":  round(float(
            western["incremental_volume"].sum() / max(western["Trade_Spend_LKR"].sum(), 1)
        ), 8),
        "solver_used":                    "closed_form_water_fill",
        "by_distributor":                 by_dist,
        "by_outlet_type":                 by_type,
        "sensitivity_analysis":           sens,
    }
    with open(OUTPUTS / "optimization_report.json", "w") as f:
        json.dump(report, f, indent=2)
    log.info("✅ Saved: outputs/optimization_report.json")

    log.info(f"\n⏱️  Phase 06 complete in {time.time()-t0:.2f}s")


if __name__ == "__main__":
    main()