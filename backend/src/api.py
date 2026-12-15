"""FastAPI application for demand forecasting and inventory management.

Provides endpoints for health checks, catalog retrieval, forecasts, benchmarks,
reorder suggestions, backtesting, CSV upload, and model retraining.
"""

from __future__ import annotations

import io
import json
import logging
import os
import tempfile
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional
from uuid import uuid4

import pandas as pd
from fastapi import FastAPI, HTTPException, Query, UploadFile, File, Form, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.params import Param
from pydantic import BaseModel, Field

# Direct imports – no try/except blocks
from src.forecasting import (
    ForecastEngine,
    PROCESSED_DATA_PATH,
    train_model,
    benchmark_models,
)
from src.database import (
    init_db,
    get_catalog_items,
    create_catalog_item,
    update_catalog_item,
    seed_daily_sales_from_df,
    get_daily_sales_dataframe,
    save_purchase_order,
    get_purchase_orders,
    get_purchase_order_by_id,
    save_import_record,
    get_import_records,
    get_db_counts,
    DEFAULT_DB_PATH,
)
from src.simulation import backtest_inventory
from src.data_pipeline import (
    aggregate_continuous_daily_matrix,
    clean_raw_transactions,
    load_catalog_metadata,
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
    """Return allowed CORS origins, combining defaults with FRONTEND_ORIGINS / FRONTEND_ORIGIN."""
    raw_values = ",".join(
        val for val in (os.getenv("FRONTEND_ORIGINS", ""), os.getenv("FRONTEND_ORIGIN", "")) if val
    )
    configured = [origin.strip().rstrip("/") for origin in raw_values.split(",") if origin.strip()]
    merged: List[str] = []
    for origin in [*DEFAULT_FRONTEND_ORIGINS, *configured]:
        if origin not in merged:
            merged.append(origin)
    return merged


def _get_frontend_origin_regex() -> Optional[str]:
    """Return optional regex for dynamic preview domains (e.g. Vercel preview URLs)."""
    val = os.getenv("FRONTEND_ORIGIN_REGEX", "").strip()
    return val or None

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
    allow_origin_regex=_get_frontend_origin_regex(),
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
    base_daily_demand: Optional[float] = 5.0
    supplier: Optional[str] = "StockWise Vendor"
    location: Optional[str] = "bayonne"
    image: Optional[str] = "./assets/camera_360.jpg"


class CreateCatalogItemRequest(BaseModel):
    sku_id: str = Field(..., min_length=1)
    name: str = Field(..., min_length=1)
    category: str = "General"
    unit_price: float = Field(..., gt=0)
    current_stock: int = Field(0, ge=0)
    lead_time_days: int = Field(7, ge=1)
    min_order_qty: int = Field(1, ge=1)
    base_daily_demand: float = Field(5.0, ge=0.1)
    supplier: Optional[str] = "StockWise Vendor"
    location: Optional[str] = "bayonne"
    image: Optional[str] = "./assets/iot_sensor.jpg"


class UpdateCatalogItemRequest(BaseModel):
    current_stock: Optional[int] = Field(None, ge=0)
    stock_delta: Optional[int] = None
    unit_price: Optional[float] = Field(None, gt=0)
    lead_time_days: Optional[int] = Field(None, ge=1)
    min_order_qty: Optional[int] = Field(None, ge=1)
    supplier: Optional[str] = None
    location: Optional[str] = None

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


def _unwrap(val: Any, default: Any = None) -> Any:
    """Unwrap FastAPI Query/Param descriptors when endpoint functions are called directly in Python."""
    if isinstance(val, Param):
        return val.default if val.default is not ... else default
    return val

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
    category = _unwrap(category, None)
    search = _unwrap(search, None)
    engine = _engine()
    items = engine.get_catalog_list()
    if isinstance(category, str) and category.strip():
        cat = category.strip().lower()
        items = [i for i in items if i.get("category", "").lower() == cat]
    if isinstance(search, str) and search.strip():
        q = search.strip().lower()
        items = [i for i in items if q in i.get("sku_id", "").lower() or q in i.get("name", "").lower()]
    return items


@app.post("/api/catalog", response_model=CatalogItem, status_code=status.HTTP_201_CREATED, tags=["Catalog"])
def add_catalog_item(request: CreateCatalogItemRequest):
    try:
        created = create_catalog_item(request.model_dump())
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))
    except Exception as e:
        logger.exception("Failed to create SKU")
        raise HTTPException(status_code=500, detail=f"Catalog creation failed: {e}")

    engine = _engine()
    engine.refresh_data_from_db()
    enriched = next((it for it in engine.get_catalog_list() if it["sku_id"] == created["sku_id"]), created)
    return enriched


