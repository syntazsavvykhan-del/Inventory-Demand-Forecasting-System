"""FastAPI application for demand forecasting and inventory management.

Provides endpoints for health checks, catalog retrieval, forecasts, benchmarks,
reorder suggestions, backtesting, CSV upload, and model retraining.
"""

from __future__ import annotations
from fastapi import FastAPI, HTTPException, Query, UploadFile, File, status
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

import logging
import os
from src.database import (
    init_db,
    get_catalog_items,
    save_purchase_order,
    get_purchase_orders,
    get_purchase_order_by_id,
    DEFAULT_DB_PATH,
)
from src.simulation import backtest_inventory
from src.data_pipeline import run_pipeline

# ---------------------------------------------------------------------------
# Logging configuration
# ---------------------------------------------------------------------------
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Application setup
# ---------------------------------------------------------------------------
SUPPORTED_HORIZONS = [7, 14, 30, 60, 90]
DEFAULT_FRONTEND_ORIGINS = (
    "https://inventory-demand-forecasting-system-bay.vercel.app",
    "https://inventory-demand-forecasting-sys-syntaxsavvykhan-4222s-projects.vercel.app",
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:4173",
    "http://127.0.0.1:4173",
)


# ---------------------------------------------------------------------------
# Logging configuration
# ---------------------------------------------------------------------------
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Application setup
# ---------------------------------------------------------------------------
SUPPORTED_HORIZONS = [7, 14, 30, 60, 90]
DEFAULT_FRONTEND_ORIGINS = (
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:4173",
    "http://127.0.0.1:4173",
)


def _get_frontend_origins() -> List[str]:
    """Return configured browser origins, falling back to local Vite hosts."""
    configured = os.getenv("FRONTEND_ORIGINS", "")
    origins = [origin.strip().rstrip("/") for origin in configured.split(",") if origin.strip()]
    return origins or list(DEFAULT_FRONTEND_ORIGINS)

# Initialize DB (seed if empty)
init_db(seed_if_empty=True)

