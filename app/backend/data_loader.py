"""
AXION — Data Loader
Loads all pre-computed pipeline outputs at startup.
Singleton pattern: data is read once and reused by all routes.
"""
import json
import logging
import math
from pathlib import Path

import numpy as np
import pandas as pd

log = logging.getLogger(__name__)

# ── Paths (resolved from this file's location: app/backend/)
BASE    = Path(__file__).resolve().parents[2]   # project root
OUTPUTS = BASE / "outputs"
SILVER  = BASE / "data" / "silver"
GOLD    = BASE / "data" / "gold"
BRONZE  = BASE / "data" / "bronze"
MODELS  = BASE / "models"


# ── Safe readers (never crash, just warn) ──────────────────────
def _parquet(path: Path, label: str) -> pd.DataFrame:
    if not path.exists():
        log.warning(f"[DataLoader] {label} not found: {path}")
        return pd.DataFrame()
    try:
        return pd.read_parquet(path)
    except Exception as e:
        log.warning(f"[DataLoader] Cannot read {label}: {e}")
        return pd.DataFrame()


def _csv(path: Path, label: str) -> pd.DataFrame:
    if not path.exists():
        log.warning(f"[DataLoader] {label} not found: {path}")
        return pd.DataFrame()
    try:
        return pd.read_csv(path)
    except Exception as e:
        log.warning(f"[DataLoader] Cannot read {label}: {e}")
        return pd.DataFrame()


def _json(path: Path, label: str) -> dict:
    if not path.exists():
        log.warning(f"[DataLoader] {label} not found: {path}")
        return {}
    try:
        return json.loads(path.read_text())
    except Exception as e:
        log.warning(f"[DataLoader] Cannot read {label}: {e}")
        return {}


def _province(dist_id) -> str:
    if not isinstance(dist_id, str):
        return "Unknown"
    u = dist_id.upper()
    if "_NW_" in u: return "North-Western"
    if "_W_"  in u: return "Western"
    if "_C_"  in u: return "Central"
    if "_S_"  in u: return "Southern"
    return "Unknown"


