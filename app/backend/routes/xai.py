"""Routes: /api/xai — AI explanation via OpenRouter (Free)"""
import math, os, time
import httpx
from fastapi import APIRouter, HTTPException
from app.backend.data_loader import get_data_loader

router = APIRouter()
_cache: dict = {}
CACHE_TTL = 3600

def _f(v, d=0.0):
    try:
        f = float(v)
        return d if (math.isnan(f) or math.isinf(f)) else f
    except Exception:
        return d

def _build_prompt(row: dict, shap_cols: list):

    drivers = []

    for c in shap_cols:
        val = _f(row.get(c))
        drivers.append(f"{c.replace('shap_', '')}: {val:.4f}")

    driver_text = "\n".join(drivers[:10])

    return f"""
You are a Senior FMCG Analytics Consultant.

Generate a detailed outlet intelligence report.

OUTLET INFORMATION
------------------
Outlet ID: {row.get("Outlet_ID")}
Outlet Type: {row.get("Outlet_Type")}
Outlet Size: {row.get("Outlet_Size")}
Province: {row.get("province")}
Distributor: {row.get("Distributor_ID")}

PREDICTIONS
-----------
Predicted Potential: {_f(row.get("Maximum_Monthly_Liters")):.0f} liters

SPATIAL SIGNALS
---------------
Spatial Potential Score: {_f(row.get("spatial_potential_score")):.2f}
POI Influence: {_f(row.get("poi_influence_total")):.2f}
Competitors Within 1km: {int(_f(row.get("comp_1km")))}
Competition Pressure: {_f(row.get("competition_pressure")):.2f}

MARKETING
---------
Allocated Budget: {int(_f(row.get("Trade_Spend_LKR"))):,} LKR

MODEL DRIVERS
-------------
{driver_text}

Write the report in the following sections:

1. Explain why this outlet has this sales potential (mention location and outlet type)

2. Describe the top factors helping or limiting this outlet (use the numbers above)

3. Give one specific recommendation for January 2026

Use bullet points.
Be detailed.
use 100 words for one pragraph include ony one pragraph to each point thats enough for all the output
Use business language suitable for senior management.
"""

@router.post("/explain/{outlet_id}")
async def explain(outlet_id: str):
    cached = _cache.get(outlet_id)
    if cached and (time.time() - cached["ts"]) < CACHE_TTL:
        return {**cached["data"], "cached": True}

    api_key = os.getenv("OPENROUTER_API_KEY", "")
    if not api_key:
        raise HTTPException(503, detail="XAI unavailable: OPENROUTER_API_KEY not set in .env file")

    dl = get_data_loader()
    row = dl.get_outlet(outlet_id)
    if row is None:
        raise HTTPException(404, detail="Outlet not found")

    prompt = _build_prompt(row, dl.shap_cols)

    try:
        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.post(
                "https://openrouter.ai/api/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": "meta-llama/llama-3.2-3b-instruct",
                    "messages": [{"role": "user", "content": prompt}],
                    "max_tokens": 4000,
                }
            )
    except httpx.RequestError as e:
        raise HTTPException(502, detail=f"Cannot reach OpenRouter API: {e}")

    if resp.status_code != 200:
        raise HTTPException(502, detail=f"OpenRouter error {resp.status_code}: {resp.text[:300]}")

    explanation = resp.json()["choices"][0]["message"]["content"]

    sc = dl.shap_cols
    if sc:
        drivers = [{"feature": c.replace("shap_",""), "impact": round(_f(row.get(c)),4)}
                   for c in sc if row.get(c) is not None]
    else:
        drivers = [
            {"feature": "spatial_potential_score", "impact": round(_f(row.get("spatial_potential_score")),4)},
            {"feature": "competition_pressure",    "impact": round(-_f(row.get("competition_pressure")),4)},
            {"feature": "poi_influence_total",     "impact": round(_f(row.get("poi_influence_total")),4)},
        ]
    drivers.sort(key=lambda x: abs(x["impact"]), reverse=True)

    result = {
        "outlet_id":   outlet_id,
        "explanation": explanation,
        "cached":      False,
        "data_used": {
            "predicted_volume": round(_f(row.get("Maximum_Monthly_Liters")),2),
            "trade_spend_lkr":  int(_f(row.get("Trade_Spend_LKR",0))),
            "top_drivers":      drivers[:5],
        },
    }
    _cache[outlet_id] = {"data": result, "ts": time.time()}
    return result