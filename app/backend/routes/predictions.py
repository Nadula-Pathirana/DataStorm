"""Routes: /api/predictions"""
import math
import numpy as np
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
def all_predictions(province: str = None, distributor: str = None):
    dl = get_data_loader()
    df = dl.outlets_df.copy()
    if province and "province" in df.columns:
        df = df[df["province"].str.lower() == province.lower()]
    if distributor and "Distributor_ID" in df.columns:
        df = df[df["Distributor_ID"] == distributor]
    cols = [c for c in ["Outlet_ID","Maximum_Monthly_Liters","potential_gap",
                         "province","Distributor_ID"] if c in df.columns]
    return [{k: _safe(v) for k, v in r.items()} for r in df[cols].to_dict(orient="records")]


@router.get("/distribution")
def prediction_distribution():
    dl   = get_data_loader()
    df   = dl.outlets_df
    if "Maximum_Monthly_Liters" not in df.columns:
        return []
    vals          = df["Maximum_Monthly_Liters"].dropna()
    counts, edges = np.histogram(vals, bins=10)
    return [
        {
            "bin_label": f"{edges[i]:.0f}-{edges[i+1]:.0f}L",
            "count":     int(counts[i]),
            "min":       round(float(edges[i]),   2),
            "max":       round(float(edges[i+1]), 2),
        }
        for i in range(len(counts))
    ]
