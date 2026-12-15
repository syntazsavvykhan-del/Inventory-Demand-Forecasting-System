"""Unit and Integration Tests for Data Pipeline, Demand Forecasting, SQLite, and FastAPI Service."""

import pytest
import sqlite3
import pandas as pd
from pathlib import Path
from src.api import (
    OrderPlacementRequest,
    get_catalog,
    get_forecast,
    get_reorder_recommendations,
    health_check,
    place_reorder,
    list_purchase_orders,
)
from src.forecasting import (
    LAG_PERIODS,
    ForecastEngine,
    PROCESSED_DATA_PATH,
    chronological_train_test_split,
    create_feature_pipeline,
    generate_synthetic_demand_data,
    load_catalog,
)
from src.data_pipeline import (
    clean_raw_transactions,
    aggregate_continuous_daily_matrix,
    run_pipeline,
    load_catalog_metadata,
)
from src.database import (
    init_db,
    get_db_connection,
    get_catalog_items,
    save_purchase_order,
    get_purchase_orders,
    DEFAULT_DB_PATH,
)
from fastapi import HTTPException


def test_catalog_structure():
    catalog = load_catalog()
    assert len(catalog) > 0
    for item in catalog:
        assert "sku_id" in item
        assert "name" in item
        assert "category" in item
        assert "unit_price" in item
        assert "lead_time_days" in item
        assert "current_stock" in item


def test_sqlite_database_initialization_and_seeding():
    init_db(seed_if_empty=True)
    assert DEFAULT_DB_PATH.exists()

    with get_db_connection() as conn:
        cursor = conn.cursor()
        # Verify all 3 required tables exist
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
        tables = [row[0] for row in cursor.fetchall()]
        assert "catalog" in tables
        assert "daily_sales" in tables
        assert "purchase_orders" in tables

        # Verify catalog seeded
        cursor.execute("SELECT COUNT(*) FROM catalog;")
        catalog_count = cursor.fetchone()[0]
        assert catalog_count >= 8

        # Verify daily_sales seeded
        cursor.execute("SELECT COUNT(*) FROM daily_sales;")
        sales_count = cursor.fetchone()[0]
        assert sales_count >= 5000


def test_data_pipeline_cleaning_and_standardization():
    raw_sample = pd.DataFrame([
        {"transaction_id": "T1", "transaction_date": "2025-03-01 10:15:00", "sku_id": "  SKU-1001 ", "quantity": "2", "unit_price": "1299.99"},
        {"transaction_id": "T2", "transaction_date": "03/01/2025 14:00", "sku_id": "SKU-1001", "quantity": "3", "unit_price": None},
        {"transaction_id": "T3", "transaction_date": "2025/03/02", "sku_id": "SKU-1002", "quantity": "1", "unit_price": "49.99"},
        {"transaction_id": "T4", "transaction_date": "INVALID_DATE", "sku_id": "SKU-1001", "quantity": "1", "unit_price": "1299.99"},
        {"transaction_id": "T5", "transaction_date": "2025-03-02 11:00:00", "sku_id": None, "quantity": "1", "unit_price": "1299.99"},
    ])
    catalog = load_catalog_metadata()
    cleaned = clean_raw_transactions(raw_sample, catalog=catalog)

    # Invalid date and missing SKU dropped
    assert len(cleaned) == 3
    # SKU trimmed and capitalized
    assert all(cleaned["sku_id"] == cleaned["sku_id"].str.strip())
    # Unit price imputed
    assert cleaned["unit_price"].isna().sum() == 0
    # Date standardized to YYYY-MM-DD
    assert set(cleaned["date"].tolist()) == {"2025-03-01", "2025-03-02"}


def test_continuous_daily_sku_matrix_aggregation():
    catalog = [
        {"sku_id": "SKU-A", "name": "Item A", "category": "Cat A", "unit_price": 10.0},
        {"sku_id": "SKU-B", "name": "Item B", "category": "Cat B", "unit_price": 20.0},
    ]
    cleaned = pd.DataFrame([
        {"date": "2025-01-01", "sku_id": "SKU-A", "quantity": 5.0, "unit_price": 10.0, "is_promotion": 0},
        {"date": "2025-01-03", "sku_id": "SKU-B", "quantity": 2.0, "unit_price": 20.0, "is_promotion": 1},
    ])
    matrix = aggregate_continuous_daily_matrix(cleaned, catalog=catalog)

    # 3 days (01, 02, 03) x 2 SKUs = 6 rows
    assert len(matrix) == 6
    assert set(matrix["date"]) == {"2025-01-01", "2025-01-02", "2025-01-03"}

    # Zero-sale days filled with 0
    day2_a = matrix[(matrix["date"] == "2025-01-02") & (matrix["sku_id"] == "SKU-A")].iloc[0]
    assert day2_a["demand"] == 0.0
    assert day2_a["transaction_count"] == 0
    assert day2_a["unit_price"] == 10.0


def test_data_pipeline_processed_file_creation():
    assert PROCESSED_DATA_PATH.exists()
    df = pd.read_csv(PROCESSED_DATA_PATH)
    assert len(df) > 0
    for col in ["date", "sku_id", "demand", "unit_price", "transaction_count"]:
        assert col in df.columns
    assert (df["demand"] >= 0).all()


