"""Integration tests for newly added full-stack endpoints, CORS, and upload validation/retraining."""

import asyncio
import io
import json
import pandas as pd
import pytest
from fastapi import HTTPException, UploadFile

import src.api as api
import src.database as database
import src.forecasting as forecasting
from src.api import (
    CreateCatalogItemRequest,
    UpdateCatalogItemRequest,
    _get_frontend_origins,
    add_catalog_item,
    patch_catalog_item,
    get_sku_sales_history,
    get_forecast,
    get_overview_summary,
    list_imports,
    upload_csv,
)
from src.database import init_db
from src.forecasting import ForecastEngine


def test_catalog_create_patch_and_history_endpoints(monkeypatch, tmp_path):
    """Verify POST /api/catalog, PATCH /api/catalog/{sku_id}, GET /api/sales-history/{sku_id}, /api/overview, and /api/imports."""
    test_db = tmp_path / "stockwise_test.db"
    monkeypatch.setattr(database, "DEFAULT_DB_PATH", test_db)
    monkeypatch.setattr(api, "DEFAULT_DB_PATH", test_db)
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


def test_cors_origins_env_merges_with_defaults(monkeypatch):
    """Verify configured FRONTEND_ORIGINS merges cleanly with Vite defaults."""
    monkeypatch.setenv("FRONTEND_ORIGINS", "https://stockwise.vercel.app/, https://preview.example.com")
    origins = _get_frontend_origins()
    assert "http://localhost:5173" in origins
    assert "https://stockwise.vercel.app" in origins
    assert "https://preview.example.com" in origins


def test_upload_validation_mapping_xlsx_and_retrain(monkeypatch, tmp_path):
    """Verify required mapping/column/SKU checks plus valid XLSX upload + 4-model retrain in isolated temp DB/models."""
    test_db = tmp_path / "upload_test.db"
    monkeypatch.setattr(database, "DEFAULT_DB_PATH", test_db)
    monkeypatch.setattr(api, "DEFAULT_DB_PATH", test_db)
    monkeypatch.setattr(api, "PROCESSED_DATA_PATH", tmp_path / "processed_daily_sales.csv")
    monkeypatch.setattr(forecasting, "PROCESSED_DATA_PATH", tmp_path / "processed_daily_sales.csv")
    monkeypatch.setattr(forecasting, "MODELS_DIR", tmp_path / "models")
    monkeypatch.setattr(forecasting, "MODEL_PATH", tmp_path / "models" / "lgbm.joblib")
    monkeypatch.setattr(forecasting, "RF_MODEL_PATH", tmp_path / "models" / "rf.joblib")
    monkeypatch.setattr(forecasting, "XGB_MODEL_PATH", tmp_path / "models" / "xgb.joblib")
    monkeypatch.setattr(forecasting, "LINEAR_MODEL_PATH", tmp_path / "models" / "lr.joblib")
    monkeypatch.setattr(forecasting, "METADATA_PATH", tmp_path / "models" / "meta.json")
    monkeypatch.setattr(forecasting, "BENCHMARKS_PATH", tmp_path / "models" / "benchmarks.json")

    init_db(seed_if_empty=True)
    ForecastEngine._instance = None

    try:
        # 1. Missing required column fails cleanly with 400
        bad_cols_csv = b"transaction_date,sku_id\n2026-11-16,SKU-1001\n"
        with pytest.raises(HTTPException) as exc_col:
            asyncio.run(upload_csv(UploadFile(filename="bad_cols.csv", file=io.BytesIO(bad_cols_csv)), column_mapping=None))
        assert exc_col.value.status_code == 400
        assert "Units Sold" in str(exc_col.value.detail)

        # 2. Unknown catalog SKU ID fails cleanly with 400
        bad_sku_csv = b"transaction_date,sku_id,units_sold\n2026-11-16,SKU-DOES-NOT-EXIST,5\n"
        with pytest.raises(HTTPException) as exc_sku:
            asyncio.run(upload_csv(UploadFile(filename="bad_sku.csv", file=io.BytesIO(bad_sku_csv)), column_mapping=None))
        assert exc_sku.value.status_code == 400
        assert "SKU-DOES-NOT-EXIST" in str(exc_sku.value.detail)

        # 3. Skipped required mapping key fails cleanly with 400
        good_csv = b"order_date,item_code,volume\n2026-11-16,SKU-1001,6\n"
        with pytest.raises(HTTPException) as exc_map:
            asyncio.run(
                upload_csv(
                    UploadFile(filename="skipped.csv", file=io.BytesIO(good_csv)),
                    column_mapping=json.dumps({"date": "order_date", "sku": "none", "units_sold": "volume"}),
                )
            )
        assert exc_map.value.status_code == 400

        # 4. Valid XLSX upload with custom column mapping succeeds, syncs SQLite, retrains & reloads all 4 models
        df_xlsx = pd.DataFrame([
            {"order_date": "2026-11-16", "item_code": "SKU-1001", "volume": 8, "stock_balance": 40},
            {"order_date": "2026-11-16", "item_code": "SKU-1002", "volume": 15, "stock_balance": 70},
        ])
        xlsx_buf = io.BytesIO()
        df_xlsx.to_excel(xlsx_buf, index=False, engine="openpyxl")
        xlsx_buf.seek(0)

        mapping_payload = json.dumps({
            "date": "order_date",
            "sku": "item_code",
            "units_sold": "volume",
            "on_hand": "stock_balance",
        })
        res = asyncio.run(
            upload_csv(
                UploadFile(filename="nov_snapshot.xlsx", file=xlsx_buf),
                column_mapping=mapping_payload,
            )
        )
        assert res["filename"] == "nov_snapshot.xlsx"
        assert res["rows_processed"] == 2
        assert res["db_rows_synced"] == 2
        assert set(res["models_trained"]) == {"lightgbm", "random_forest", "xgboost", "linear_regression"}
        assert sorted(res["skus_validated"]) == ["SKU-1001", "SKU-1002"]
        # Verify reloaded engine has all 4 models and updated stock from optional mapped column
        engine = ForecastEngine.get_instance()
        assert set(engine.models.keys()) == {"lightgbm", "random_forest", "xgboost", "linear_regression"}
        assert engine.catalog["SKU-1001"]["current_stock"] == 40
    finally:
        ForecastEngine._instance = None
        saved_test_raw = api.Path(__file__).resolve().parent.parent / "data" / "raw" / "nov_snapshot.xlsx"
        saved_test_raw.unlink(missing_ok=True)
