

#Web Application - Frontend

## Outlet Intelligence Dashboard for Data Storm 7.0 | Team Axion

---

## Overview

The Webapp Frontend is a React-based business intelligence dashboard that visualizes outlet-level sales potential predictions, trade spend allocations, and AI-generated explanations for a beverage manufacturer in Sri Lanka.

### Key Capabilities

| Capability | Description |
|------------|-------------|
| **Outlet Explorer** | Filter, search, and paginate through 20,000+ outlets |
| **Outlet Detail** | Deep-dive into any outlet with SHAP driver visualization |
| **AI Explainability** | One-click Llama 3.2-powered business explanations |
| **Budget Optimizer** | Leaflet map + charts showing LKR 5M allocation |
| **Dashboard** | KPI cards + prediction distribution + top 10 outlets |

### Tech Stack

| Layer | Technology |
|-------|------------|
| Framework | React 18 |
| Build Tool | Vite 5 |
| Styling | Tailwind CSS 3 |
| Routing | React Router v6 |
| Maps | Leaflet + react-leaflet |
| Charts | Recharts |
| HTTP Client | Axions |
| State | React Context (no Redux) |

---

## Prerequisites

### Backend Requirement

The FastAPI backend must be running at `http://localhost:8000` **before** starting the frontend.

Verify backend is ready:
```bash
curl http://localhost:8000/api/meta
# Should return JSON with total_outlets, provinces, etc.
```

### Node.js Version
- Node.js 18.x or higher
- npm 9.x or higher

---

## Installation

### 1. Navigate to Frontend Directory

```bash
cd app/frontend
```

### 2. Install Dependencies

```bash
npm install
```

This installs:
- `react`, `react-dom` – Core React
- `react-router-dom` – Navigation
- `react-leaflet`, `leaflet` – Interactive maps
- `recharts` – Charts (bar, pie, histogram)
- `axios` – API calls
- `tailwindcss` – Utility-first CSS
- `vite` – Fast dev server + build tool

### 3. Leaflet CSS (Manual Check)

Ensure Leaflet CSS is imported. Verify `src/main.jsx` or `src/App.jsx` contains:

```javascript
import 'leaflet/dist/leaflet.css';
```

If missing, add it to the main entry file.

---

## Running the Development Server

```bash
npm run dev
```

The application will be available at: **`http://localhost:5173`**

### Expected Console Output

```
  VITE v5.0.0  ready in 500 ms

  ➜  Local:   http://localhost:5173/
  ➜  Network: use --host to expose
  ➜  press h + enter to show help
```

---

## Building for Production

```bash
npm run build
```

Build artifacts are output to `dist/` directory.

### Preview Production Build

```bash
npm run preview
```

---

## API Integration

The frontend expects the following backend endpoints (all relative to `http://localhost:8000`):

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/api/meta` | GET | Global metadata (total outlets, provinces, etc.) |
| `/api/outlets` | GET | Filtered/paginated outlet list |
| `/api/outlets/{id}` | GET | Full outlet details + SHAP values |
| `/api/outlets/summary/stats` | GET | KPI cards data |
| `/api/predictions/distribution` | GET | Histogram bins for predictions |
| `/api/budget` | GET | Funded outlets with spend allocation |
| `/api/budget/summary` | GET | Budget KPI + breakdowns |
| `/api/xai/explain/{id}` | POST | Llama 3.2-generated explanation (via OpenRouter) |

### Axios Configuration

The API client is defined in `src/api.js`:

```javascript
import axios from 'axios';

const api = axios.create({
  baseURL: 'http://localhost:8000',
  timeout: 30000,
});

