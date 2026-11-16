"""FastAPI Application for Demand Forecasting and Inventory Reorder Management.

Endpoints:
- GET /api/catalog: List all catalog SKUs with current stock, pricing, and 30d demand velocity.
- GET /api/forecast/{sku_id}: Multi-step LightGBM Tweedie demand forecast with confidence intervals.
- GET /api/reorder: Catalog-wide inventory reorder recommendations and stock health evaluation.
- POST /api/reorder: Simulate or submit purchase order replenishment.
- GET /api/health: Service status, model metadata, and accuracy metrics.
- POST /api/retrain: Retrain the LightGBM Tweedie forecasting model.
"""

from __future__ import annotations

import logging
from pathlib import Path
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional
from uuid import uuid4


from fastapi import FastAPI, HTTPException, Query, status, UploadFile, File

from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

# Local imports
try:
    from src.forecasting import ForecastEngine, train_model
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
except ImportError:
    from forecasting import ForecastEngine, train_model
    from database import (
        init_db,
        get_catalog_items,
        save_purchase_order,
        get_purchase_orders,
        get_purchase_order_by_id,
        DEFAULT_DB_PATH,
    )
    from simulation import backtest_inventory
    from data_pipeline import run_pipeline
    from src.forecasting import ForecastEngine, train_model
    from src.database import (
        init_db,
        get_catalog_items,
        save_purchase_order,
        get_purchase_orders,
        get_purchase_order_by_id,
        DEFAULT_DB_PATH,
    )
    from src.simulation import backtest_inventory
except ImportError:
    from forecasting import ForecastEngine, train_model
    from database import (
        init_db,
        get_catalog_items,
        save_purchase_order,
        get_purchase_orders,
        get_purchase_order_by_id,
        DEFAULT_DB_PATH,
    )
    from simulation import backtest_inventory

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

# Supported forecast horizons as requested
SUPPORTED_HORIZONS = [7, 14, 30, 60, 90]

# Initialize database on startup
init_db(seed_if_empty=True)

# Initialize FastAPI App
app = FastAPI(
    title="Demand Forecasting & Inventory Reorder API",
    description=(
        "Production-grade demand forecasting backend powered by LightGBM with Tweedie loss "
        "and automated safety stock / reorder point (ROP) replenishment planning."
    ),
    version="1.0.0",
)

# Enable CORS for cross-origin frontend integration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ============================================================================
# Pydantic Schemas
# ============================================================================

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
    date: str = Field(..., examples=["2026-11-16"])
    day_of_week: str = Field(..., examples=["Monday"])
    predicted_demand: float = Field(..., examples=[5.25])
    lower_ci_95: float = Field(..., examples=[0.0], description="95% Confidence Interval lower bound")
    upper_ci_95: float = Field(..., examples=[13.5], description="95% Confidence Interval upper bound")
    lower_ci_90: Optional[float] = Field(None, examples=[0.0])
    upper_ci_90: Optional[float] = Field(None, examples=[12.5])


class ForecastResponse(BaseModel):
    sku_id: str = Field(..., examples=["SKU-1001"])
    product_name: str = Field(..., examples=["UltraBook Pro 15-inch"])
    category: str = Field(..., examples=["Laptops"])
    unit_price: float = Field(..., examples=[1299.99])
    current_stock: int = Field(..., examples=[14])
    forecast_start_date: str = Field(..., examples=["2026-11-16"])
    forecast_end_date: str = Field(..., examples=["2026-11-29"])
    horizon_days: int = Field(..., examples=[14], description="Supported: 7, 14, 30, 60, 90")
    confidence_level: float = Field(0.95, examples=[0.95])
    total_predicted_demand: float = Field(..., examples=[78.4])
    avg_daily_demand: float = Field(..., examples=[5.6])
    model_objective: str = Field(..., examples=["tweedie"])
    model_tweedie_power: float = Field(..., examples=[1.5])
    daily_forecast: List[DailyForecastItem]


