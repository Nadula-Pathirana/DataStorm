# Outlet Latent Potential Engine

## Enterprise Codebase README.md

# Outlet Latent Potential Engine

## Enterprise Codebase for Data Storm 7.0 | Team Axion

---

## Project Overview

Outlet Latent Potential Engine is an end-to-end decision intelligence system for a leading beverage manufacturer in Sri Lanka. The system transforms historical sales data into actionable trade marketing strategies by:

1. **Predicting** the maximum monthly purchase potential for 20,000+ retail outlets
2. **Optimizing** LKR 5M promotional spend allocation across Western Province
3. **Explaining** predictions via AI-generated business narratives

### Core Business Problem Solved

Traditional trade spend allocation relies on **historical sales**, which hides opportunity. A busy corner shop with stockouts appears "low potential" and receives no budget. this uncovers **latent demand** using spatial intelligence (POIs, competition, footfall proxies) and machine learning.

---

## Repository Structure

```
project-root/
│
├── pipeline/                      # Core ETL + ML pipeline
│   ├── 01_bronze_ingestion.py    # Raw CSV → Parquet (immutable)
│   ├── 02_silver_cleaning.py     # Deep cleaning + anomaly flags
│   ├── 03_poi_scraping.py        # OpenStreetMap POI scraper (kumi-hardened)
│   ├── 04_gold_features.py       # Feature engineering + anti-leakage target
│   ├── 05_modeling.py            # 5-fold CV + Ridge/XGBoost/RF
│   └── 06_optimization.py        # Water-filling budget allocator
│
├── app/
│   ├── backend/                   # FastAPI REST API
│   │   ├── main.py
│   │   ├── data_loader.py
│   │   └── routes/
│   │       ├── outlets.py
│   │       ├── predictions.py
│   │       ├── budget.py
│   │       └── xai.py            # Llama 3.2 AI explainability
│   └── frontend/                  # React + Vite + Tailwind
│       └── src/
│
├── data/                          # Data directories (auto-created)
│   ├── raw/                       # Original CSVs (place here)
│   ├── bronze/                    # Immutable Parquet files
│   ├── silver/                    # Cleaned + merged data
│   ├── gold/                      # Feature-engineered data
│   └── rejected/                  # Quarantined bad records
│
├── models/                        # Serialized model + preprocessor
├── outputs/                       # Submission CSVs + reports
├── logs/                          # Pipeline audit logs
├── requirements.txt               # Python dependencies
└── .env                           # API keys (excluded from git)
```

---

## Prerequisites

### System Requirements
- Python 3.10 or higher
- Node.js 18+ and npm
- 8GB RAM minimum (16GB recommended for POI spatial indexing)

### API Keys Required
- **OpenRouter API key** (for Llama 3.2-based XAI explanations in web app)
  - Get free key from: https://openrouter.ai/keys
  - The free tier includes `meta-llama/llama-3.2-3b-instruct`

---

## Installation


### 1. Set Up Python Environment

```bash
# Create virtual environment
python -m venv venv

# Activate (Windows)
venv\Scripts\activate

# Activate (Mac/Linux)
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### 3. Set Up Environment Variables

Create a `.env` file in the project root:

```
OPENROUTER_API_KEY=YOUR_OPENROUTER_API_KEY
```

### 4. Place Raw Data Files

Copy the 5 CSV files into `data/raw/`:

- `transactions_history_final.csv`
- `outlet_master.csv`
- `outlet_coordinates.csv`
- `distributor_seasonality_details.csv`
- `holiday_list.csv`

### 5. Install Frontend Dependencies

```bash
cd app/frontend
npm install
cd ../..
```

---

## Running the Pipeline (Order Matters)

Execute these commands sequentially from the project root:

| Step | Command | Output | Est. Time |
|------|---------|--------|-----------|
| **Phase 01** (Bronze) | `python pipeline/01_bronze_ingestion.py` | Parquet files in `data/bronze/` | ~30 sec |
| **Phase 03** (POI Scraping) | `python pipeline/03_poi_scraping.py` | `poi_raw.parquet` | 5-15 min* |
| **Phase 02** (Silver) | `python pipeline/02_silver_cleaning.py` | Cleaned Parquet + JSON report | ~1 min |
| **Phase 04** (Gold) | `python pipeline/04_gold_features.py` | Feature table + proxy target | ~30 sec |
| **Phase 05** (Modeling) | `python pipeline/05_modeling.py` | Predictions CSV + model.pkl | ~2 min |
| **Phase 06** (Optimization) | `python pipeline/06_optimization.py` | Budget CSV + report | <1 sec |

*Phase 03 depends on network speed and Overpass API response times. The script includes retry logic and resume support.

### Parallel Execution Note

Phase 03 (POI scraping) can run simultaneously with Phase 01 and Phase 02. Only Phase 04 requires both Phase 02 and Phase 03 to be complete.

---

## Verification Checklist After Each Phase

| After Phase | Check This |
|-------------|-------------|
| Phase 01 | `data/bronze/` contains 5 `.parquet` files |
| Phase 03 | `data/bronze/poi_raw.parquet` exists and has >10,000 rows |
| Phase 02 | `data/silver/silver_cleaning_summary.json` exists |
| Phase 04 | `data/gold/final_model_input.parquet` has `proxy_target` column |
| Phase 05 | `outputs/teamname_predictions.csv` has no nulls |
| Phase 06 | `outputs/teamname_budget_allocations.csv` sum ≤ 5,000,000 |

---

## Running the Web Application

### Start Backend (FastAPI)

```bash
# From project root
uvicorn app.backend.main:app --reload --port 8000
```

Backend runs at: `http://localhost:8000`