app = FastAPI(
    title="Demand Forecasting & Inventory Reorder API",
    description=(
        "Production‑grade demand forecasting backend powered by LightGBM with Tweedie loss "
        "and automated safety‑stock / reorder‑point planning."
    ),
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=_get_frontend_origins(),
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------------------------------------------------------------------
# Pydantic models
# ---------------------------------------------------------------------------
class CatalogItem(BaseModel):
    sku_id: str = Field(..., examples=["SKU-1001"])
    name: str = Field(..., examples=["UltraBook Pro 15-inch"])
    category: str = Field(..., examples=["Laptops"])
    unit_price: float = Field(..., examples=[1299.99])
    current_stock: int = Field(..., examples=[14])
    lead_time_days: int = Field(..., examples=[7])
    min_order_qty: int = Field(..., examples=[10])
    avg_daily_sales_30d: float = Field(..., examples=[5.8])
    suggested_reorder_point: float = Field(..., examples=[58.0])

class DailyForecastItem(BaseModel):
    date: str
    day_of_week: str
    predicted_demand: float
    lower_ci_95: float
    upper_ci_95: float
    lower_ci_90: Optional[float] = None
    upper_ci_90: Optional[float] = None

class ForecastResponse(BaseModel):
    sku_id: str
    product_name: str
    category: str
    unit_price: float
    current_stock: int
    forecast_start_date: str
    forecast_end_date: str
    horizon_days: int
    confidence_level: float = 0.95
    total_predicted_demand: float
    avg_daily_demand: float
    model_objective: str
    model_tweedie_power: Optional[float] = None
    daily_forecast: List[DailyForecastItem]
    model_used: str

class ReorderItemRecommendation(BaseModel):
    sku_id: str
    product_name: str
    category: str
    unit_price: float
    current_stock: int
    lead_time_days: int
    service_level: float
    avg_daily_demand: float
    expected_lead_time_demand: float
    safety_stock: float
    reorder_point: float
    target_stock: float
    suggested_order_qty: int
    estimated_order_cost: float
    min_order_qty: int
    reorder_status: str
    urgency: str
    action_recommendation: str
    days_of_stock_remaining: float

class ReorderSummaryResponse(BaseModel):
    total_skus_evaluated: int
    critical_count: int
    reorder_now_count: int
    low_stock_count: int
    healthy_count: int
    total_suggested_reorder_cost: float
    items: List[ReorderItemRecommendation]

class OrderPlacementRequest(BaseModel):
    sku_id: str
    order_quantity: Optional[int] = None
    service_level: Optional[float] = Field(0.95, ge=0.5, le=0.999)
    notes: Optional[str] = None

class OrderPlacementResponse(BaseModel):
    order_id: str
    sku_id: str
    product_name: str
    order_quantity: int
    unit_price: float
    total_cost: float
    lead_time_days: int
    placed_at: str
    estimated_delivery_date: str
    reorder_status_before: str
    projected_stock_after: int
    status: str = "CONFIRMED"
    saved_to_db: bool = True
    notes: Optional[str] = None
    message: str


class PurchaseOrderRecord(BaseModel):
    order_id: str
    sku_id: str
    product_name: str
    order_quantity: int
    unit_price: float
    total_cost: float
    lead_time_days: int
    placed_at: str
    estimated_delivery_date: str
    reorder_status_before: Optional[str] = None
    projected_stock_after: int
    status: str
    notes: Optional[str] = None
    created_at: Optional[str] = None

# ---------------------------------------------------------------------------
# Helper utilities
# ---------------------------------------------------------------------------
def _engine() -> ForecastEngine:
    """Return a singleton ForecastEngine instance."""
    return ForecastEngine.get_instance()

# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------
@app.get("/api/health", tags=["General"])
def health_check():
    engine = _engine()
    db_exists = DEFAULT_DB_PATH.exists()
    total_pos = len(get_purchase_orders(limit=1000))
    return {
        "status": "healthy",
        "timestamp": datetime.now().isoformat(),
        "database": {
            "sqlite_path": str(DEFAULT_DB_PATH),
            "exists": db_exists,
            "total_purchase_orders_recorded": total_pos,
        },
        "model_metadata": engine.metadata,
        "supported_forecast_horizons": SUPPORTED_HORIZONS,
        "sku_count": len(engine.catalog),
    }

@app.get("/api/catalog", response_model=List[CatalogItem], tags=["Catalog"])
def get_catalog(
    category: Optional[str] = Query(None, description="Filter by category (case‑insensitive)"),
    search: Optional[str] = Query(None, description="Search by SKU ID or product name"),
):
    engine = _engine()
    items = engine.get_catalog_list()
    if category:
        cat = category.strip().lower()
        items = [i for i in items if i.get("category", "").lower() == cat]
    if search:
        q = search.strip().lower()
        items = [i for i in items if q in i.get("sku_id", "").lower() or q in i.get("name", "").lower()]
    return items

@app.get("/api/forecast/{sku_id}", response_model=ForecastResponse, tags=["Forecasting"])
def get_forecast(
    sku_id: str,
    horizon_days: int = Query(14, description="Forecast horizon in days (supported: 7,14,30,60,90)"),
    model: str = Query("lightgbm", description="Forecast model: lightgbm, random_forest, xgboost, linear_regression"),
):
    engine = _engine()
    sku_clean = sku_id.strip()
    h_days = horizon_days if isinstance(horizon_days, int) else 14
    if h_days not in SUPPORTED_HORIZONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported horizon_days: {h_days}. Supported: {SUPPORTED_HORIZONS}",
        )
    if sku_clean not in engine.catalog:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"SKU '{sku_id}' not found.",
        )
    try:
        return engine.forecast_sku(sku_clean, horizon_days=h_days, model=model)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

@app.get("/api/benchmarks", tags=["Benchmarks"])
def get_benchmarks():
    # Returns sorted benchmark metrics (list of dicts)
    try:
        return benchmark_models()
    except Exception as e:
        logger.error(f"Benchmark generation failed: {e}")
        raise HTTPException(status_code=500, detail="Benchmark generation error")