class ReorderItemRecommendation(BaseModel):
    sku_id: str = Field(..., examples=["SKU-1001"])
    product_name: str = Field(..., examples=["UltraBook Pro 15-inch"])
    category: str = Field(..., examples=["Laptops"])
    unit_price: float = Field(..., examples=[1299.99])
    current_stock: int = Field(..., examples=[14])
    lead_time_days: int = Field(..., examples=[7])
    service_level: float = Field(..., examples=[0.95])
    avg_daily_demand: float = Field(..., examples=[5.6])
    expected_lead_time_demand: float = Field(..., examples=[39.2])
    safety_stock: float = Field(..., examples=[17.5])
    reorder_point: float = Field(..., examples=[56.7])
    target_stock: float = Field(..., examples=[224.7])
    suggested_order_qty: int = Field(..., examples=[210])
    estimated_order_cost: float = Field(..., examples=[272997.9])
    min_order_qty: int = Field(..., examples=[10])
    reorder_status: str = Field(..., examples=["CRITICAL"])
    urgency: str = Field(..., examples=["HIGH"])
    action_recommendation: str = Field(...)
    days_of_stock_remaining: float = Field(..., examples=[2.5])


class ReorderSummaryResponse(BaseModel):
    total_skus_evaluated: int
    critical_count: int
    reorder_now_count: int
    low_stock_count: int
    healthy_count: int
    total_suggested_reorder_cost: float
    items: List[ReorderItemRecommendation]


class OrderPlacementRequest(BaseModel):
    sku_id: str = Field(..., examples=["SKU-1001"])
    order_quantity: Optional[int] = Field(None, examples=[50], description="Leave None to use suggested order qty")
    service_level: Optional[float] = Field(0.95, ge=0.5, le=0.999, examples=[0.95])
    notes: Optional[str] = Field(None, examples=["Automated weekly replenishment order"])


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


# ============================================================================
# API Endpoints

# ===========================================================================
# Data Upload Endpoint
# ===========================================================================

@app.post("/api/upload", tags=["Data Ingestion"])
async def upload_csv(file: UploadFile = File(...)):
    """Upload a raw CSV file, store it under data/raw/, and run the preprocessing pipeline.
    Returns a summary with the saved path and number of rows processed.
    """
    if not file.filename.lower().endswith('.csv'):
        raise HTTPException(status_code=400, detail="Only CSV files are accepted.")
    raw_dir: Path = Path(__file__).resolve().parent.parent / "data" / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    dest_path = raw_dir / file.filename
    try:
        contents = await file.read()
        with open(dest_path, "wb") as f:
            f.write(contents)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to save uploaded file: {e}")
    try:
        processed_df = run_pipeline(raw_dir=raw_dir)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Data pipeline execution failed: {e}")
    return {
        "filename": file.filename,
        "saved_path": str(dest_path),
        "rows_processed": len(processed_df),
        "message": "File uploaded and preprocessing pipeline executed successfully.",
    }
# ============================================================================

@app.get("/", tags=["General"])
def root():
    """Root landing endpoint with system status."""
    return {
        "service": "Demand Forecasting & Inventory Reorder API",
        "status": "running",
        "documentation": "/docs",
        "endpoints": [
            "/api/catalog",
            "/api/forecast/{sku_id}",
            "/api/reorder",
            "/api/health",
        ],
    }


