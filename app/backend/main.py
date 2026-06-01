"""AXION — FastAPI Backend"""
import os
from dotenv import load_dotenv

# Load .env file BEFORE anything else
load_dotenv()

# Verify API key is loaded (for debugging)
if os.getenv("OPENROUTER_API_KEY"):
    print(f"[STARTUP] OPENROUTER_API_KEY loaded (starts with: {os.getenv('OPENROUTER_API_KEY')[:20]}...)")
else:
    print("[STARTUP] WARNING: OPENROUTER_API_KEY not found in .env")

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.backend.data_loader import get_data_loader
from app.backend.routes import outlets, predictions, budget, xai


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Load data once at startup."""
    get_data_loader()
    yield


app = FastAPI(title="AXION Outlet Intelligence API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(outlets.router,     prefix="/api/outlets")
app.include_router(predictions.router, prefix="/api/predictions")
app.include_router(budget.router,      prefix="/api/budget")
app.include_router(xai.router,         prefix="/api/xai")


@app.get("/")
def root():
    return {"status": "ok", "service": "AXION API"}


@app.get("/api/meta")
def meta():
    dl  = get_data_loader()
    df  = dl.outlets_df

    top_features = {}
    if dl.feature_importance:
        top_features = dict(
            sorted(dl.feature_importance.items(), key=lambda x: x[1], reverse=True)[:10]
        )

    return {
        "total_outlets":      int(len(df)),
        "provinces":          sorted(df["province"].dropna().unique().tolist()) if "province" in df.columns else [],
        "distributors":       sorted(df["Distributor_ID"].dropna().unique().tolist()) if "Distributor_ID" in df.columns else [],
        "outlet_types":       sorted(df["Outlet_Type"].dropna().unique().tolist()) if "Outlet_Type" in df.columns else [],
        "model_metrics":      dl.model_report,
        "feature_importance": top_features,
    }