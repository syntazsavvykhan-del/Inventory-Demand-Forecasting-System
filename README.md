# Demand Forecasting & Inventory Reorder Optimization API

Production-grade demand forecasting and replenishment management service built with **Retail Data Pipeline**, **LightGBM (Tweedie Objective)**, **SQLite (StockWise DB)**, and **FastAPI**.

---

## 🌟 Key Features

1. **SQLite Database Layer (`src/database.py` - `stockwise.db`)**:
   - **`catalog` Table**: SKU metadata, price, current stock, lead time, min order quantity.
   - **`daily_sales` Table**: Continuous daily SKU sales history with indexes on `(sku_id, date)`.
   - **`purchase_orders` Table**: Persistent purchase orders (POs) with quantities, costs, lead time dates, and statuses.

2. **Retail Data Pipeline (`src/data_pipeline.py`)**:
   - Ingests raw transactions from `data/raw/*.csv` with mixed datetime formats, missing fields, returns, and whitespace.
   - Standardizes disparate date formats to `YYYY-MM-DD`.
   - Aggregates daily demand into a continuous matrix, filling zero-sale days with `0.0`.
   - Saves clean matrix to `data/processed_daily_sales.csv`.

3. **LightGBM Demand Model with Tweedie Objective (`src/forecasting.py`)**:
   - Objective: `tweedie` with variance power $p = 1.5$.
   - **Lag Features**: `lag_1`, `lag_7`, `lag_14`, `lag_28`.
   - **Rolling Statistics**: 7, 14, and 28-day rolling means and 7-day rolling std (`shift(1)` to strictly avoid target leakage).
   - **Chronological Split**: Holds out 60 days of historical data for out-of-sample testing.
   - **Multi-Horizon Forecasting**: Native recursive multi-step forecasting for **7, 14, 30, 60, and 90-day horizons** with **95% Confidence Intervals** ($Z = 1.96$) accounting for step-dependent uncertainty.

4. **FastAPI Endpoints (`src/api.py`)**:
   - `GET /api/catalog`: List catalog items with stock levels, pricing, and 30-day demand velocity.
   - `GET /api/forecast/{sku_id}`: Multi-step demand forecast (supports 7, 14, 30, 60, 90-day horizons) with 95% confidence intervals.
   - `GET /api/reorder`: Supply chain safety stock, reorder point (ROP), urgency, and suggested replenishment quantities.
   - `POST /api/reorder`: Place replenishment orders and **save generated Purchase Orders (POs) directly into SQLite (`stockwise.db`)**.
   - `GET /api/orders`: Query historical Purchase Orders stored in SQLite.
   - `GET /api/health`: Health status, SQLite database connection info, and model metrics.
   - `POST /api/upload`: Process an uploaded CSV, retrain all four forecasting models, and reload them in memory.
   - `POST /api/retrain`: Retrain all four forecasting models from the current processed dataset.
   - Interactive Swagger docs at `http://127.0.0.1:8000/docs`.

---

## 📁 Project Structure

```
backend/
├── stockwise.db                          # SQLite Database (Catalog, Sales, POs)
├── data/
│   ├── raw/
│   │   └── retail_transactions_raw.csv   # Raw retail transaction logs
│   ├── catalog.json                      # Catalog items and inventory parameters
│   └── processed_daily_sales.csv         # Continuous daily SKU sales matrix (0-filled)
├── models/
│   ├── lgbm_tweedie_model.joblib         # Serialized trained LightGBM model
│   └── model_metadata.json               # Feature names, importances, and evaluation metrics
├── src/
│   ├── __init__.py
│   ├── database.py                       # SQLite database schema, connections, and CRUD operations
│   ├── data_pipeline.py                  # Ingestion, cleaning, date standardization, daily matrix
│   ├── forecasting.py                    # Feature engineering, chronological split, LightGBM model
│   └── api.py                            # FastAPI application and endpoint routers
├── tests/
│   └── test_forecasting_and_api.py       # Pytest test suite (18 passing tests)
├── requirements.txt
└── README.md
```

---

## 🚀 Getting Started

### 1. Requirements

- Python 3.10+
- Dependencies: `pandas`, `numpy`, `scikit-learn`, `lightgbm`, `fastapi`, `uvicorn`, `joblib`

```bash
pip install -r requirements.txt
```

### 2. Initialize Database & Run Pipeline

```bash
python src/data_pipeline.py
python src/database.py
```

### 3. Train Forecasting Model

```bash
python src/forecasting.py
```

### 4. Run the FastAPI Server

```bash
python -m uvicorn src.api:app --host 127.0.0.1 --port 8000 --reload
```

### Frontend development access

The API accepts browser requests from Vite's local development and preview servers
(`http://localhost:5173`, `http://127.0.0.1:5173`, `http://localhost:4173`, and
`http://127.0.0.1:4173`). For another frontend host, set `FRONTEND_ORIGINS` to a
comma-separated list of allowed origins before starting Uvicorn.

---

## 📡 API Reference

### 1. Catalog Endpoint
- **URL**: `GET /api/catalog`
- **Query Params** (optional): `category`, `search`

### 2. Demand Forecast Endpoint (7, 14, 30, 60, 90-Day Horizons & 95% CI)
- **URL**: `GET /api/forecast/{sku_id}`
- **Query Params**: `horizon_days` (supported: `7`, `14`, `30`, `60`, `90`), `model` (one of `lightgbm`, `random_forest`, `xgboost`, `linear_regression`; defaults to `lightgbm`)
- **Sample Call**:
  ```bash
  curl "http://127.0.0.1:8000/api/forecast/SKU-1001?horizon_days=30&model=xgboost"
  ```
- **Response**:
  ```json
  {
    "sku_id": "SKU-1001",
    "product_name": "UltraBook Pro 15-inch",
    "horizon_days": 30,
    "confidence_level": 0.95,
    "total_predicted_demand": 156.29,
    "avg_daily_demand": 5.21,
    "daily_forecast": [
      {
        "date": "2026-11-16",
        "day_of_week": "Monday",
        "predicted_demand": 4.37,
        "lower_ci_95": 0.0,
        "upper_ci_95": 11.16
      }
    ]
  }
  ```

### 3. Inventory Reorder & Purchase Order Persistence
- **URL**: `POST /api/reorder`
- **Body**:
  ```json
  {
    "sku_id": "SKU-1004",
    "order_quantity": 15,
    "notes": "Replenishment order for curved monitor"
  }
  ```
- **Response**:
  ```json
  {
    "order_id": "PO-20261115-7D406E",
    "sku_id": "SKU-1004",
    "product_name": "34-inch Curved 4K Monitor",
    "order_quantity": 15,
    "unit_price": 549.99,
    "total_cost": 8249.85,
    "lead_time_days": 10,
    "placed_at": "2026-11-15T22:27:26.123456",
    "estimated_delivery_date": "2026-11-25",
    "reorder_status_before": "CRITICAL",
    "projected_stock_after": 24,
    "status": "CONFIRMED",
    "saved_to_db": true,
    "notes": "Replenishment order for curved monitor"
  }
  ```

### 4. Retrieve Purchase Orders from SQLite
- **URL**: `GET /api/orders`
- **Query Params** (optional): `sku_id`, `limit`

### 5. Inventory policy backtest
- **URL**: `GET /api/backtest`
- **Query Params**: `sku_id` (required), `service_level`, `lead_time_days`, `moq`, `include_daily_series`

---

## 🧪 Testing

Run automated tests:

```bash
python -m pytest tests/test_forecasting_and_api.py -v
```