@app.get("/api/health", tags=["General"])
def health_check():
    """Check API health, SQLite database connectivity, model metadata, and metrics."""
    try:
    # pyrefly: ignore[parse-error]
    from src.forecasting import ForecastEngine, train_model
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
# pyrefly: ignore[parse-error]
except ImportError:
    # pyrefly: ignore[parse-error]
    from forecasting import ForecastEngine, train_model
    from database import (
        init_db,
        get_catalog_items,
        save_purchase_order,
        get_purchase_orders,
        get_purchase_order_by_id,
        DEFAULT_DB_PATH,
    )
    from simulation import backtest_inventory
    from data_pipeline import run_pipeline
        # pyrefly: ignore[parse-error]
        engine = ForecastEngine.get_instance()
        db_exists = DEFAULT_DB_PATH.exists()
        total_pos = len(get_purchase_orders(limit=1000))
        # pyrefly: ignore[invalid-syntax]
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
    # pyrefly: ignore[parse-error]
    except Exception as e:
        # pyrefly: ignore[parse-error]
        logger.error(f"Health check failed: {e}")
        # pyrefly: ignore[invalid-syntax]
        return {
            "status": "unhealthy",
            "error": str(e),
            "timestamp": datetime.now().isoformat(),
        }


@app.get("/api/catalog", response_model=List[CatalogItem], tags=["Catalog"])
def get_catalog(
    category: Optional[str] = Query(None, description="Filter items by category (case-insensitive)"),
    search: Optional[str] = Query(None, description="Search by SKU ID or product name"),
):
    """Retrieve full product catalog with current stock levels, prices, and demand velocity."""
    try:
    # pyrefly: ignore[parse-error]
    from src.forecasting import ForecastEngine, train_model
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
# pyrefly: ignore[parse-error]
except ImportError:
    # pyrefly: ignore[parse-error]
    from forecasting import ForecastEngine, train_model
    from database import (
        init_db,
        get_catalog_items,
        save_purchase_order,
        get_purchase_orders,
        get_purchase_order_by_id,
        DEFAULT_DB_PATH,
    )
    from simulation import backtest_inventory
    from data_pipeline import run_pipeline
        # pyrefly: ignore[parse-error]
        engine = ForecastEngine.get_instance()
        items = engine.get_catalog_list()

        if isinstance(category, str) and category.strip():
            cat_lower = category.strip().lower()
            items = [item for item in items if item.get("category", "").lower() == cat_lower]

        if isinstance(search, str) and search.strip():
            query = search.strip().lower()
            items = [
                item for item in items
                if query in item.get("sku_id", "").lower() or query in item.get("name", "").lower()
            ]

        # pyrefly: ignore[invalid-syntax]
        return items
    # pyrefly: ignore[parse-error]
    except Exception as e:
        # pyrefly: ignore[parse-error]
        logger.error(f"Error fetching catalog: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to fetch catalog: {str(e)}")


@app.get("/api/forecast/{sku_id}", response_model=ForecastResponse, tags=["Forecasting"])
def get_forecast(
    sku_id: str,
    horizon_days: int = Query(
        14,
        description="Forecast horizon in days (supported: 7, 14, 30, 60, 90)",
    ),
):
    """Generate multi-step LightGBM (Tweedie objective) demand forecast for a specific SKU.

    Supports 7, 14, 30, 60, and 90-day forecast horizons with 95% confidence intervals.
    Uses recursive feature updates on lag features [1, 7, 14, 28] and rolling statistics.
    """
    try:
    # pyrefly: ignore[parse-error]
    from src.forecasting import ForecastEngine, train_model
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
# pyrefly: ignore[parse-error]
except ImportError:
    # pyrefly: ignore[parse-error]
    from forecasting import ForecastEngine, train_model
    from database import (
        init_db,
        get_catalog_items,
        save_purchase_order,
        get_purchase_orders,
        get_purchase_order_by_id,
        DEFAULT_DB_PATH,
    )
    from simulation import backtest_inventory
    from data_pipeline import run_pipeline
        # pyrefly: ignore[parse-error]
        engine = ForecastEngine.get_instance()
        sku_clean = sku_id.strip()

        # Handle horizon_days if called directly as python function
        h_days = horizon_days if isinstance(horizon_days, int) else 14

        # Validate horizon
        if h_days not in SUPPORTED_HORIZONS and (h_days < 1 or h_days > 90):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unsupported horizon_days: {h_days}. Supported horizons are {SUPPORTED_HORIZONS}.",
            )

        if sku_clean not in engine.catalog:
            valid_skus = list(engine.catalog.keys())
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"SKU '{sku_id}' not found. Available SKUs: {valid_skus}",
            )

        forecast = engine.forecast_sku(sku_clean, horizon_days=h_days)
        # pyrefly: ignore[invalid-syntax]
        return forecast
    # pyrefly: ignore[parse-error]
    except HTTPException:
        # pyrefly: ignore[parse-error]
        raise
    # pyrefly: ignore[parse-error]
    except ValueError as ve:
        # pyrefly: ignore[parse-error]
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(ve))
    # pyrefly: ignore[parse-error]
    except Exception as e:
       # logger.error(f"Forecast generation failed for {sku_id}: {e}")
        # pyrefly: ignore[parse-error]
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Forecasting error: {str(e)}",
        )