@app.get("/api/reorder", response_model=ReorderSummaryResponse, tags=["Inventory Reorder"])
def get_reorder_recommendations(
    status_filter: Optional[str] = Query(None, description="Filter by reorder status"),
    service_level: float = Query(0.95, ge=0.5, le=0.999, description="Target service level"),
):
    engine = _engine()
    try:
        all_items = engine.get_all_reorder_recommendations(service_level=service_level)
        status_counts = {
            name: sum(item["reorder_status"] == name for item in all_items)
            for name in ("CRITICAL", "REORDER_NOW", "LOW_STOCK", "HEALTHY")
        }
        visible_items = all_items
        if status_filter:
            visible_items = [
                item for item in all_items
                if item["reorder_status"].upper() == status_filter.strip().upper()
            ]
        return {
            "total_skus_evaluated": len(all_items),
            "critical_count": status_counts["CRITICAL"],
            "reorder_now_count": status_counts["REORDER_NOW"],
            "low_stock_count": status_counts["LOW_STOCK"],
            "healthy_count": status_counts["HEALTHY"],
            "total_suggested_reorder_cost": round(
                sum(item["estimated_order_cost"] for item in all_items), 2
            ),
            "items": visible_items,
        }
    except Exception as e:
        logger.error(f"Reorder calculation failed: {e}")
        raise HTTPException(status_code=500, detail="Reorder calculation error")

@app.post("/api/reorder", response_model=OrderPlacementResponse, tags=["Inventory Reorder"])
def place_reorder(request: OrderPlacementRequest):
    engine = _engine()
    if request.sku_id not in engine.catalog:
        raise HTTPException(status_code=404, detail=f"SKU '{request.sku_id}' not found.")
    try:
        item = engine.catalog[request.sku_id]
        recommendation = engine.compute_reorder_recommendation(
            request.sku_id,
            service_level=request.service_level or 0.95,
        )
        quantity = request.order_quantity or recommendation["suggested_order_qty"]
        if quantity <= 0:
            raise HTTPException(
                status_code=400,
                detail="No replenishment is currently recommended; provide a positive order_quantity to place a manual order.",
            )
        if quantity < int(item.get("min_order_qty", 1)):
            raise HTTPException(
                status_code=400,
                detail=f"order_quantity must be at least {item.get('min_order_qty', 1)} for this SKU.",
            )

        placed_at = datetime.now()
        lead_time = int(item.get("lead_time_days", 7))
        projected_stock = int(item.get("current_stock", 0)) + quantity
        order = {
            "order_id": f"PO-{placed_at:%Y%m%d}-{uuid4().hex[:6].upper()}",
            "sku_id": request.sku_id,
            "product_name": item["name"],
            "order_quantity": quantity,
            "unit_price": float(item["unit_price"]),
            "total_cost": round(quantity * float(item["unit_price"]), 2),
            "lead_time_days": lead_time,
            "placed_at": placed_at.isoformat(),
            "estimated_delivery_date": (placed_at + timedelta(days=lead_time)).date().isoformat(),
            "reorder_status_before": recommendation["reorder_status"],
            "projected_stock_after": projected_stock,
            "status": "CONFIRMED",
            "notes": request.notes or "",
        }
        saved_order = save_purchase_order(order)
        item["current_stock"] = projected_stock
        return OrderPlacementResponse(**saved_order, message="Order placed successfully")
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Order placement failed: {e}")
        raise HTTPException(status_code=500, detail="Order placement error")


@app.get("/api/orders", response_model=List[PurchaseOrderRecord], tags=["Purchase Orders"])
def list_purchase_orders(
    sku_id: Optional[str] = Query(None, description="Filter by SKU ID"),
    limit: int = Query(100, ge=1, le=500, description="Maximum orders to return"),
):
    """Return persisted purchase orders, newest first."""
    return get_purchase_orders(sku_id=sku_id, limit=limit)