# ── DataLoader class ───────────────────────────────────────────
class DataLoader:
    def __init__(self):
        log.info("[DataLoader] Loading data sources...")

        # 1. Raw sources
        preds   = _csv(OUTPUTS / "teamname_predictions.csv",       "predictions")
        budget  = _csv(OUTPUTS / "budget_allocations_detail.csv",  "budget_detail")
        gold    = _parquet(GOLD   / "final_model_input.parquet",   "gold")
        master  = _parquet(SILVER / "master_merged.parquet",       "master_merged")
        coords  = _parquet(BRONZE / "coordinates.parquet",         "coordinates")
        shap_df = _parquet(MODELS / "shap_values.parquet",         "shap_values")

        self.feature_importance = _json(MODELS / "feature_importance.json",      "feature_importance")
        self.model_report       = _json(MODELS / "model_evaluation_report.json", "model_report")

        # 2. Start from predictions (20 000 outlets guaranteed)
        if preds.empty:
            log.error("predictions CSV missing — API will return empty data!")
            df = pd.DataFrame(columns=["Outlet_ID", "Maximum_Monthly_Liters"])
        else:
            df = preds.copy()
            df["Maximum_Monthly_Liters"] = df["Maximum_Monthly_Liters"].clip(lower=0)

        # 3. Distributor_ID from master_merged
        if not master.empty and "Distributor_ID" in master.columns:
            dist_map = master[["Outlet_ID", "Distributor_ID"]].drop_duplicates("Outlet_ID")
            df = df.merge(dist_map, on="Outlet_ID", how="left")

        # 4. Outlet metadata from gold (Outlet_Type, Outlet_Size, Cooler_Count, spatial scores)
        if not gold.empty:
            keep = [c for c in gold.columns if c != "proxy_target"]
            gold_slim = gold[keep].drop_duplicates("Outlet_ID")
            # merge carefully — avoid duplicate lat/lon columns
            new_cols = [c for c in gold_slim.columns
                        if c == "Outlet_ID" or c not in df.columns]
            df = df.merge(gold_slim[new_cols], on="Outlet_ID", how="left")

        # 5. Fill coordinates from bronze if missing
        if not coords.empty:
            if "Latitude" not in df.columns:
                df = df.merge(
                    coords[["Outlet_ID", "Latitude", "Longitude"]].drop_duplicates("Outlet_ID"),
                    on="Outlet_ID", how="left"
                )

        # 6. Budget columns from detail CSV
        if not budget.empty:
            b_cols = [c for c in ["Outlet_ID", "Trade_Spend_LKR", "incremental_volume",
                                   "roi_vol_per_lkr", "potential_score", "eligible"]
                      if c in budget.columns]
            df = df.merge(budget[b_cols].drop_duplicates("Outlet_ID"),
                          on="Outlet_ID", how="left")

        # 7. Defaults for missing columns
        for col, default in [
            ("Trade_Spend_LKR",    0),
            ("incremental_volume", 0.0),
            ("roi_vol_per_lkr",    0.0),
        ]:
            if col not in df.columns:
                df[col] = default
            else:
                df[col] = df[col].fillna(default)

        if "potential_score" not in df.columns:
            df["potential_score"] = df.get("Maximum_Monthly_Liters",
                                           pd.Series(0, index=df.index)).fillna(0)
        else:
            df["potential_score"] = df["potential_score"].fillna(0)

        # 8. Derived columns
        if "Distributor_ID" in df.columns:
            df["province"] = df["Distributor_ID"].apply(_province)
        else:
            df["province"] = "Unknown"

        df["potential_gap"] = df["potential_score"].fillna(0)

        # 9. SHAP values
        self._shap_cols: list[str] = []
        if not shap_df.empty and "Outlet_ID" in shap_df.columns:
            shap_cols = [c for c in shap_df.columns if c.startswith("shap_")]
            if shap_cols:
                df = df.merge(shap_df[["Outlet_ID"] + shap_cols].drop_duplicates("Outlet_ID"),
                              on="Outlet_ID", how="left")
                self._shap_cols = shap_cols
                log.info(f"[DataLoader] Loaded {len(shap_cols)} SHAP columns.")
            else:
                log.info("[DataLoader] shap_values.parquet has no shap_ columns — XAI will use spatial features.")
        else:
            log.info("[DataLoader] No shap_values.parquet — XAI will use spatial features.")

        self.outlets_df = df
        log.info(f"[DataLoader] Ready — {len(df):,} outlets, {len(df.columns)} columns.")

    # ── Query helpers ──────────────────────────────────────────

    def get_outlet(self, outlet_id: str) -> dict | None:
        row = self.outlets_df[self.outlets_df["Outlet_ID"] == outlet_id]
        if row.empty:
            return None
        # Replace NaN/inf with None for JSON safety
        return {
            k: (None if (isinstance(v, float) and (math.isnan(v) or math.isinf(v))) else v)
            for k, v in row.iloc[0].to_dict().items()
        }

    def filter_outlets(self,
                        province:      str | None = None,
                        distributor:   str | None = None,
                        outlet_type:   str | None = None,
                        min_potential: float | None = None,
                        has_budget:    bool = False,
                        limit:         int = 500,
                        offset:        int = 0) -> pd.DataFrame:
        df = self.outlets_df
        if province and "province" in df.columns:
            df = df[df["province"].str.lower() == province.lower()]
        if distributor and "Distributor_ID" in df.columns:
            df = df[df["Distributor_ID"] == distributor]
        if outlet_type and "Outlet_Type" in df.columns:
            df = df[df["Outlet_Type"].str.lower() == outlet_type.lower()]
        if min_potential is not None and "Maximum_Monthly_Liters" in df.columns:
            df = df[df["Maximum_Monthly_Liters"] >= min_potential]
        if has_budget and "Trade_Spend_LKR" in df.columns:
            df = df[df["Trade_Spend_LKR"] > 0]
        return df.iloc[offset: offset + limit].copy()

    @property
    def shap_cols(self) -> list[str]:
        return self._shap_cols


# ── Singleton ──────────────────────────────────────────────────
_instance: DataLoader | None = None


def get_data_loader() -> DataLoader:
    global _instance
    if _instance is None:
        _instance = DataLoader()
    return _instance