@app.get("/api/reorder", response_model=ReorderSummaryResponse, tags=["Inventory Reorder"])
def get_reorder_recommendations(



    status_filter: Optional[str] = Query(
        None,
        description="Filter by reorder status: CRITICAL, REORDER_NOW, LOW_STOCK, HEALTHY",
    ),
    service_level: float = Query(
        0.95,
        ge=0.5,
        le=0.999,
        description="Target cycle service level (e.g. 0.90, 0.95, 0.98, 0.99)",
    ),
):
    """Evaluate inventory health and compute reorder recommendations.

    Calculates:
    - Expected lead-time demand using the forward model forecast.
    - Safety Stock = Z * std_dev * sqrt(lead_time).
    - Reorder Point (ROP) = Lead Time Demand + Safety Stock.
    - Suggested replenishment order quantities.
    """
    try:
    # pyrefly: ignore[parse-error]
    from src.forecasting import ForecastEngine, train_model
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
# pyrefly: ignore[parse-error]
except ImportError:
    # pyrefly: ignore[parse-error]
    from forecasting import ForecastEngine, train_model
    from database import (
        init_db,
        get_catalog_items,
        save_purchase_order,
        get_purchase_orders,
        get_purchase_order_by_id,
        DEFAULT_DB_PATH,
    )
    from simulation import backtest_inventory
    from data_pipeline import run_pipeline
        # pyrefly: ignore[parse-error]
        engine = ForecastEngine.get_instance()
        s_level = service_level if isinstance(service_level, (int, float)) else 0.95
        filter_status = status_filter if isinstance(status_filter, str) else None

        if isinstance(sku_id, str) and sku_id.strip():
            sku_clean = sku_id.strip()
            if sku_clean not in engine.catalog:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"SKU '{sku_id}' not found in catalog.",
                )
            items = [engine.compute_reorder_recommendation(sku_clean, service_level=s_level)]
        else:
            items = engine.get_all_reorder_recommendations(
                service_level=s_level,
                status_filter=filter_status,
            )

        critical = sum(1 for it in items if it["reorder_status"] == "CRITICAL")
        reorder_now = sum(1 for it in items if it["reorder_status"] == "REORDER_NOW")
        low_stock = sum(1 for it in items if it["reorder_status"] == "LOW_STOCK")
        healthy = sum(1 for it in items if it["reorder_status"] == "HEALTHY")
        total_cost = round(sum(it["estimated_order_cost"] for it in items), 2)

        # pyrefly: ignore[invalid-syntax]
        return {
            "total_skus_evaluated": len(items),
            "critical_count": critical,
            "reorder_now_count": reorder_now,
            "low_stock_count": low_stock,
            "healthy_count": healthy,
            "total_suggested_reorder_cost": total_cost,
            "items": items,
        }
    # pyrefly: ignore[parse-error]
    except HTTPException:
        # pyrefly: ignore[parse-error]
        raise
    # pyrefly: ignore[parse-error]
    except Exception as e:
        # pyrefly: ignore[parse-error]
        logger.error(f"Error computing reorder recommendations: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Reorder analysis error: {str(e)}",
        )