def test_lag_features_creation():
    df = pd.read_csv(PROCESSED_DATA_PATH)
    features_df, feature_cols = create_feature_pipeline(df, lags=LAG_PERIODS, is_training=True)

    for lag in [1, 7, 14, 28]:
        assert f"lag_{lag}" in features_df.columns
        assert f"lag_{lag}" in feature_cols
        assert features_df[f"lag_{lag}"].isna().sum() == 0

    assert "rolling_mean_7" in features_df.columns
    assert "rolling_mean_14" in features_df.columns
    assert "rolling_mean_28" in features_df.columns
    assert "rolling_std_7" in features_df.columns
    assert "dayofweek" in features_df.columns
    assert "sku_category" in features_df.columns


def test_chronological_split():
    df = pd.read_csv(PROCESSED_DATA_PATH)
    features_df, _ = create_feature_pipeline(df, lags=LAG_PERIODS, is_training=True)
    train_df, test_df, split_date = chronological_train_test_split(features_df, test_days=30)

    assert len(train_df) > 0
    assert len(test_df) > 0
    assert train_df["date"].max() < test_df["date"].min()
    assert train_df["date"].max().strftime("%Y-%m-%d") <= split_date


def test_api_health_endpoint():
    res = health_check()
    assert res["status"] == "healthy"
    assert "model_metadata" in res
    assert "database" in res
    assert res["database"]["exists"] is True
    assert res["model_metadata"]["tweedie_variance_power"] == 1.5


def test_api_catalog_endpoint():
    items = get_catalog()
    assert len(items) >= 8
    first = items[0]
    assert "sku_id" in first
    assert "current_stock" in first
    assert "suggested_reorder_point" in first

    laptops = get_catalog(category="Laptops")
    assert len(laptops) > 0
    assert all(it["category"] == "Laptops" for it in laptops)


@pytest.mark.parametrize("horizon", [7, 14, 30, 60, 90])
def test_multi_horizon_forecasting_with_95_ci(horizon):
    """Test 7, 14, 30, 60, and 90-day horizons with 95% confidence intervals."""
    fc = get_forecast(sku_id="SKU-1001", horizon_days=horizon)
    assert fc["sku_id"] == "SKU-1001"
    assert fc["horizon_days"] == horizon
    assert len(fc["daily_forecast"]) == horizon
    assert fc["total_predicted_demand"] > 0
    assert fc["avg_daily_demand"] > 0
    assert fc["confidence_level"] == 0.95

    # Verify 95% confidence intervals exist and are consistent
    for day in fc["daily_forecast"]:
        assert day["predicted_demand"] >= 0
        assert "lower_ci_95" in day
        assert "upper_ci_95" in day
        assert day["upper_ci_95"] >= day["predicted_demand"]
        assert day["lower_ci_95"] <= day["predicted_demand"]


def test_api_forecast_unsupported_horizon():
    with pytest.raises(HTTPException) as exc_info:
        get_forecast(sku_id="SKU-1001", horizon_days=120)
    assert exc_info.value.status_code == 400


def test_api_forecast_unknown_sku():
    with pytest.raises(HTTPException) as exc_info:
        get_forecast(sku_id="NON_EXISTENT_SKU")
    assert exc_info.value.status_code == 404


def test_api_reorder_recommendations():
    reorder_summary = get_reorder_recommendations()
    assert reorder_summary["total_skus_evaluated"] >= 8
    assert "items" in reorder_summary
    assert len(reorder_summary["items"]) == reorder_summary["total_skus_evaluated"]

    single_sku_reorder = get_reorder_recommendations(sku_id="SKU-1001")
    assert single_sku_reorder["total_skus_evaluated"] == 1
    rec = single_sku_reorder["items"][0]
    assert rec["sku_id"] == "SKU-1001"
    assert rec["reorder_point"] > 0
    assert rec["safety_stock"] > 0


def test_place_reorder_persists_to_sqlite(monkeypatch, tmp_path):
    """Verify POST /api/reorder saves Purchase Orders into SQLite stockwise.db."""
    import src.database as database

    test_db_path = tmp_path / "stockwise.db"
    monkeypatch.setattr(database, "DEFAULT_DB_PATH", test_db_path)
    init_db(seed_if_empty=True)

    order = OrderPlacementRequest(
        sku_id="SKU-1003",
        order_quantity=30,
        notes="Automated replenish test",
    )
    res = place_reorder(order)
    assert res["status"] == "CONFIRMED"
    assert res["saved_to_db"] is True
    assert res["sku_id"] == "SKU-1003"
    assert res["order_quantity"] == 30
    assert res["total_cost"] > 0

    order_id = res["order_id"]

    # Verify directly from SQLite
    pos = get_purchase_orders(sku_id="SKU-1003")
    assert any(p["order_id"] == order_id for p in pos)

    # Verify through API endpoint
    api_orders = list_purchase_orders(sku_id="SKU-1003")
    assert any(o["order_id"] == order_id for o in api_orders)
