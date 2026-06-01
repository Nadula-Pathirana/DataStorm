"""Routes: /api/budget"""
import math
from fastapi import APIRouter
from app.backend.data_loader import get_data_loader

router = APIRouter()


def _safe(v):
    if v is None: return None
    try:
        if isinstance(v, float) and (math.isnan(v) or math.isinf(v)): return None
        if hasattr(v, "item"): return v.item()
    except Exception:
        pass
    return v


@router.get("")
def budget_allocations():
    dl = get_data_loader()
    df = dl.outlets_df
    if "Trade_Spend_LKR" not in df.columns:
        return []
    funded = df[df["Trade_Spend_LKR"] > 0].copy()
    cols   = [c for c in ["Outlet_ID","Outlet_Type","Outlet_Size","Distributor_ID",
                           "province","Latitude","Longitude","Trade_Spend_LKR",
                           "Maximum_Monthly_Liters","potential_gap","incremental_volume"]
              if c in funded.columns]
    funded = funded[cols].sort_values("Trade_Spend_LKR", ascending=False)
    return [{k: _safe(v) for k, v in r.items()} for r in funded.to_dict(orient="records")]


@router.get("/summary")
def budget_summary():
    dl = get_data_loader()
    df = dl.outlets_df
    if "Trade_Spend_LKR" not in df.columns:
        return {"total_budget": 5_000_000, "total_allocated": 0, "outlets_funded": 0}
    funded = df[df["Trade_Spend_LKR"] > 0]
    by_dist, by_type = {}, {}
    if "Distributor_ID" in funded.columns:
        for d, g in funded.groupby("Distributor_ID"):
            by_dist[str(d)] = {"total_spend": int(g["Trade_Spend_LKR"].sum()), "outlet_count": int(len(g))}
    if "Outlet_Type" in funded.columns:
        for t, g in funded.groupby("Outlet_Type"):
            by_type[str(t)] = {"total_spend": int(g["Trade_Spend_LKR"].sum()), "outlet_count": int(len(g))}
    return {
        "total_budget":    5_000_000,
        "total_allocated": int(funded["Trade_Spend_LKR"].sum()),
        "outlets_funded":  int(len(funded)),
        "by_distributor":  by_dist,
        "by_outlet_type":  by_type,
    }