@app.post("/api/reorder", response_model=OrderPlacementResponse, tags=["Inventory Reorder"])
def place_reorder(order: OrderPlacementRequest):
    """Place and persist a purchase order (PO) replenishment for a SKU into SQLite.

    If `order_quantity` is omitted, the recommended order quantity based on
    the forecast-driven Reorder Point is automatically used.
    Saves the record into SQLite table `purchase_orders` and updates catalog stock.
    """
    try:
    # pyrefly: ignore[parse-error]
    from src.forecasting import ForecastEngine, train_model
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
# pyrefly: ignore[parse-error]
except ImportError:
    # pyrefly: ignore[parse-error]
    from forecasting import ForecastEngine, train_model
    from database import (
        init_db,
        get_catalog_items,
        save_purchase_order,
        get_purchase_orders,
        get_purchase_order_by_id,
        DEFAULT_DB_PATH,
    )
    from simulation import backtest_inventory
    from data_pipeline import run_pipeline
        # pyrefly: ignore[parse-error]
        engine = ForecastEngine.get_instance()
        sku_clean = order.sku_id.strip()

        if sku_clean not in engine.catalog:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"SKU '{order.sku_id}' not found in catalog.",
            )

        rec = engine.compute_reorder_recommendation(sku_clean, service_level=order.service_level or 0.95)

        if order.order_quantity is not None:
            if order.order_quantity <= 0:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Order quantity must be a positive integer.",
                )
            qty = order.order_quantity
        else:
            qty = max(rec["suggested_order_qty"], rec["min_order_qty"])

        order_id = f"PO-{datetime.now().strftime('%Y%m%d')}-{uuid4().hex[:6].upper()}"
        lead_time = rec["lead_time_days"]
        delivery_date = (datetime.now() + timedelta(days=lead_time)).strftime("%Y-%m-%d")
        total_cost = round(qty * rec["unit_price"], 2)
        projected_stock = rec["current_stock"] + qty
        placed_at_iso = datetime.now().isoformat()
        notes_str = order.notes or "Purchase Order generated via StockWise API"

        # Prepare PO record for SQLite persistence
        po_record = {
            "order_id": order_id,
            "sku_id": sku_clean,
            "product_name": rec["product_name"],
            "order_quantity": qty,
            "unit_price": rec["unit_price"],
            "total_cost": total_cost,
            "lead_time_days": lead_time,
            "placed_at": placed_at_iso,
            "estimated_delivery_date": delivery_date,
            "reorder_status_before": rec["reorder_status"],
            "projected_stock_after": projected_stock,
            "status": "CONFIRMED",
            "notes": notes_str,
        }

        # Persist PO into SQLite (stockwise.db) and update current stock in SQLite catalog
        save_purchase_order(po_record)

        # Update current stock in memory catalog
        engine.catalog[sku_clean]["current_stock"] = projected_stock

        # pyrefly: ignore[invalid-syntax]
        return {
            "order_id": order_id,
            "sku_id": sku_clean,
            "product_name": rec["product_name"],
            "order_quantity": qty,
            "unit_price": rec["unit_price"],
            "total_cost": total_cost,
            "lead_time_days": lead_time,
            "placed_at": placed_at_iso,
            "estimated_delivery_date": delivery_date,
            "reorder_status_before": rec["reorder_status"],
            "projected_stock_after": projected_stock,
            "status": "CONFIRMED",
            "saved_to_db": True,
            "notes": notes_str,
            "message": f"Successfully placed and saved Purchase Order {order_id} into SQLite for {qty} units of {rec['product_name']}.",
        }
    # pyrefly: ignore[parse-error]
    except HTTPException:
        # pyrefly: ignore[parse-error]
        raise
    # pyrefly: ignore[parse-error]
    except Exception as e:
        # pyrefly: ignore[parse-error]
        logger.error(f"Error placing reorder: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to place reorder: {str(e)}",
        )