@app.patch("/api/catalog/{sku_id}", response_model=CatalogItem, tags=["Catalog"])
def patch_catalog_item(sku_id: str, request: UpdateCatalogItemRequest):
    updated = update_catalog_item(
        sku_id=sku_id.strip(),
        current_stock=request.current_stock,
        stock_delta=request.stock_delta,
        unit_price=request.unit_price,
        lead_time_days=request.lead_time_days,
        min_order_qty=request.min_order_qty,
        supplier=request.supplier,
        location=request.location,
    )
    if updated is None:
        raise HTTPException(status_code=404, detail=f"SKU '{sku_id}' not found.")

    engine = _engine()
    engine.refresh_data_from_db()
    enriched = next((it for it in engine.get_catalog_list() if it["sku_id"] == updated["sku_id"]), updated)
    return enriched


@app.get("/api/forecast/{sku_id}", response_model=ForecastResponse, tags=["Forecasting"])
def get_forecast(
    sku_id: str,
    horizon_days: int = Query(14, description="Forecast horizon in days (supported: 7,14,30,60,90)"),
    model: str = Query("lightgbm", description="Forecast model: lightgbm, random_forest, xgboost, linear_regression"),
):
    engine = _engine()
    sku_clean = sku_id.strip()
    h_days = _unwrap(horizon_days, 14)
    model_name = _unwrap(model, "lightgbm")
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
        return engine.forecast_sku(sku_clean, horizon_days=h_days, model=model_name)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@app.get("/api/sales-history/{sku_id}", tags=["Forecasting"])
def get_sku_sales_history(
    sku_id: str,
    days: int = Query(90, ge=7, le=730, description="Number of trailing days of sales history"),
):
    engine = _engine()
    sku_clean = sku_id.strip()
    if sku_clean not in engine.catalog:
        raise HTTPException(status_code=404, detail=f"SKU '{sku_id}' not found.")
    days_val = int(_unwrap(days, 90))
    history = engine.get_sales_history(sku_id=sku_clean, days=days_val)
    return {"sku_id": sku_clean, "days": len(history), "history": history}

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
    sku_id: Optional[str] = Query(None, description="Optional single SKU filter"),
):
    status_filter = _unwrap(status_filter, None)
    service_level = float(_unwrap(service_level, 0.95))
    sku_id = _unwrap(sku_id, None)
    engine = _engine()
    try:
        if isinstance(sku_id, str) and sku_id.strip():
            sku_clean = sku_id.strip()
            if sku_clean not in engine.catalog:
                raise HTTPException(status_code=404, detail=f"SKU '{sku_id}' not found.")
            all_items = [engine.compute_reorder_recommendation(sku_clean, service_level=service_level)]
        else:
            all_items = engine.get_all_reorder_recommendations(service_level=service_level)
        status_counts = {
            name: sum(item["reorder_status"] == name for item in all_items)
            for name in ("CRITICAL", "REORDER_NOW", "LOW_STOCK", "HEALTHY")
        }
        visible_items = all_items
        if isinstance(status_filter, str) and status_filter.strip():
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
    except HTTPException:
        raise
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
        return OrderPlacementResponse(**saved_order, message="Order placed successfully").model_dump()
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
    sku_id = _unwrap(sku_id, None)
    limit = int(_unwrap(limit, 100))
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