@app.get("/api/backtest", tags=["Backtest"])
def run_backtest(
    sku_id: str,
    service_level: float = 0.95,
    lead_time_days: Optional[int] = None,
    moq: Optional[int] = None,
    include_daily_series: bool = False,
):
    """Evaluate an inventory policy for one SKU using its historical demand."""
    if not 0.5 <= service_level <= 0.999:
        raise HTTPException(status_code=422, detail="service_level must be between 0.5 and 0.999.")
    try:
        result = backtest_inventory(
            sku_id=sku_id.strip(),
            service_level=service_level,
            lead_time_days=lead_time_days,
            moq=moq,
        )
        if not include_daily_series:
            for key in ("daily_holding_stock", "daily_sold", "daily_lost", "daily_stockout_flag"):
                result.pop(key, None)
        return result
    except ValueError as e:
        status_code = 404 if "not found" in str(e).lower() else 400
        raise HTTPException(status_code=status_code, detail=str(e))
    except Exception as e:
        logger.error(f"Backtest failed: {e}")
        raise HTTPException(status_code=500, detail="Backtest error")

def _train_all_forecast_models():
    """Retrain all selectable models and refresh the in-memory forecast engine."""
    lgbm_metrics = train_model()
    benchmark_results = benchmark_models(force_retrain=True)
    engine = ForecastEngine._instance
    if engine is None:
        ForecastEngine._instance = ForecastEngine()
    else:
        engine.load_artifacts()
    return lgbm_metrics, benchmark_results

@app.post("/api/upload", tags=["Data Ingestion"])
async def upload_csv(file: UploadFile = File(...)):
    filename = Path(file.filename or "").name
    if not filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Only CSV files are accepted.")
    raw_dir = Path(__file__).resolve().parent.parent / "data" / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    dest_path = raw_dir / filename
    try:
        content = await file.read()
        if not content:
            raise HTTPException(status_code=400, detail="Uploaded CSV is empty.")
        dest_path.write_bytes(content)
        # Process only this upload; do not silently merge it with older raw CSV files.
        with tempfile.TemporaryDirectory(prefix="upload_", dir=raw_dir) as upload_dir:
            Path(upload_dir, filename).write_bytes(content)
            df = run_pipeline(raw_dir=Path(upload_dir))
        if df.empty or float(df["demand"].sum()) <= 0:
            raise HTTPException(
                status_code=400,
                detail="The CSV produced no positive demand for SKUs in the current catalog. Check its SKU IDs and sales columns.",
            )
    except Exception as e:
        if isinstance(e, HTTPException):
            raise e
        logger.exception("CSV upload or processing failed")
        raise HTTPException(status_code=400, detail=f"CSV processing failed: {e}")
    try:
        lgbm_metrics, benchmark_results = _train_all_forecast_models()
    except Exception as e:
        logger.exception("Training models after CSV upload failed")
        raise HTTPException(status_code=500, detail=f"CSV was processed, but model retraining failed: {e}")
    return {
        "filename": filename,
        "saved_path": str(dest_path),
        "rows_processed": len(df),
        "models_trained": ["lightgbm", "random_forest", "xgboost", "linear_regression"],
        "lightgbm_metrics": lgbm_metrics,
        "benchmark_results": benchmark_results,
        "message": "CSV processed; all four forecast models were retrained and reloaded.",
    }

@app.post("/api/retrain", tags=["Model Management"])
def retrain_model():
    try:
        lgbm_metrics, benchmark_results = _train_all_forecast_models()
        return {
            "status": "retrained",
            "models": ["lightgbm", "random_forest", "xgboost", "linear_regression"],
            "lightgbm_metrics": lgbm_metrics,
            "benchmark_results": benchmark_results,
            "timestamp": datetime.now().isoformat(),
        }
    except Exception as e:
        logger.error(f"Retraining failed: {e}")
        raise HTTPException(status_code=500, detail="Model retraining error")