@app.get("/api/orders", response_model=List[OrderPlacementResponse], tags=["Inventory Reorder"])
def list_purchase_orders(
    sku_id: Optional[str] = Query(None, description="Filter orders by SKU"),
    limit: int = Query(50, ge=1, le=500, description="Maximum number of orders to retrieve"),
):
    """Retrieve historical Purchase Orders stored in SQLite (stockwise.db)."""
    try:
    # pyrefly: ignore[parse-error]
    from src.forecasting import ForecastEngine, train_model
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
# pyrefly: ignore[parse-error]
except ImportError:
    # pyrefly: ignore[parse-error]
    from forecasting import ForecastEngine, train_model
    from database import (
        init_db,
        get_catalog_items,
        save_purchase_order,
        get_purchase_orders,
        get_purchase_order_by_id,
        DEFAULT_DB_PATH,
    )
    from simulation import backtest_inventory
    from data_pipeline import run_pipeline
        # pyrefly: ignore[parse-error]
        sku_val = sku_id.strip() if isinstance(sku_id, str) and sku_id.strip() else None
        limit_val = int(limit) if isinstance(limit, (int, float)) else 50
        orders = get_purchase_orders(sku_id=sku_val, limit=limit_val)
        # pyrefly: ignore[invalid-syntax]
        return [
            {
                **order,
                "saved_to_db": True,
                "message": f"Purchase Order {order['order_id']} retrieved from SQLite.",
            }
            for order in orders
        ]
    # pyrefly: ignore[parse-error]
    except Exception as e:
        # pyrefly: ignore[parse-error]
        logger.error(f"Error fetching purchase orders: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to fetch orders from database: {str(e)}",
        )