@app.get("/api/overview", tags=["Overview"])
def get_overview_summary(
    days: int = Query(30, ge=7, le=365, description="Trailing days for sales trend aggregation"),
    location: Optional[str] = Query(None, description="Optional warehouse location filter"),
):
    """Return live Executive Overview KPIs, sales trend, catalog breakdown, PO activity, and low-stock alerts."""
    days = int(_unwrap(days, 30))
    location = _unwrap(location, None)
    loc_filter = location.strip().lower() if isinstance(location, str) and location.strip() and location.strip().lower() != "all" else None

    engine = _engine()
    catalog_items = engine.get_catalog_list()
    if loc_filter:
        catalog_items = [i for i in catalog_items if (i.get("location") or "bayonne").lower() == loc_filter]

    reorders = engine.get_all_reorder_recommendations(service_level=0.95)
    if loc_filter:
        sku_set = {i["sku_id"] for i in catalog_items}
        reorders = [r for r in reorders if r["sku_id"] in sku_set]

    total_units = sum(int(i.get("current_stock", 0)) for i in catalog_items)
    total_value = round(sum(int(i.get("current_stock", 0)) * float(i.get("unit_price", 0.0)) for i in catalog_items), 2)
    at_risk_skus = sum(1 for r in reorders if r["reorder_status"] in ("CRITICAL", "REORDER_NOW", "LOW_STOCK"))
    critical_skus = sum(1 for r in reorders if r["reorder_status"] == "CRITICAL")

    # Sales trend aggregated from historical_data
    sales_df = engine.historical_data
    if sales_df is not None and not sales_df.empty:
        if loc_filter:
            sku_set = {i["sku_id"] for i in catalog_items}
            sales_df = sales_df[sales_df["sku_id"].isin(sku_set)]
        daily = (
            sales_df.groupby("date", as_index=False)["demand"]
            .sum()
            .sort_values("date")
            .tail(days)
            .reset_index(drop=True)
        )
        daily["moving_avg"] = daily["demand"].rolling(window=7, min_periods=1).mean().round(1)
        sales_trend = [
            {
                "date": row["date"].strftime("%Y-%m-%d"),
                "label": row["date"].strftime("%b %d"),
                "units_sold": round(float(row["demand"]), 1),
                "moving_avg": round(float(row["moving_avg"]), 1),
            }
            for _, row in daily.iterrows()
        ]
    else:
        sales_trend = []

    recent_orders = get_purchase_orders(limit=8)
    counts = get_db_counts()

    return {
        "total_skus": len(catalog_items),
        "total_units": total_units,
        "inventory_value": total_value,
        "at_risk_skus": at_risk_skus,
        "critical_skus": critical_skus,
        "total_purchase_orders": counts["purchase_orders_count"],
        "sales_trend": sales_trend,
        "reorder_items": reorders,
        "recent_orders": recent_orders,
    }


@app.get("/api/imports", tags=["Data Ingestion"])
def list_imports(limit: int = Query(50, ge=1, le=200)):
    """Return persisted file import records and live SQLite table statistics."""
    limit = int(_unwrap(limit, 50))
    return {
        "counts": get_db_counts(),
        "imports": get_import_records(limit=limit),
    }


