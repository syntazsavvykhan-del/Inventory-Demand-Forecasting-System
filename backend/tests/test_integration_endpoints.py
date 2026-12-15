"""Integration tests for newly added full-stack endpoints and SQLite synchronization."""

import pytest
from fastapi import HTTPException

import src.database as database
from src.api import (
    CreateCatalogItemRequest,
    UpdateCatalogItemRequest,
    add_catalog_item,
    patch_catalog_item,
    get_sku_sales_history,
    get_forecast,
    get_overview_summary,
    list_imports,
)
from src.database import init_db
from src.forecasting import ForecastEngine


def test_catalog_create_patch_and_history_endpoints(monkeypatch, tmp_path):
    """Verify POST /api/catalog, PATCH /api/catalog/{sku_id}, GET /api/sales-history/{sku_id}, /api/overview, and /api/imports."""
    test_db = tmp_path / "stockwise_test.db"
    monkeypatch.setattr(database, "DEFAULT_DB_PATH", test_db)
    init_db(seed_if_empty=True)
    engine = ForecastEngine.get_instance()
    engine.refresh_data_from_db()

    try:
        # 1. Create new SKU
        req = CreateCatalogItemRequest(
            sku_id="SKU-9001",
            name="Telemetry Gateway Pro",
            category="Industrial IoT",
            unit_price=199.5,
            current_stock=42,
            lead_time_days=6,
            min_order_qty=10,
            base_daily_demand=4.5,
            supplier="SensTek",
            location="dallas",
        )
        created = add_catalog_item(req)
        assert created["sku_id"] == "SKU-9001"
        assert created["current_stock"] == 42
        assert created["supplier"] == "SensTek"
        assert created["location"] == "dallas"

        # 2. Duplicate SKU raises 409
        with pytest.raises(HTTPException) as exc_dup:
            add_catalog_item(req)
        assert exc_dup.value.status_code == 409

        # 3. Adjust stock via PATCH
        patched = patch_catalog_item("SKU-9001", UpdateCatalogItemRequest(stock_delta=15))
        assert patched["current_stock"] == 57

        # 4. Sales history endpoint works for newly created SKU
        hist_body = get_sku_sales_history("SKU-9001", days=30)
        assert hist_body["sku_id"] == "SKU-9001"
        assert len(hist_body["history"]) == 30

        # 5. Forecast works for newly created SKU without crashing on unseen category
        fc_body = get_forecast("SKU-9001", horizon_days=14, model="xgboost")
        assert len(fc_body["daily_forecast"]) == 14

        # 6. Overview endpoint returns aggregated KPIs and sales trend
        ov_body = get_overview_summary(days=30)
        assert ov_body["total_skus"] >= 9
        assert len(ov_body["sales_trend"]) == 30

        # 7. Imports endpoint returns counts
        imp_body = list_imports()
        assert imp_body["counts"]["catalog_count"] >= 9
    finally:
        ForecastEngine._instance = None