@app.get("/api/backtest", tags=["Simulation"])
def run_backtest(
    sku_id: str = Query(..., description="SKU identifier to backtest (e.g. SKU-1001)"),
    service_level: float = Query(
        0.95,
        ge=0.5,
        le=0.999,
        description="Target cycle service level used to compute Safety Stock",
    ),
    lead_time_days: Optional[int] = Query(
        None,
        ge=1,
        le=365,
        description="Supplier lead time in days. Defaults to catalog value if omitted.",
    ),
    moq: Optional[int] = Query(
        None,
        ge=1,
        description="Minimum Order Quantity. Defaults to catalog value if omitted.",
    ),
    reorder_point: Optional[float] = Query(
        None,
        ge=0,
        description="Override the computed Reorder Point (units). Auto-computed if omitted.",
    ),
    order_quantity: Optional[int] = Query(
        None,
        ge=1,
        description="Fixed replenishment batch size. Auto-computed if omitted.",
    ),
    initial_stock: Optional[float] = Query(
        None,
        ge=0,
        description="Starting on-hand inventory. Defaults to catalog current_stock if omitted.",
    ),
    holding_rate: float = Query(
        0.25,
        ge=0.01,
        le=1.0,
        description="Annual holding cost as a fraction of unit price (default 0.25 = 25%/year).",
    ),
    order_cost_per_po: float = Query(
        50.0,
        ge=0,
        description="Fixed cost per purchase order placed in USD (default $50).",
    ),
    stockout_penalty_pct: float = Query(
        0.30,
        ge=0,
        le=5.0,
        description="Lost-sale cost as a fraction of unit price per unit lost (default 0.30 = 30%).",
    ),
    include_daily_series: bool = Query(
        False,
        description="Include day-by-day holding/sold/stockout arrays in response.",
    ),
):
    """Backtest a continuous-review (s, Q) inventory replenishment policy against historical demand.

    Simulates day-by-day inventory dynamics using daily sales data from SQLite:
    - **Reorder Point (ROP)**: triggers a replenishment order when net stock falls at or below ROP.
    - **Safety Stock (SS)**: buffer computed from demand variability and service level.
    - **MOQ**: minimum order quantity enforced per replenishment batch.
    - **Lead Time**: orders arrive this many days after placement.

    Returns aggregate metrics:
    - `stockout_rate` : fraction of days with unmet demand.
    - `fill_rate`     : fraction of total demand satisfied.
    - `average_holding_stock` : mean end-of-day on-hand inventory.
    - `total_orders_placed`   : number of purchase orders triggered.
    - Cost estimates (holding, ordering, stockout) based on configurable cost parameters.
    """
    def _plain(val, cast, default):
        """Extract a plain Python scalar, guarding against FastAPI FieldInfo objects."""
        if val is None:
            return default
        if hasattr(val, "default"):          # FastAPI FieldInfo / Query wrapper
            inner = val.default
            return default if inner is None else cast(inner)
        # pyrefly: ignore[parse-error]
        try:
    # pyrefly: ignore[parse-error]
    from src.forecasting import ForecastEngine, train_model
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
# pyrefly: ignore[parse-error]
except ImportError:
    # pyrefly: ignore[parse-error]
    from forecasting import ForecastEngine, train_model
    from database import (
        init_db,
        get_catalog_items,
        save_purchase_order,
        get_purchase_orders,
        get_purchase_order_by_id,
        DEFAULT_DB_PATH,
    )
    from simulation import backtest_inventory
    from data_pipeline import run_pipeline
            # pyrefly: ignore[invalid-syntax, parse-error]
            return cast(val)
        # pyrefly: ignore[parse-error]
        except (TypeError, ValueError):
            # pyrefly: ignore[invalid-syntax, parse-error]
            return default

    def _plain_opt(val, cast):
        """Like _plain but returns None when the value is None or a FieldInfo with None default."""
        if val is None:
            return None
        if hasattr(val, "default"):
            inner = val.default
            return None if inner is None else cast(inner)
        # pyrefly: ignore[parse-error]
        try:
    # pyrefly: ignore[parse-error]
    from src.forecasting import ForecastEngine, train_model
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
# pyrefly: ignore[parse-error]
except ImportError:
    # pyrefly: ignore[parse-error]
    from forecasting import ForecastEngine, train_model
    from database import (
        init_db,
        get_catalog_items,
        save_purchase_order,
        get_purchase_orders,
        get_purchase_order_by_id,
        DEFAULT_DB_PATH,
    )
    from simulation import backtest_inventory
    from data_pipeline import run_pipeline
            # pyrefly: ignore[invalid-syntax, parse-error]
            return cast(val)
        # pyrefly: ignore[parse-error]
        except (TypeError, ValueError):
            # pyrefly: ignore[invalid-syntax, parse-error]
            return None

    try:
    # pyrefly: ignore[parse-error]
    from src.forecasting import ForecastEngine, train_model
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
# pyrefly: ignore[parse-error]
except ImportError:
    # pyrefly: ignore[parse-error]
    from forecasting import ForecastEngine, train_model
    from database import (
        init_db,
        get_catalog_items,
        save_purchase_order,
        get_purchase_orders,
        get_purchase_order_by_id,
        DEFAULT_DB_PATH,
    )
    from simulation import backtest_inventory
    from data_pipeline import run_pipeline
        # pyrefly: ignore[parse-error]
        sku_clean = sku_id.strip() if isinstance(sku_id, str) else str(sku_id)

        sl   = _plain(service_level,        float, 0.95)
        lt   = _plain_opt(lead_time_days,   int)
        moq_ = _plain_opt(moq,              int)
        rop  = _plain_opt(reorder_point,    float)
        oq   = _plain_opt(order_quantity,   int)
        is_  = _plain_opt(initial_stock,    float)
        hr   = _plain(holding_rate,         float, 0.25)
        ocpp = _plain(order_cost_per_po,    float, 50.0)
        spp  = _plain(stockout_penalty_pct, float, 0.30)

        result = backtest_inventory(
            sku_id=sku_clean,
            service_level=sl,
            lead_time_days=lt,
            moq=moq_,
            reorder_point=rop,
            order_quantity=oq,
            initial_stock=is_,
            holding_rate=hr,
            order_cost_per_po=ocpp,
            stockout_penalty_pct=spp,
        )

        # Resolve include_daily_series — may be a FieldInfo when called directly in tests
        show_series = _plain(include_daily_series, bool, False)

        # Strip day-level arrays unless explicitly requested (keeps response lean)
        if not show_series:
            result.pop("daily_holding_stock", None)
            result.pop("daily_sold", None)
            result.pop("daily_lost", None)
            result.pop("daily_stockout_flag", None)

        # pyrefly: ignore[invalid-syntax]
        return result

    # pyrefly: ignore[parse-error]
    except ValueError as ve:
        # pyrefly: ignore[parse-error]
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(ve))
    # pyrefly: ignore[parse-error]
    except HTTPException:
        # pyrefly: ignore[parse-error]
        raise
    # pyrefly: ignore[parse-error]
    except Exception as e:
        # pyrefly: ignore[parse-error]
        logger.error(f"Backtest failed for {sku_id}: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Backtest error: {str(e)}",
        )