export default api;
```

---

## Project Structure

```
frontend/
│
├── public/                      # Static assets
│   └── leaflet/                 # Leaflet marker icons (if needed)
│
├── src/
│   ├── api.js                   # Axios instance + typed API functions
│   ├── App.jsx                  # Router + Sidebar + MetaContext
│   ├── main.jsx                 # Entry point + Tailwind import
│   ├── index.css                # Tailwind directives
│   │
│   ├── components/
│   │   ├── OutletMap.jsx        # Reusable Leaflet map component
│   │   ├── OutletTable.jsx      # Paginated data table
│   │   ├── OutletDetail.jsx     # Single outlet view (part of page)
│   │   ├── XAIPanel.jsx         # Llama 3.2 explanation button + display
│   │   └── BudgetView.jsx       # Budget breakdown charts
│   │
│   └── pages/
│       ├── Dashboard.jsx        # Landing page (KPIs + chart + top table)
│       ├── OutletExplorer.jsx   # Filterable + paginated outlet table
│       ├── OutletDetail.jsx     # Full drill-down with XAI
│       └── BudgetOptimizer.jsx  # Map + pie/bar charts + top 20 table
│
├── index.html                   # Vite entry HTML
├── package.json                 # Dependencies + scripts
├── vite.config.js               # Vite configuration
├── tailwind.config.js           # Tailwind theme + content paths
├── postcss.config.js            # PostCSS for Tailwind
└── README.md                    # This file
```

---

## Page-by-Page Guide

### Dashboard (`/`)

**Data Fetched:**
- `GET /api/outlets/summary/stats` → 4 KPI cards
- `GET /api/predictions/distribution` → Bar chart
- `GET /api/outlets?limit=10&sort_by=Maximum_Monthly_Liters` → Top 10 table
- `GET /api/meta` → Model metrics card

**KPI Cards Display:**
| Card | Data Source |
|------|-------------|
| Total Outlets Analyzed | `total_outlets` |
| Average Predicted Potential | `avg_predicted_volume` |
| Western Province Outlets Funded | `outlets_with_budget` |
| Total Promotional Budget Allocated | `total_budget_allocated` |

---

### Outlet Explorer (`/outlets`)

**Filters Available:**
- Province dropdown
- Distributor dropdown
- Outlet Type dropdown
- Min Potential (number input)
- Has Budget Allocation (checkbox)

**Pagination:** 50 rows per page

**Table Columns:**
| Column | Data Field |
|--------|------------|
| Outlet ID (link) | `Outlet_ID` |
| Type | `Outlet_Type` |
| Size | `Outlet_Size` |
| Province | `province` |
| Distributor | `Distributor_ID` |
| Predicted Volume (L) | `Maximum_Monthly_Liters` |
| Historical Avg (L) | `avg_monthly_volume_liters` |
| Potential Gap (L) | `potential_gap` |
| Budget Allocated (LKR) | `Trade_Spend_LKR` |

---

### Outlet Detail (`/outlets/:id`)

**Sections:**

1. **Header Badge** – "Supply Constrained" (amber) or "Normal" (green)
2. **Performance Panel** – 3 cards + comparison bar chart
3. **XAIPanel** – AI explanation button + display
4. **Spatial Signals** – Footfall score, competitor count, isolation score, top 3 POIs
5. **Budget Allocation** – Green info box if funded

**Data Fetched:** `GET /api/outlets/{id}` (includes all SHAP columns)

---

### Budget Optimizer (`/budget`)

**Data Fetched:**
- `GET /api/budget/summary` → KPI cards + distributor/type breakdowns
- `GET /api/budget` → Outlet list with coordinates for map

**Map Features:**
- Center: Sri Lanka Western Province (`lat: 6.9, lon: 79.95, zoom: 10`)
- Circle markers scaled by `Trade_Spend_LKR`
- Color coding:
  - Green (≥100K LKR)
  - Amber (50K–100K LKR)
  - Blue (<50K LKR)
- Popup on click: Outlet ID, Type, Allocated LKR, Predicted Volume

**Charts:**
- Left: Pie chart – Budget split by Distributor
- Right: Bar chart – Budget split by Outlet Type

**Top 20 Table:** Sorted descending by `Trade_Spend_LKR`

---

## XAIPanel Component (AI Explainability)

### Behavior

| State | UI |
|-------|-----|
| Initial | "Generate AI Explanation" button |
| Loading | Spinner + "Generating business intelligence..." |
| Success | Card with explanation text + top 5 drivers with colored impact bars |
| Error | Red error message |
| Cached | "Cached response" badge (if response.cached = true) |

### API Call

```
POST /api/xai/explain/{outlet_id}