@app.post("/api/upload", tags=["Data Ingestion"])
async def upload_csv(
    file: UploadFile = File(...),
    column_mapping: Optional[str] = Form(None),
):
    filename = Path(file.filename or "").name
    lower_name = filename.lower()
    if not (lower_name.endswith(".csv") or lower_name.endswith(".xlsx") or lower_name.endswith(".xls")):
        raise HTTPException(status_code=400, detail="Only CSV or Excel (.xlsx, .xls) files are accepted.")

    raw_dir = Path(__file__).resolve().parent.parent / "data" / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    dest_path = raw_dir / filename

    try:
        content = await file.read()
        if not content:
            raise HTTPException(status_code=400, detail="Uploaded file is empty.")

        if lower_name.endswith(".xlsx"):
            uploaded_df = pd.read_excel(io.BytesIO(content), engine="openpyxl")
        elif lower_name.endswith(".xls"):
            uploaded_df = pd.read_excel(io.BytesIO(content), engine="xlrd")
        else:
            uploaded_df = pd.read_csv(io.BytesIO(content), dtype=str)

        if uploaded_df.empty:
            raise HTTPException(status_code=400, detail="Uploaded file contains no data rows.")

        # Apply and validate user-supplied column mapping
        if column_mapping:
            try:
                mapping = json.loads(column_mapping)
            except Exception as exc:
                raise HTTPException(status_code=400, detail=f"Invalid column_mapping JSON: {exc}")
            if not isinstance(mapping, dict):
                raise HTTPException(status_code=400, detail="column_mapping must be a JSON object.")

            required_mapping_keys = {"date": "Date", "sku": "SKU ID", "units_sold": "Units Sold"}
            missing_mapped = [
                label for key, label in required_mapping_keys.items()
                if str(mapping.get(key, "")).strip().lower() == "none"
            ]
            if missing_mapped:
                raise HTTPException(
                    status_code=400,
                    detail=f"Required mapping field(s) cannot be skipped: {', '.join(missing_mapped)}.",
                )

            canonical_cols = {
                "date": "transaction_date",
                "sku": "sku_id",
                "units_sold": "quantity",
                "cost": "unit_price",
                "on_hand": "current_stock",
                "lead_time": "lead_time_days",
                "supplier": "supplier",
                "name": "product_name",
            }
            col_lookup = {str(c).strip().lower(): c for c in uploaded_df.columns}
            rename_map: Dict[str, str] = {}
            for key, source_col in mapping.items():
                if key not in canonical_cols or not source_col:
                    continue
                src_clean = str(source_col).strip()
                if src_clean.lower() == "none":
                    continue
                matched_actual = col_lookup.get(src_clean.lower())
                target_col = canonical_cols[key]
                if matched_actual and target_col not in {str(c).strip().lower() for c in uploaded_df.columns}:
                    rename_map[matched_actual] = target_col
            if rename_map:
                uploaded_df = uploaded_df.rename(columns=rename_map)

        catalog = load_catalog_metadata()
        cleaned_df = clean_raw_transactions(
            uploaded_df,
            catalog=catalog,
            require_quantity=True,
            require_valid_skus=True,
        )

        # Restrict daily matrix aggregation to the SKUs present in the validated upload
        uploaded_skus = set(cleaned_df["sku_id"].unique().tolist())
        matched_catalog = [c for c in catalog if str(c["sku_id"]).strip().upper() in uploaded_skus]
        df = aggregate_continuous_daily_matrix(cleaned_df, catalog=matched_catalog)

        if df.empty or float(df["demand"].sum()) <= 0:
            raise HTTPException(
                status_code=400,
                detail="The uploaded dataset produced zero positive demand. Check quantities and SKU IDs.",
            )

        # Persist raw file only after validation succeeds
        dest_path.write_bytes(content)

        # Optional catalog metadata sync when current_stock / unit_price / lead_time / supplier are present
        norm_df = uploaded_df.copy()
        norm_df.columns = [str(c).strip().lower() for c in norm_df.columns]
        sku_col = next(
            (c for c in ["sku_id", "sku", "product_id", "item_id", "item_code", "product_code"] if c in norm_df.columns),
            None,
        )
        if sku_col:
            norm_df[sku_col] = norm_df[sku_col].astype(str).str.strip().str.upper()
            price_col = next(
                (c for c in ["unit_price", "price", "item_price", "unit_cost", "cost_price", "cogs", "wholesale_price"] if c in norm_df.columns),
                None,
            )
            stock_col = next(
                (c for c in ["current_stock", "on_hand_qty", "stock_balance", "available_units"] if c in norm_df.columns),
                None,
            )
            lead_col = next(
                (c for c in ["lead_time_days", "lead_days", "delivery_window", "sla_days"] if c in norm_df.columns),
                None,
            )
            sup_col = next(
                (c for c in ["supplier", "vendor_id", "vendor_name", "manufacturer"] if c in norm_df.columns),
                None,
            )
            if any([price_col, stock_col, lead_col, sup_col]):
                for sku_val in uploaded_skus:
                    sku_rows = norm_df[norm_df[sku_col] == sku_val]
                    if sku_rows.empty:
                        continue
                    last_row = sku_rows.iloc[-1]
                    kwargs: Dict[str, Any] = {}
                    if stock_col and pd.notna(pd.to_numeric(last_row[stock_col], errors="coerce")):
                        kwargs["current_stock"] = int(float(last_row[stock_col]))
                    if price_col and pd.notna(pd.to_numeric(last_row[price_col], errors="coerce")):
                        val = float(last_row[price_col])
                        if val > 0:
                            kwargs["unit_price"] = val
                    if lead_col and pd.notna(pd.to_numeric(last_row[lead_col], errors="coerce")):
                        val = int(float(last_row[lead_col]))
                        if val >= 1:
                            kwargs["lead_time_days"] = val
                    if sup_col and pd.notna(last_row[sup_col]) and str(last_row[sup_col]).strip():
                        kwargs["supplier"] = str(last_row[sup_col]).strip()
                    if kwargs:
                        update_catalog_item(sku_val, **kwargs)

        # Upsert processed daily sales into SQLite and export combined history for model retraining
        db_synced_rows = seed_daily_sales_from_df(df)
        combined_sales = get_daily_sales_dataframe()
        PROCESSED_DATA_PATH.parent.mkdir(parents=True, exist_ok=True)
        if combined_sales is not None and not combined_sales.empty:
            combined_sales.to_csv(PROCESSED_DATA_PATH, index=False)
        else:
            df.to_csv(PROCESSED_DATA_PATH, index=False)
    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.exception("File upload or processing failed")
        raise HTTPException(status_code=400, detail=f"File processing failed: {e}")

    try:
        lgbm_metrics, benchmark_results = _train_all_forecast_models()
    except Exception as e:
        logger.exception("Training models after upload failed")
        raise HTTPException(status_code=500, detail=f"File was processed, but model retraining failed: {e}")

    size_kb = max(1, len(content) // 1024)
    size_label = f"{len(content) / (1024 * 1024):.2f} MB" if size_kb >= 1024 else f"{size_kb} KB"
    import_rec = save_import_record({
        "import_id": f"imp-{uuid4().hex[:6].upper()}",
        "file_name": filename,
        "file_type": "XLSX" if lower_name.endswith(".xlsx") else ("XLS" if lower_name.endswith(".xls") else "CSV"),
        "imported_at": datetime.now().strftime("%b %d, %Y, %H:%M"),
        "records_processed": len(df),
        "successful_records": db_synced_rows,
        "failed_records": 0,
        "status": "Completed",
        "user_name": "Kunal Agarwal",
        "file_size_label": size_label,
        "details": {"saved_path": str(dest_path), "skus": sorted(uploaded_skus)},
    })

    return {
        "filename": filename,
        "saved_path": str(dest_path),
        "rows_processed": len(df),
        "db_rows_synced": db_synced_rows,
        "skus_validated": sorted(uploaded_skus),
        "import_record": import_rec,
        "models_trained": ["lightgbm", "random_forest", "xgboost", "linear_regression"],
        "lightgbm_metrics": lgbm_metrics,
        "benchmark_results": benchmark_results,
        "message": "Dataset validated, synced to SQLite, and all four forecast models were retrained and reloaded.",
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