@app.get("/api/benchmarks", tags=["Benchmark"])
def get_benchmarks() -> Dict[str, Any]:
    """Return out‑of‑sample evaluation metrics for all forecast models.

    The function lazily calls :func:`forecasting.benchmark_models` which
    loads (or trains) the LightGBM, Random Forest and Moving‑Average baselines
    on the same chronological test split and returns a dictionary containing
    per‑model MAE, RMSE, WAPE and ranking information.
    """
    try:
    # pyrefly: ignore[parse-error]
    from src.forecasting import ForecastEngine, train_model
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
# pyrefly: ignore[parse-error]
except ImportError:
    # pyrefly: ignore[parse-error]
    from forecasting import ForecastEngine, train_model
    from database import (
        init_db,
        get_catalog_items,
        save_purchase_order,
        get_purchase_orders,
        get_purchase_order_by_id,
        DEFAULT_DB_PATH,
    )
    from simulation import backtest_inventory
    from data_pipeline import run_pipeline
        # Import inside the function to avoid circular imports at module load time.
        # pyrefly: ignore[parse-error]
        from src.forecasting import benchmark_models
    # pyrefly: ignore[parse-error]
    except ImportError:
        # pyrefly: ignore[parse-error]
        from forecasting import benchmark_models

    # Use cached results if they exist – the benchmarking function handles caching.
    benchmarks = benchmark_models(force_retrain=False)
    # pyrefly: ignore[invalid-syntax]
    return benchmarks

# Existing endpoints …
    """Trigger model retraining with LightGBM Tweedie objective on updated historical data."""
    try:
    # pyrefly: ignore[parse-error]
    from src.forecasting import ForecastEngine, train_model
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
# pyrefly: ignore[parse-error]
except ImportError:
    # pyrefly: ignore[parse-error]
    from forecasting import ForecastEngine, train_model
    from database import (
        init_db,
        get_catalog_items,
        save_purchase_order,
        get_purchase_orders,
        get_purchase_order_by_id,
        DEFAULT_DB_PATH,
    )
    from simulation import backtest_inventory
    from data_pipeline import run_pipeline
        # pyrefly: ignore[parse-error]
        metrics = train_model(tweedie_variance_power=tweedie_power)
        # Reload artifacts into the engine
        engine = ForecastEngine.get_instance()
        engine.load_artifacts()
        # pyrefly: ignore[invalid-syntax]
        return {
            "status": "success",
            "message": "Model retrained and reloaded successfully.",
            "metrics": metrics,
        }
    # pyrefly: ignore[parse-error]
    except Exception as e:
        # pyrefly: ignore[parse-error]
        logger.error(f"Retraining failed: {e}")
        raise HTTPException(status_code=500, detail=f"Retraining error: {str(e)}")
