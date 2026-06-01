"""Routes: /api/outlets"""
import math
from fastapi import APIRouter, HTTPException, Query
from app.backend.data_loader import get_data_loader

router = APIRouter()

# Columns to include in list responses
LIST_COLS = [
    "Outlet_ID", "Outlet_Type", "Outlet_Size", "Cooler_Count",
    "Latitude", "Longitude", "Distributor_ID", "province",
    "Maximum_Monthly_Liters", "Trade_Spend_LKR",
    "potential_gap", "potential_score",
    "poi_influence_total", "competition_pressure", "spatial_potential_score",
]


def _clean(row: dict) -> dict:
    """Replace NaN / inf with None so FastAPI JSON serialiser never crashes."""
    out = {}
    for k, v in row.items():
        try:
            if v is None:
                out[k] = None
            elif isinstance(v, float) and (math.isnan(v) or math.isinf(v)):
                out[k] = None
            elif hasattr(v, "item"):          # numpy scalar → python native
                out[k] = v.item()
            else:
                out[k] = v
        except Exception:
            out[k] = None
    return out


@router.get("")
def list_outlets(
    province:      str | None = None,
    distributor:   str | None = None,
    outlet_type:   str | None = None,
    min_potential: float | None = None,
    has_budget:    bool  = False,
    limit:         int   = Query(default=500, le=2000),
    offset:        int   = 0,
):
    dl   = get_data_loader()
    df   = dl.filter_outlets(province, distributor, outlet_type,
                              min_potential, has_budget, limit, offset)
    cols = [c for c in LIST_COLS if c in df.columns]
    return [_clean(r) for r in df[cols].to_dict(orient="records")]


@router.get("/summary/stats")
def summary_stats():
    dl = get_data_loader()
    df = dl.outlets_df
    return {
        "total_outlets":          int(len(df)),
        "western_outlets":        int((df["province"] == "Western").sum()) if "province" in df.columns else 0,
        "avg_predicted_volume":   round(float(df["Maximum_Monthly_Liters"].mean()), 2) if "Maximum_Monthly_Liters" in df.columns else 0,
        "total_predicted_volume": round(float(df["Maximum_Monthly_Liters"].sum()),  2) if "Maximum_Monthly_Liters" in df.columns else 0,
        "avg_potential_gap":      round(float(df["potential_gap"].mean()), 2) if "potential_gap" in df.columns else 0,
        "outlets_with_budget":    int((df["Trade_Spend_LKR"] > 0).sum()) if "Trade_Spend_LKR" in df.columns else 0,
        "total_budget_allocated": int(df["Trade_Spend_LKR"].sum()) if "Trade_Spend_LKR" in df.columns else 0,
    }


# NOTE: this route MUST come after /summary/stats to avoid route shadowing
@router.get("/{outlet_id}")
def get_outlet(outlet_id: str):
    dl  = get_data_loader()
    row = dl.get_outlet(outlet_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Outlet not found")
    return _clean(row)