Test with: `http://localhost:8000/api/meta`

### Start Frontend (React + Vite)

```bash
# From project root
cd app/frontend
npm run dev
```

Frontend runs at: `http://localhost:5173`

---

## Web App Features

| Page | URL | Functionality |
|------|-----|---------------|
| Dashboard | `/` | 4 KPI cards + prediction distribution chart + top 10 outlets |
| Outlet Explorer | `/outlets` | Filterable table (province, distributor, type, min potential) |
| Outlet Detail | `/outlets/:id` | Full metadata + SHAP drivers + **AI Explanation** button |
| Budget Optimizer | `/budget` | Western Province map (circles scaled by spend) + pie/bar charts |

### XAI Explainability Demo

1. Navigate to any outlet detail page
2. Click **"Generate AI Explanation"**
3. Llama 3.2 API returns a plain-English business explanation:
   - Why this outlet has its predicted potential
   - Which factors drive or limit performance
   - Recommended commercial action

---

## Dependencies

### Python (requirements.txt)

```
pandas>=2.0.0
numpy>=1.24.0
pyarrow>=14.0.0
fastparquet>=2023.10.0
scikit-learn>=1.3.0
xgboost>=2.0.0
scipy>=1.11.0
requests>=2.31.0
joblib>=1.3.0
fastapi>=0.104.0
uvicorn[standard]>=0.24.0
python-dotenv>=1.0.0
shap>=0.44.0
```

### Node.js (package.json - frontend)

```json
{
  "dependencies": {
    "react": "^18.2.0",
    "react-dom": "^18.2.0",
    "react-router-dom": "^6.20.0",
    "react-leaflet": "^4.2.0",
    "leaflet": "^1.9.0",
    "recharts": "^2.10.0",
    "axios": "^1.6.0",
    "tailwindcss": "^3.3.0"
  },
  "devDependencies": {
    "vite": "^5.0.0",
    "@vitejs/plugin-react": "^4.2.0"
  }
}
```

---

## Troubleshooting

| Issue | Solution |
|-------|----------|
| `FileNotFoundError: data/raw/...` | Place CSV files in `data/raw/` |
| POI scraping returns 504 timeout | Script auto-retries (15/30/45s delays). Wait or re-run. |
| `ModuleNotFoundError: xgboost` | Run `pip install xgboost` |
| CORS error on API calls | Check `app/backend/main.py` CORSMiddleware origins |
| OpenRouter API 401 error | Verify `OPENROUTER_API_KEY` in `.env` file |
| Llama 3.2 returns empty response | Check OpenRouter dashboard for rate limits (free tier has limits) |
| Parquet read error | Try `pip install fastparquet` as fallback engine |

---

## Key Technical Decisions (Documentation Reference)

| Decision | Rationale |
|----------|-----------|
| Bronze: read CSVs as strings | Preserve original data exactly; no accidental type casting |
| POI: kumi.systems endpoint | Faster + more reliable for Sri Lanka than default |
| POI: mini-batches (5 types each) | Prevents Overpass API timeouts/OOM errors |
| Target: `proxy_target` from spatial features | Prevents leakage from historical capped sales |
| Modeling: 5-fold CV (not single split) | Removes evaluation bias |
| Optimization: closed-form water-filling | <1 second vs minutes for scipy; guaranteed convergence |
| XAI: 60-min in-memory cache + Llama 3.2 | Zero cost via OpenRouter free tier; faster repeat views |

---

## Authors

**Team Axion** – Data Storm 7.0 Final Round

---

## License

This codebase is submitted for competition evaluation purposes.

