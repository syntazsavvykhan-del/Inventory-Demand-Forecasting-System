# StockWise Intelligence — Full-Stack Demand Forecasting & Inventory Platform

StockWise Intelligence combines a responsive **Vite / Vanilla JS** SaaS dashboard with a **FastAPI + SQLite + Multi-Model ML Backend** supporting **XGBoost (Tweedie)**, **Random Forest**, **LightGBM (Tweedie)**, and **Linear Regression** demand forecasting, inventory `(s, Q)` policy simulation, reorder recommendations, and purchase order persistence.

---

## Architecture Overview

- **Frontend (`./`, port `5173`):** Multi-page dashboard (`Inventory`, `Overview`, `Demand Forecasting`, `Reorder Recommendations`, `Data Management`).
  - Local dev uses the `/api` proxy in [vite.config.js](vite.config.js) (`http://127.0.0.1:8000`).
  - Deployed builds read `VITE_API_BASE_URL` in [src/api.js](src/api.js).
- **Backend (`./backend`, port `8000`):** FastAPI service ([backend/src/api.py](backend/src/api.py)), SQLite persistence ([backend/stockwise.db](backend/stockwise.db)), ML engine ([backend/src/forecasting.py](backend/src/forecasting.py)), inventory simulation ([backend/src/simulation.py](backend/src/simulation.py)), and data pipeline ([backend/src/data_pipeline.py](backend/src/data_pipeline.py)).

---

## Local Development Setup

### 1. Start the Backend (FastAPI + SQLite)

```bash
cd backend
python -m pip install -r requirements.txt
python -m uvicorn src.api:app --host 127.0.0.1 --port 8000 --reload
```

- Interactive API docs: `http://127.0.0.1:8000/docs`
- SQLite database initializes automatically at `backend/stockwise.db` if missing.

### 2. Start the Frontend (Vite)

From the repository root:

```bash
npm install
npm run dev
```

Open `http://localhost:5173`. Leave `VITE_API_BASE_URL` unset locally so Vite proxies `/api/*` requests directly to `http://127.0.0.1:8000`.

### 3. Verify Build & Tests

```bash
# Frontend production bundle
npm run build

# Backend unit & integration tests
cd backend
python -m pytest -v
```

---

## Dataset Upload & Column Mapping

The **Data Management** page uploads `.csv`, `.xlsx`, and `.xls` files to `POST /api/upload`:

- **Required mapped fields:** `Date` (`date`), `SKU ID` (`sku`), and `Units Sold` (`units_sold` / `quantity`).
- **Optional mapped fields:** `Product Name`, `Current Stock` (updates matched SKU stock), `Unit Cost` (updates unit price), `Supplier ID`, `Lead Time`.
- Every uploaded SKU ID is validated against the active catalog (`stockwise.db` / `catalog.json`), synced to `daily_sales`, logged in the `imports` table, and triggers retraining and reloading of all four forecasting models (`lightgbm`, `random_forest`, `xgboost`, `linear_regression`).

---

## Production Deployment Guide

Because the backend persists SQLite writes (`stockwise.db`) and runs `lightgbm`, `xgboost`, `scikit-learn`, and `.joblib` artifacts, deploy **Frontend** and **Backend** as paired services:

### 1. Deploy Backend (Render / Railway / Fly.io)

- **Root Directory:** `backend`
- **Build Command:** `pip install -r requirements.txt`
- **Start Command:** `uvicorn src.api:app --host 0.0.0.0 --port $PORT`
- **Persistent Disk:** Attach a persistent volume so `stockwise.db`, uploaded datasets, and retrained `.joblib` models survive restarts.
- **Environment Variables (see `backend/.env.example`):**
  - `FRONTEND_ORIGINS=https://your-frontend.vercel.app` (comma-separated allowed browser origins)
  - Optional `FRONTEND_ORIGIN_REGEX=https://.*\.vercel\.app` for Vercel preview deployments

### 2. Deploy Frontend (Vercel)

- **Root Directory:** `.` (repository root)
- **Build Command:** `npm run build`
- **Output Directory:** `dist`
- **Environment Variables (see `.env.example`):**
  - `VITE_API_BASE_URL=https://your-backend-service.onrender.com`