Response:
{
  "outlet_id": "OUT_001",
  "explanation": "This outlet has high potential because...",
  "cached": false,
  "data_used": {
    "predicted_volume": 1250.5,
    "historical_avg": 480.2,
    "potential_gap": 770.3,
    "top_drivers": [...],
    "local_conditions": {...}
  }
}
```

---

## Styling Guide

### Color Palette (Dark-Navy Analytics Theme)

| Element | Color | Hex |
|---------|-------|-----|
| Background | Deep Navy | `#0A1628` |
| Primary Accent | Electric Blue | `#1E88E5` |
| Positive Signals | Emerald Green | `#00C853` |
| Warnings | Amber | `#FFB300` |
| Negative/Error | Red | `#E53935` |
| Text Primary | White | `#FFFFFF` |
| Text Secondary | Gray-400 | `#9CA3AF` |

### Tailwind Configuration

```javascript
// tailwind.config.js
module.exports = {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        navy: "#0A1628",
        electric: "#1E88E5",
        emerald: "#00C853",
        amber: "#FFB300",
      },
      fontFamily: {
        sans: ["Inter", "system-ui", "sans-serif"],
        mono: ["JetBrains Mono", "monospace"],
      },
    },
  },
};
```

### Google Fonts (Add to `index.html`)

```html
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet">
```

---

## Number Formatting Standards

| Data Type | Format | Example |
|-----------|--------|---------|
| Volume (liters) | 1 decimal + "L" | `1,250.5 L` |
| LKR Values | Commas + "LKR" prefix | `LKR 125,500` |
| Percentages | 1 decimal + "%" | `45.3%` |
| Footfall Score | 2 decimals (0–1 scale) | `0.67` |

---

## Error Handling

All pages implement three-state rendering:

```jsx
if (loading) return <Spinner />;
if (error) return <ErrorCard message={error.message} />;
if (!data || data.length === 0) return <EmptyState />;
return <DataDisplay data={data} />;
```

### Spinner Component (Pure CSS)

```css
.spinner {
  border: 3px solid rgba(255,255,255,0.1);
  border-top-color: #1E88E5;
  border-radius: 50%;
  width: 40px;
  height: 40px;
  animation: spin 0.8s linear infinite;
}
```

---

## Troubleshooting

| Issue | Solution |
|-------|----------|
| Map tiles not loading | Ensure internet access + Leaflet CSS imported |
| API calls failing with CORS | Check backend CORSMiddleware allows `http://localhost:5173` |
| Blank page after `npm run dev` | Check browser console for errors; verify all imports |
| Markers not showing on map | Import Leaflet CSS in `main.jsx` |
| XAI button does nothing | Verify backend is running + `OPENROUTER_API_KEY` set in `.env` |
| AI explanation is slow | Llama 3.2 on OpenRouter free tier may take 5-10 seconds first call |
| Tailwind classes not applying | Run `npm run build` or restart dev server |

---

## Available Scripts

| Command | Action |
|---------|--------|
| `npm run dev` | Start development server (port 5173) |
| `npm run build` | Production build to `dist/` |
| `npm run preview` | Preview production build locally |
| `npm run lint` | Run ESLint (if configured) |

---

## Environment Variables (Optional)

Create `.env` in `app/frontend/` to override API URL:

```
VITE_API_URL=http://localhost:8000
```

Then in `api.js`:
```javascript
const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000';
```

---

## Browser Support

| Browser | Version |
|---------|---------|
| Chrome | 90+ |
| Firefox | 88+ |
| Edge | 90+ |
| Safari | 14+ |

---

## Related Documentation

- [Backend README](../backend/README.md) – FastAPI setup
- [Pipeline Documentation](../../README.md) – Full ETL pipeline
- [Methodology Paper](../../docs/methodology.pdf) – Technical deep dive

---

## Authors

**Team Axion** – Data Storm 7.0 Final Round

---

## License

Competition submission – internal use only.
