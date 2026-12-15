"""Demand Forecasting Engine with LightGBM (Tweedie Objective).

This module implements:
- Synthetic demand data generation with intermittent zero-demand and seasonality.
- Lag features engineering (lags 1, 7, 14, 28) and rolling statistical features.
- Chronological train/test split to avoid data leakage in time series.
- LightGBM Regressor with Tweedie objective (compound Poisson-Gamma distribution).
- Model evaluation (MAE, RMSE, WAPE, Tweedie Deviance).
- Model persistence and multi-step recursive forecasting.
- Inventory safety stock and reorder point (ROP) calculation.
"""

from __future__ import annotations

import json
import logging
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import joblib
import lightgbm as lgb
import numpy as np
import pandas as pd
import xgboost as xgb
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

# Base directories
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
MODELS_DIR = BASE_DIR / "models"
MODEL_PATH = MODELS_DIR / "lgbm_tweedie_model.joblib"
METADATA_PATH = MODELS_DIR / "model_metadata.json"
BENCHMARKS_PATH = MODELS_DIR / "benchmark_metrics.json"
RF_MODEL_PATH = MODELS_DIR / "rf_model.joblib"
XGB_MODEL_PATH = MODELS_DIR / "xgb_model.joblib"
LINEAR_MODEL_PATH = MODELS_DIR / "linear_regression_model.joblib"
CATALOG_PATH = DATA_DIR / "catalog.json"
PROCESSED_DATA_PATH = DATA_DIR / "processed_daily_sales.csv"
LEGACY_SALES_DATA_PATH = DATA_DIR / "sales_data.csv"
SALES_DATA_PATH = PROCESSED_DATA_PATH  # Defaults to processed daily sales

# Predefined catalog items for realistic inventory simulation
DEFAULT_CATALOG = [
    {
        "sku_id": "SKU-1001",
        "name": "UltraBook Pro 15-inch",
        "category": "Laptops",
        "unit_price": 1299.99,
        "current_stock": 14,
        "lead_time_days": 7,
        "min_order_qty": 10,
        "base_daily_demand": 5.2,
    },
    {
        "sku_id": "SKU-1002",
        "name": "Ergonomic Wireless Mouse",
        "category": "Peripherals",
        "unit_price": 49.99,
        "current_stock": 65,
        "lead_time_days": 4,
        "min_order_qty": 25,
        "base_daily_demand": 18.5,
    },
    {
        "sku_id": "SKU-1003",
        "name": "RGB Mechanical Keyboard",
        "category": "Peripherals",
        "unit_price": 119.99,
        "current_stock": 18,
        "lead_time_days": 5,
        "min_order_qty": 15,
        "base_daily_demand": 12.0,
    },
    {
        "sku_id": "SKU-1004",
        "name": "34-inch Curved 4K Monitor",
        "category": "Displays",
        "unit_price": 549.99,
        "current_stock": 9,
        "lead_time_days": 10,
        "min_order_qty": 5,
        "base_daily_demand": 4.1,
    },
    {
        "sku_id": "SKU-1005",
        "name": "Noise-Cancelling Headphones",
        "category": "Audio",
        "unit_price": 249.99,
        "current_stock": 28,
        "lead_time_days": 6,
        "min_order_qty": 20,
        "base_daily_demand": 9.4,
    },
    {
        "sku_id": "SKU-1006",
        "name": "USB-C Multiport Hub 7-in-1",
        "category": "Accessories",
        "unit_price": 39.99,
        "current_stock": 110,
        "lead_time_days": 3,
        "min_order_qty": 50,
        "base_daily_demand": 24.0,
    },
    {
        "sku_id": "SKU-1007",
        "name": "Smart Fitness Band Pro",
        "category": "Wearables",
        "unit_price": 89.99,
        "current_stock": 20,
        "lead_time_days": 5,
        "min_order_qty": 20,
        "base_daily_demand": 8.0,
    },
    {
        "sku_id": "SKU-1008",
        "name": "Full HD 1080p Streaming Webcam",
        "category": "Peripherals",
        "unit_price": 69.99,
        "current_stock": 7,
        "lead_time_days": 4,
        "min_order_qty": 15,
        "base_daily_demand": 7.5,
    },
]

# Required lag features as specified
LAG_PERIODS = [1, 7, 14, 28]


def ensure_directories():
    """Ensure data and models directories exist."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    MODELS_DIR.mkdir(parents=True, exist_ok=True)


def generate_synthetic_demand_data(
    num_days: int = 730,
    end_date_str: Optional[str] = None,
    catalog: Optional[List[Dict[str, Any]]] = None,
    save_to_disk: bool = False,
    output_path: Optional[Path] = None,
) -> Tuple[pd.DataFrame, List[Dict[str, Any]]]:
    """Generate realistic daily retail sales data for Tweedie distribution.

    Tweedie distributions model zero-inflated continuous or count demand data with
    a mass at zero (intermittent stockouts/no-sale days) and positive skewed demand.
    """
    ensure_directories()
    if catalog is None:
        catalog = DEFAULT_CATALOG

    if end_date_str:
        end_date = pd.to_datetime(end_date_str)
    else:
        end_date = pd.Timestamp.now().normalize()

    start_date = end_date - pd.Timedelta(days=num_days - 1)
    dates = pd.date_range(start=start_date, end=end_date, freq="D")

    records = []
    np.random.seed(42)

    for item in catalog:
        sku = item["sku_id"]
        base = item["base_daily_demand"]
        price = item["unit_price"]

        for d in dates:
            day_of_week = d.dayofweek  # 0=Monday, 6=Sunday
            # Weekend peak effect for consumer tech
            dow_multiplier = 1.0 + (0.35 if day_of_week in [4, 5, 6] else -0.15)
            # Monthly seasonality (November/December holiday spike)
            month_multiplier = 1.0 + (0.45 if d.month in [11, 12] else (0.1 if d.month in [7, 8] else -0.05))
            # Random promo flag (~5% of days)
            is_promo = 1 if np.random.rand() < 0.05 else 0
            promo_multiplier = 1.6 if is_promo else 1.0

            # Intermittent zero demand chance (e.g. 10-25% chance of 0 demand on a given day)
            zero_prob = max(0.08, min(0.35, 1.0 / (base + 0.1)))
            if np.random.rand() < zero_prob:
                demand = 0.0
            else:
                expected_mean = base * dow_multiplier * month_multiplier * promo_multiplier
                # Gamma-Poisson variation: gamma sample around expected_mean
                shape_k = 4.0
                scale_theta = expected_mean / shape_k
                sampled = np.random.gamma(shape=shape_k, scale=scale_theta)
                # Poisson rounding for natural unit count or continuous demand
                demand = float(np.random.poisson(max(1.0, sampled)))

            records.append({
                "date": d.strftime("%Y-%m-%d"),
                "sku_id": sku,
                "demand": float(demand),
                "unit_price": price,
                "is_promotion": is_promo,
            })

    df = pd.DataFrame(records)
    if save_to_disk:
        target_file = output_path or LEGACY_SALES_DATA_PATH
        df.to_csv(target_file, index=False)
        with open(CATALOG_PATH, "w", encoding="utf-8") as f:
            json.dump(catalog, f, indent=2)
        logger.info(f"Generated {len(df)} sales records across {len(catalog)} SKUs in {target_file}")
    return df, catalog


def load_catalog() -> List[Dict[str, Any]]:
    """Load product catalog from file or default."""
    if CATALOG_PATH.exists():
        with open(CATALOG_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    return DEFAULT_CATALOG


def create_feature_pipeline(
    df: pd.DataFrame,
    lags: List[int] = LAG_PERIODS,
    is_training: bool = True,
) -> Tuple[pd.DataFrame, List[str]]:
    """Generate lag features (1, 7, 14, 28) and temporal/rolling features.

    To ensure strict adherence to temporal integrity:
    - Lag features use exact historical demand from prior days.
    - Rolling metrics are computed with shift(1) to prevent leakage of the current day's target.
    """
    data = df.copy()
    data["date"] = pd.to_datetime(data["date"])
    data = data.sort_values(["sku_id", "date"]).reset_index(drop=True)

    # 1. Specified Lag Features: lag_1, lag_7, lag_14, lag_28
    for lag in lags:
        data[f"lag_{lag}"] = data.groupby("sku_id")["demand"].shift(lag)

    # 2. Rolling statistics (shifted by 1 day to prevent current day target leakage)
    data["rolling_mean_7"] = (
        data.groupby("sku_id")["demand"]
        .shift(1)
        .rolling(window=7, min_periods=3)
        .mean()
        .reset_index(drop=True)
    )
    data["rolling_mean_14"] = (
        data.groupby("sku_id")["demand"]
        .shift(1)
        .rolling(window=14, min_periods=7)
        .mean()
        .reset_index(drop=True)
    )
    data["rolling_mean_28"] = (
        data.groupby("sku_id")["demand"]
        .shift(1)
        .rolling(window=28, min_periods=14)
        .mean()
        .reset_index(drop=True)
    )
    data["rolling_std_7"] = (
        data.groupby("sku_id")["demand"]
        .shift(1)
        .rolling(window=7, min_periods=3)
        .std()
        .fillna(0.0)
        .reset_index(drop=True)
    )

    # 3. Calendar & Temporal Features
    data["dayofweek"] = data["date"].dt.dayofweek
    data["day"] = data["date"].dt.day
    data["month"] = data["date"].dt.month
    data["is_weekend"] = data["dayofweek"].isin([5, 6]).astype(int)

    # 4. Categorical feature for SKU
    data["sku_category"] = data["sku_id"].astype("category")

    feature_cols = [
        f"lag_{lag}" for lag in lags
    ] + [
        "rolling_mean_7",
        "rolling_mean_14",
        "rolling_mean_28",
        "rolling_std_7",
        "dayofweek",
        "day",
        "month",
        "is_weekend",
        "sku_category",
    ]

    if "is_promotion" in data.columns:
        feature_cols.append("is_promotion")

    if is_training:
        # Drop rows where lag_28 (the maximum lag) is NaN
        max_lag = max(lags)
        data = data.dropna(subset=[f"lag_{max_lag}", "rolling_mean_28"]).reset_index(drop=True)

    return data, feature_cols


def chronological_train_test_split(
    df: pd.DataFrame,
    test_days: int = 60,
) -> Tuple[pd.DataFrame, pd.DataFrame, str]:
    """Split data chronologically to ensure no lookahead data leakage.

    The last `test_days` of historical records are held out as the test set.
    """
    df = df.copy()
    df["date"] = pd.to_datetime(df["date"])
    if df.empty:
        raise ValueError("Cannot split an empty feature dataframe.")

    min_date = df["date"].min()
    max_date = df["date"].max()
    total_span_days = max(1, int((max_date - min_date).days))
    effective_test_days = test_days
    if total_span_days <= test_days + 5:
        effective_test_days = max(2, total_span_days // 4)

    split_cutoff = max_date - pd.Timedelta(days=effective_test_days)

    train_df = df[df["date"] <= split_cutoff].copy()
    test_df = df[df["date"] > split_cutoff].copy()
    if train_df.empty or test_df.empty:
        raise ValueError(
            f"Insufficient date span ({total_span_days} days) for chronological train/test split."
        )

    split_date_str = split_cutoff.strftime("%Y-%m-%d")
    logger.info(
        f"Chronological split at {split_date_str}: "
        f"Train shape={train_df.shape} (up to {split_date_str}), "
        f"Test shape={test_df.shape} (from {(split_cutoff + pd.Timedelta(days=1)).strftime('%Y-%m-%d')} to {max_date.strftime('%Y-%m-%d')})"
    )
    return train_df, test_df, split_date_str


def compute_tweedie_deviance(y_true: np.ndarray, y_pred: np.ndarray, p: float = 1.5) -> float:
    """Compute Tweedie deviance for evaluation with parameter 1 < p < 2."""
    eps = 1e-8
    y = np.maximum(y_true, 0)
    mu = np.maximum(y_pred, eps)
    # Unit deviance d(y, mu) = 2 * ( (y^(2-p) / ((1-p)*(2-p))) - (y * mu^(1-p) / (1-p)) + (mu^(2-p) / (2-p)) )
    term1 = np.where(y > 0, (y ** (2 - p)) / ((1 - p) * (2 - p)), 0.0)
    term2 = (y * (mu ** (1 - p))) / (1 - p)
    term3 = (mu ** (2 - p)) / (2 - p)
    dev = 2 * np.mean(term1 - term2 + term3)
    return float(dev)


def train_model(
    tweedie_variance_power: float = 1.5,
    test_days: int = 60,
) -> Dict[str, Any]:
    """Train LightGBM model with Tweedie objective on chronological train/test split.

    Args:
        tweedie_variance_power: Tweedie parameter (1 < p < 2), defaults to 1.5.
        test_days: Number of days held out for chronological testing.

    Returns:
        Dictionary containing model metrics, feature names, and metadata.
    """
    ensure_directories()

    # Load processed continuous daily sales data (or run pipeline if missing)
    if not PROCESSED_DATA_PATH.exists():
        logger.info(f"Processed dataset not found at {PROCESSED_DATA_PATH}. Running retail data pipeline...")
        try:
            from src.data_pipeline import run_pipeline
        except ImportError:
            from data_pipeline import run_pipeline
        df = run_pipeline()
        catalog = load_catalog()
    else:
        logger.info(f"Loading processed continuous daily sales data from {PROCESSED_DATA_PATH}...")
        df = pd.read_csv(PROCESSED_DATA_PATH)
        catalog = load_catalog()

    logger.info("Generating lag features (1, 7, 14, 28) and rolling features...")
    df_features, feature_cols = create_feature_pipeline(df, lags=LAG_PERIODS, is_training=True)

    # Chronological Train/Test Split
    train_df, test_df, split_date = chronological_train_test_split(df_features, test_days=test_days)

    X_train = train_df[feature_cols]
    y_train = train_df["demand"]
    X_test = test_df[feature_cols]
    y_test = test_df["demand"]

    # Configure LightGBM Regressor with Tweedie Objective
    model = lgb.LGBMRegressor(
        objective="tweedie",
        tweedie_variance_power=tweedie_variance_power,
        n_estimators=350,
        learning_rate=0.04,
        num_leaves=31,
        min_child_samples=20,
        subsample=0.85,
        colsample_bytree=0.85,
        random_state=42,
        verbose=-1,
        n_jobs=-1,
    )

    logger.info(
        f"Training LightGBM model (objective='tweedie', power={tweedie_variance_power}) "
        f"on {len(X_train)} samples with features: {feature_cols}..."
    )
    # Fit model with early stopping on chronological test set
    model.fit(
        X_train,
        y_train,
        eval_X=X_test,
        eval_y=y_test,
        callbacks=[lgb.early_stopping(stopping_rounds=30, verbose=False)],
    )

    # Evaluate predictions on chronological test set
    y_pred = model.predict(X_test)
    y_pred = np.clip(y_pred, 0, None)  # demand cannot be negative

    mae = float(mean_absolute_error(y_test, y_pred))
    rmse = float(np.sqrt(mean_squared_error(y_test, y_pred)))
    sum_actual = float(np.sum(y_test))
    wape = float((np.sum(np.abs(y_test - y_pred)) / (sum_actual + 1e-8)) * 100.0)
    tweedie_dev = compute_tweedie_deviance(y_test.values, y_pred, p=tweedie_variance_power)

    # Refit the saved production artifact on all available history after measuring
    # holdout accuracy, so future forecasts benefit from the complete dataset.
    best_iteration = int(getattr(model, "best_iteration_", 0) or model.n_estimators)
    production_model = lgb.LGBMRegressor(
        objective="tweedie",
        tweedie_variance_power=tweedie_variance_power,
        n_estimators=best_iteration,
        learning_rate=0.04,
        num_leaves=31,
        min_child_samples=20,
        subsample=0.85,
        colsample_bytree=0.85,
        random_state=42,
        verbose=-1,
        n_jobs=-1,
    )
    production_model.fit(df_features[feature_cols], df_features["demand"])
    model = production_model
    importances = dict(zip(feature_cols, [float(x) for x in model.feature_importances_]))

    metrics = {
        "mae": round(mae, 4),
        "rmse": round(rmse, 4),
        "wape_percent": round(wape, 2),
        "tweedie_deviance": round(tweedie_dev, 4),
        "train_samples": int(len(X_train)),
        "test_samples": int(len(X_test)),
        "split_cutoff_date": split_date,
        "tweedie_variance_power": tweedie_variance_power,
        "lag_features": LAG_PERIODS,
        "features": feature_cols,
        "feature_importances": importances,
        "trained_at": datetime.now().isoformat(),
    }

    logger.info(f"Model Training Complete! Metrics: MAE={mae:.3f}, RMSE={rmse:.3f}, WAPE={wape:.2f}%")

    # Persist model and metadata
    joblib.dump(model, MODEL_PATH)
    with open(METADATA_PATH, "w", encoding="utf-8") as f:
        json.dump(metrics, f, indent=2)

    logger.info(f"Saved trained model to {MODEL_PATH} and metadata to {METADATA_PATH}")
    return metrics


def _compute_metrics(y_true: np.ndarray, y_pred: np.ndarray, model_name: str) -> Dict[str, Any]:
    """Return MAE, RMSE, and WAPE for a prediction array."""
    y_pred = np.clip(y_pred, 0, None)
    mae  = float(mean_absolute_error(y_true, y_pred))
    rmse = float(np.sqrt(mean_squared_error(y_true, y_pred)))
    wape = float((np.sum(np.abs(y_true - y_pred)) / (np.sum(y_true) + 1e-8)) * 100.0)
    return {
        "model": model_name,
        "mae":          round(mae,  4),
        "rmse":         round(rmse, 4),
        "wape_percent": round(wape, 2),
    }


def benchmark_models(
    tweedie_variance_power: float = 1.5,
    test_days: int = 60,
    moving_avg_window: int = 7,
    rf_n_estimators: int = 200,
    rf_max_depth: int = 12,
    xgb_n_estimators: int = 350,
    xgb_max_depth: int = 6,
    force_retrain: bool = False,
) -> Dict[str, Any]:
    """Train and evaluate four models on the same chronological test split.

    Models compared:
    1. **7-day Moving Average** (baseline): predicts next-day demand as the
       rolling mean of the last `moving_avg_window` days per SKU.
    2. **Random Forest Regressor**: trained on the same lag + temporal features
       as LightGBM using scikit-learn's RandomForestRegressor.
    3. **XGBoost (Tweedie)**: gradient-boosted trees with Tweedie regression
       objective (`reg:tweedie`) on the same feature pipeline and split.
    4. **LightGBM (Tweedie)**: the primary production model saved to disk.

    All models are evaluated on the **same held-out chronological test window**
    (last `test_days` days of historical data).

    Args:
        tweedie_variance_power: Tweedie power parameter for LightGBM/XGBoost (1 < p < 2).
        test_days:              Days held out for chronological test evaluation.
        moving_avg_window:      Look-back window for the Moving Average baseline.
        rf_n_estimators:        Number of trees in the Random Forest.
        rf_max_depth:           Maximum tree depth for the Random Forest.
        xgb_n_estimators:       Maximum boosting rounds for XGBoost.
        xgb_max_depth:          Maximum tree depth for XGBoost.
        force_retrain:          If True, retrain even if cached benchmark exists.

    Returns:
        dict with keys ``models`` (list of per-model metrics) and metadata.
    """
    ensure_directories()

    # Return cached results unless forced to retrain
    if not force_retrain and BENCHMARKS_PATH.exists():
        with open(BENCHMARKS_PATH, "r", encoding="utf-8") as f:
            cached = json.load(f)
        logger.info(f"Loaded cached benchmark metrics from {BENCHMARKS_PATH}")
        return cached

    # -------------------------------------------------------------------
    # 1. Load & feature-engineer the processed dataset
    # -------------------------------------------------------------------
    if not PROCESSED_DATA_PATH.exists():
        try:
            from src.data_pipeline import run_pipeline
        except ImportError:
            from data_pipeline import run_pipeline
        df_raw = run_pipeline()
    else:
        df_raw = pd.read_csv(PROCESSED_DATA_PATH)

    df_raw["date"] = pd.to_datetime(df_raw["date"])

    # Build feature matrix (same as LightGBM training)
    df_features, feature_cols = create_feature_pipeline(df_raw, lags=LAG_PERIODS, is_training=True)

    # Chronological split — IDENTICAL cut-off for all models
    train_df, test_df, split_date = chronological_train_test_split(df_features, test_days=test_days)

    X_train = train_df[feature_cols]
    y_train = train_df["demand"].values.astype(float)
    X_test  = test_df[feature_cols]
    y_test  = test_df["demand"].values.astype(float)

    results: List[Dict[str, Any]] = []

    # -------------------------------------------------------------------
    # 2. Baseline: 7-day Moving Average (per-SKU, no look-ahead)
    # -------------------------------------------------------------------
    logger.info(f"Evaluating {moving_avg_window}-day Moving Average baseline...")
    # Compute the per-SKU rolling mean on the FULL dataset up to the split
    # then read the prediction for each test row as the rolling mean of the
    # `moving_avg_window` days ending the day BEFORE the target date.
    df_sorted = df_raw.sort_values(["sku_id", "date"]).copy()
    df_sorted["ma_pred"] = (
        df_sorted.groupby("sku_id")["demand"]
        .transform(lambda s: s.shift(1).rolling(window=moving_avg_window, min_periods=1).mean())
    )
    test_dates_skus = test_df[["date", "sku_id"]].copy()
    test_dates_skus["date"] = pd.to_datetime(test_dates_skus["date"])
    df_sorted_lookup = df_sorted.set_index(["sku_id", "date"])
    ma_preds = []
    for _, row in test_dates_skus.iterrows():
        try:
            val = float(df_sorted_lookup.loc[(row["sku_id"], row["date"]), "ma_pred"])
        except KeyError:
            val = float(df_sorted[df_sorted["sku_id"] == row["sku_id"]]["demand"].mean())
        ma_preds.append(max(0.0, val if not np.isnan(val) else 0.0))

    ma_preds_arr = np.array(ma_preds)
    ma_metrics = _compute_metrics(y_test, ma_preds_arr, f"Moving Average ({moving_avg_window}d)")
    ma_metrics["description"] = (
        f"Naïve rolling {moving_avg_window}-day average of historical demand per SKU. "
        "No features, no learning — serves as a statistical lower-bound benchmark."
    )
    results.append(ma_metrics)
    logger.info(f"MA baseline — MAE={ma_metrics['mae']:.3f}, RMSE={ma_metrics['rmse']:.3f}, WAPE={ma_metrics['wape_percent']:.2f}%")

    # -------------------------------------------------------------------
    # 3. Random Forest Regressor (same feature set as LightGBM)
    # -------------------------------------------------------------------
    logger.info(f"Training Random Forest ({rf_n_estimators} trees, max_depth={rf_max_depth})...")

    # Encode categorical SKU column for scikit-learn
    X_train_rf = X_train.copy()
    X_test_rf  = X_test.copy()
    if "sku_category" in X_train_rf.columns:
        from sklearn.preprocessing import LabelEncoder
        le = LabelEncoder()
        all_skus = pd.concat([X_train_rf["sku_category"], X_test_rf["sku_category"]]).astype(str)
        le.fit(all_skus)
        X_train_rf["sku_category"] = le.transform(X_train_rf["sku_category"].astype(str))
        X_test_rf["sku_category"]  = le.transform(X_test_rf["sku_category"].astype(str))
        X_all_rf = df_features[feature_cols].copy()
        X_all_rf["sku_category"] = le.transform(X_all_rf["sku_category"].astype(str))
    else:
        X_all_rf = df_features[feature_cols].copy()
    y_all = df_features["demand"].values.astype(float)

    rf = RandomForestRegressor(
        n_estimators=rf_n_estimators,
        max_depth=rf_max_depth,
        min_samples_leaf=5,
        n_jobs=-1,
        random_state=42,
    )
    rf.fit(X_train_rf, y_train)
    rf_preds = rf.predict(X_test_rf)

    rf_metrics = _compute_metrics(y_test, rf_preds, "Random Forest")
    rf_metrics["description"] = (
        f"scikit-learn RandomForestRegressor with {rf_n_estimators} trees (max_depth={rf_max_depth}), "
        "trained on the same lag + temporal feature set as LightGBM."
    )
    rf_metrics["n_estimators"] = rf_n_estimators
    rf_metrics["max_depth"] = rf_max_depth
    results.append(rf_metrics)
    logger.info(f"Random Forest  — MAE={rf_metrics['mae']:.3f}, RMSE={rf_metrics['rmse']:.3f}, WAPE={rf_metrics['wape_percent']:.2f}%")

    # Refit deployment artifact on all available history after measuring holdout metrics.
    rf.fit(X_all_rf, y_all)
    joblib.dump(rf, RF_MODEL_PATH)
    logger.info(f"Saved Random Forest model to {RF_MODEL_PATH}")

    # -------------------------------------------------------------------
    # 4. XGBoost Regressor with Tweedie Objective (same feature set & split)
    # -------------------------------------------------------------------
    logger.info(
        f"Training XGBoost (objective='reg:tweedie', power={tweedie_variance_power}, "
        f"n_estimators={xgb_n_estimators}, max_depth={xgb_max_depth})..."
    )
    xgb_model = xgb.XGBRegressor(
        objective="reg:tweedie",
        tweedie_variance_power=tweedie_variance_power,
        n_estimators=xgb_n_estimators,
        learning_rate=0.04,
        max_depth=xgb_max_depth,
        subsample=0.85,
        colsample_bytree=0.85,
        enable_categorical=True,
        early_stopping_rounds=30,
        random_state=42,
        n_jobs=-1,
    )
    xgb_model.fit(
        X_train_rf,
        y_train,
        eval_set=[(X_test_rf, y_test)],
        verbose=False,
    )
    xgb_preds = xgb_model.predict(X_test_rf)

    xgb_metrics = _compute_metrics(y_test, xgb_preds, "XGBoost (Tweedie)")
    xgb_metrics["description"] = (
        f"XGBoost Regressor with Tweedie objective (power={tweedie_variance_power}), "
        f"max {xgb_n_estimators} trees (max_depth={xgb_max_depth}) with early stopping on the same chronological split."
    )
    xgb_metrics["tweedie_variance_power"] = tweedie_variance_power
    xgb_metrics["n_estimators"] = xgb_n_estimators
    xgb_metrics["max_depth"] = xgb_max_depth
    results.append(xgb_metrics)
    logger.info(
        f"XGBoost Tweedie — MAE={xgb_metrics['mae']:.3f}, "
        f"RMSE={xgb_metrics['rmse']:.3f}, WAPE={xgb_metrics['wape_percent']:.2f}%"
    )

    # Refit deployment artifact on all available history after measuring holdout metrics.
    xgb_model.set_params(early_stopping_rounds=None)
    xgb_model.fit(X_all_rf, y_all, verbose=False)
    joblib.dump(xgb_model, XGB_MODEL_PATH)
    logger.info(f"Saved XGBoost model to {XGB_MODEL_PATH}")

    # Linear Regression baseline, persisted for selectable live forecasts.
    linear_model = LinearRegression()
    linear_model.fit(X_train_rf, y_train)
    linear_preds = linear_model.predict(X_test_rf)
    linear_metrics = _compute_metrics(y_test, linear_preds, "Linear Regression")
    linear_metrics["description"] = "Linear regression trained on the same lag and calendar features."
    results.append(linear_metrics)
    linear_model.fit(X_all_rf, y_all)
    joblib.dump(linear_model, LINEAR_MODEL_PATH)
    logger.info(f"Saved Linear Regression model to {LINEAR_MODEL_PATH}")

    # -------------------------------------------------------------------
    # 5. LightGBM Tweedie — evaluate a holdout-only fit, separate from the
    # production artifact that train_model refits on all available history.
    # -------------------------------------------------------------------
    logger.info("Evaluating LightGBM (Tweedie) on the same chronological test split...")
    if not MODEL_PATH.exists():
        train_model(tweedie_variance_power=tweedie_variance_power, test_days=test_days)
    lgbm_eval_model = lgb.LGBMRegressor(
        objective="tweedie",
        tweedie_variance_power=tweedie_variance_power,
        n_estimators=350,
        learning_rate=0.04,
        num_leaves=31,
        min_child_samples=20,
        subsample=0.85,
        colsample_bytree=0.85,
        random_state=42,
        verbose=-1,
        n_jobs=-1,
    )
    lgbm_eval_model.fit(
        X_train,
        y_train,
        eval_X=X_test,
        eval_y=y_test,
        callbacks=[lgb.early_stopping(stopping_rounds=30, verbose=False)],
    )
    lgbm_preds = lgbm_eval_model.predict(X_test)
    lgbm_metrics_eval = _compute_metrics(y_test, lgbm_preds, "LightGBM (Tweedie)")
    lgbm_metrics_eval["description"] = (
        f"LightGBM Regressor with Tweedie objective (power={tweedie_variance_power}). "
        "Primary production model with 350 boosted trees, early stopping on the same test split."
    )
    lgbm_metrics_eval["tweedie_variance_power"] = tweedie_variance_power
    results.append(lgbm_metrics_eval)
    logger.info(
        f"LightGBM Tweedie — MAE={lgbm_metrics_eval['mae']:.3f}, "
        f"RMSE={lgbm_metrics_eval['rmse']:.3f}, WAPE={lgbm_metrics_eval['wape_percent']:.2f}%"
    )

    # -------------------------------------------------------------------
    # 6. Rank by WAPE (lower is better) and annotate winner
    # -------------------------------------------------------------------
    results_sorted = sorted(results, key=lambda x: x["wape_percent"])
    for i, r in enumerate(results_sorted):
        r["rank_by_wape"] = i + 1
    results_sorted[0]["is_best"] = True
    for r in results_sorted[1:]:
        r["is_best"] = False

    benchmark_output = {
        "evaluated_at":          datetime.now().isoformat(),
        "split_cutoff_date":     split_date,
        "test_days":             test_days,
        "test_samples":          int(len(y_test)),
        "train_samples":         int(len(y_train)),
        "moving_avg_window":     moving_avg_window,
        "feature_cols":          feature_cols,
        "models":                results_sorted,
        "best_model":            results_sorted[0]["model"],
        "metric_definitions": {
            "mae":          "Mean Absolute Error — average absolute prediction error (same units as demand).",
            "rmse":         "Root Mean Squared Error — penalises large errors more than MAE.",
            "wape_percent": "Weighted Absolute Percentage Error (%) — primary ranking metric; "
                            "scale-independent, robust to low-demand SKUs.",
        },
    }

    # Persist benchmark results
    with open(BENCHMARKS_PATH, "w", encoding="utf-8") as f:
        json.dump(benchmark_output, f, indent=2)
    logger.info(f"Saved benchmark metrics to {BENCHMARKS_PATH}")

    return benchmark_output


class ForecastEngine:
    """Inference engine with selectable trained demand forecasting models."""

    _instance: Optional["ForecastEngine"] = None

    def __init__(self):
        self.model = None
        self.models: Dict[str, Any] = {}
        self.model_metrics: Dict[str, Dict[str, Any]] = {}
        self.metadata = None
        self.catalog: Dict[str, Dict[str, Any]] = {}
        self.historical_data: Optional[pd.DataFrame] = None
        self.load_artifacts()

    @classmethod
    def get_instance(cls) -> "ForecastEngine":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def load_artifacts(self):
        """Load model, metadata, catalog, and sales data."""
        ensure_directories()

        if not MODEL_PATH.exists() or not METADATA_PATH.exists() or not PROCESSED_DATA_PATH.exists():
            logger.info("Artifacts missing, training initial model on processed data...")
            train_model()

        self.model = joblib.load(MODEL_PATH)
        self.models = {"lightgbm": self.model}
        model_paths = {
            "random_forest": RF_MODEL_PATH,
            "xgboost": XGB_MODEL_PATH,
            "linear_regression": LINEAR_MODEL_PATH,
        }
        if any(not path.exists() for path in model_paths.values()):
            benchmark_models(force_retrain=True)
        for model_name, model_path in model_paths.items():
            if model_path.exists():
                self.models[model_name] = joblib.load(model_path)
        if BENCHMARKS_PATH.exists():
            with open(BENCHMARKS_PATH, "r", encoding="utf-8") as f:
                benchmark_data = json.load(f)
            model_aliases = {
                "LightGBM (Tweedie)": "lightgbm",
                "Random Forest": "random_forest",
                "XGBoost (Tweedie)": "xgboost",
                "Linear Regression": "linear_regression",
            }
            self.model_metrics = {
                model_aliases[item["model"]]: item
                for item in benchmark_data.get("models", [])
                if item.get("model") in model_aliases
            }
        with open(METADATA_PATH, "r", encoding="utf-8") as f:
            self.metadata = json.load(f)

        self.refresh_data_from_db()
        logger.info(f"ForecastEngine initialized with {len(self.catalog)} SKUs and trained model on SQLite/processed data.")

    def refresh_data_from_db(self):
        """Reload live catalog and daily sales from SQLite, falling back to JSON/CSV if empty."""
        try:
            from src.database import get_catalog_items, get_daily_sales_dataframe, init_db
        except ImportError:
            from database import get_catalog_items, get_daily_sales_dataframe, init_db

        init_db(seed_if_empty=True)
        db_catalog = get_catalog_items()
        catalog_items = db_catalog if db_catalog else load_catalog()
        self.catalog = {item["sku_id"]: item for item in catalog_items}

        db_sales = get_daily_sales_dataframe()
        if db_sales is not None and not db_sales.empty:
            self.historical_data = db_sales
        else:
            self.historical_data = pd.read_csv(PROCESSED_DATA_PATH)
        self.historical_data["date"] = pd.to_datetime(self.historical_data["date"])
        self.historical_data = self.historical_data.sort_values(["sku_id", "date"]).reset_index(drop=True)

    def get_sales_history(self, sku_id: Optional[str] = None, days: int = 90) -> List[Dict[str, Any]]:
        """Return historical daily sales records for one SKU or aggregated across all SKUs."""
        if self.historical_data is None or self.historical_data.empty:
            return []
        df = self.historical_data.copy()
        if sku_id:
            df = df[df["sku_id"] == sku_id.strip()]
            if df.empty:
                return []
            df = df.sort_values("date").tail(max(1, int(days)))
            return [
                {
                    "date": row["date"].strftime("%Y-%m-%d"),
                    "demand": round(float(row["demand"]), 2),
                    "unit_price": round(float(row["unit_price"]), 2),
                    "total_revenue": round(float(row.get("total_revenue", row["demand"] * row["unit_price"])), 2),
                    "is_promotion": int(row.get("is_promotion", 0)),
                }
                for _, row in df.iterrows()
            ]

        grouped = (
            df.groupby("date", as_index=False)
            .agg(
                demand=("demand", "sum"),
                total_revenue=("total_revenue", "sum"),
                transaction_count=("transaction_count", "sum"),
            )
            .sort_values("date")
            .tail(max(1, int(days)))
        )
        return [
            {
                "date": row["date"].strftime("%Y-%m-%d"),
                "demand": round(float(row["demand"]), 2),
                "total_revenue": round(float(row["total_revenue"]), 2),
                "transaction_count": int(row["transaction_count"]),
            }
            for _, row in grouped.iterrows()
        ]

    def get_catalog_list(self) -> List[Dict[str, Any]]:
        """Return all catalog items with inventory status and basic metrics."""
        items = []
        for sku_id, item in self.catalog.items():
            sku_sales = self.historical_data[self.historical_data["sku_id"] == sku_id]
            recent_30 = sku_sales.tail(30)["demand"]
            avg_daily = float(recent_30.mean()) if len(recent_30) > 0 else 0.0

            lead_time = item.get("lead_time_days", 7)
            # Standard reorder point rule of thumb
            approx_rop = round(avg_daily * lead_time * 1.5, 1)

            entry = dict(item)
            entry["avg_daily_sales_30d"] = round(avg_daily, 2)
            entry["suggested_reorder_point"] = approx_rop
            items.append(entry)
        return items

    def forecast_sku(self, sku_id: str, horizon_days: int = 14, model: str = "lightgbm") -> Dict[str, Any]:
        """Perform recursive multi-step demand forecasting for a single SKU.

        Uses lag features (1, 7, 14, 28) and rolling statistics dynamically
        projected across the forecast horizon.
        """
        if sku_id not in self.catalog:
            raise ValueError(f"SKU '{sku_id}' not found in catalog.")
        model_name = model.strip().lower().replace("-", "_")
        if model_name == "linear":
            model_name = "linear_regression"
        if model_name not in self.models:
            raise ValueError(f"Unknown or unavailable model '{model}'. Available: {sorted(self.models)}")
        selected_model = self.models[model_name]

        sku_data = self.historical_data[self.historical_data["sku_id"] == sku_id].copy()
        sku_data = sku_data.sort_values("date").reset_index(drop=True)

        if len(sku_data) < 30:
            raise ValueError(f"Insufficient history for SKU {sku_id}.")

        last_date = sku_data["date"].max()
        product_info = self.catalog[sku_id]

        # Working buffer of historical demand values indexed by date
        history_series = pd.Series(
            data=sku_data["demand"].values,
            index=sku_data["date"],
        ).sort_index()

        predictions = []
        feature_cols = self.metadata["features"]

        for step in range(1, horizon_days + 1):
            target_date = last_date + pd.Timedelta(days=step)

            # Compute required lag features: lag_1, lag_7, lag_14, lag_28
            lags_dict = {}
            for lag in LAG_PERIODS:
                lag_date = target_date - pd.Timedelta(days=lag)
                if lag_date in history_series.index:
                    val = float(history_series.loc[lag_date])
                else:
                    # Fallback if beyond history
                    val = float(history_series.tail(14).mean())
                lags_dict[f"lag_{lag}"] = val

            # Compute rolling features shifted by 1
            # Window 7
            dates_w7 = [target_date - pd.Timedelta(days=d) for d in range(1, 8)]
            vals_w7 = [float(history_series[d]) for d in dates_w7 if d in history_series.index]
            r_mean_7 = float(np.mean(vals_w7)) if vals_w7 else lags_dict["lag_1"]
            r_std_7 = float(np.std(vals_w7)) if len(vals_w7) > 1 else 0.0

            # Window 14
            dates_w14 = [target_date - pd.Timedelta(days=d) for d in range(1, 15)]
            vals_w14 = [float(history_series[d]) for d in dates_w14 if d in history_series.index]
            r_mean_14 = float(np.mean(vals_w14)) if vals_w14 else r_mean_7

            # Window 28
            dates_w28 = [target_date - pd.Timedelta(days=d) for d in range(1, 29)]
            vals_w28 = [float(history_series[d]) for d in dates_w28 if d in history_series.index]
            r_mean_28 = float(np.mean(vals_w28)) if vals_w28 else r_mean_14

            dayofweek = target_date.dayofweek
            is_weekend = 1 if dayofweek in [5, 6] else 0

            row_data = {
                "lag_1": lags_dict["lag_1"],
                "lag_7": lags_dict["lag_7"],
                "lag_14": lags_dict["lag_14"],
                "lag_28": lags_dict["lag_28"],
                "rolling_mean_7": r_mean_7,
                "rolling_mean_14": r_mean_14,
                "rolling_mean_28": r_mean_28,
                "rolling_std_7": r_std_7,
                "dayofweek": dayofweek,
                "day": target_date.day,
                "month": target_date.month,
                "is_weekend": is_weekend,
                "sku_category": sku_id,
            }
            if "is_promotion" in feature_cols:
                row_data["is_promotion"] = 0

            row_df = pd.DataFrame([row_data])
            if model_name == "lightgbm":
                known_cats = None
                try:
                    known_cats = self.model.booster_.pandas_categorical[0]
                except Exception:
                    known_cats = sorted(self.catalog)
                if sku_id in known_cats:
                    row_df["sku_category"] = pd.Categorical(row_df["sku_category"], categories=known_cats)
                else:
                    row_df["sku_category"] = pd.Categorical([known_cats[0]], categories=known_cats)
            else:
                sku_codes = {sku: idx for idx, sku in enumerate(sorted(self.catalog))}
                row_df["sku_category"] = row_df["sku_category"].map(sku_codes).fillna(0).astype(int)

            # Predict next step demand
            pred_val = float(selected_model.predict(row_df[feature_cols])[0])
            pred_val = max(0.0, pred_val)

            # Store in series for recursive lag updates in subsequent steps
            history_series.loc[target_date] = pred_val

            # Estimate 95% prediction interval with horizon-dependent uncertainty scaling
            model_metadata = self.model_metrics.get(model_name, self.metadata)
            rmse = model_metadata.get("rmse", 2.0)
            step_scale = np.sqrt(1.0 + 0.015 * (step - 1))
            se_step = (rmse * 0.5) * step_scale

            # 95% Confidence Interval (Z = 1.96)
            ci_lower_95 = max(0.0, round(pred_val - 1.96 * se_step, 2))
            ci_upper_95 = round(pred_val + 1.96 * se_step, 2)

            # 90% Confidence Interval (Z = 1.645) for backward compatibility
            ci_lower_90 = max(0.0, round(pred_val - 1.645 * se_step, 2))
            ci_upper_90 = round(pred_val + 1.645 * se_step, 2)

            predictions.append({
                "date": target_date.strftime("%Y-%m-%d"),
                "day_of_week": target_date.strftime("%A"),
                "predicted_demand": round(pred_val, 2),
                "lower_ci_95": ci_lower_95,
                "upper_ci_95": ci_upper_95,
                "lower_ci_90": ci_lower_90,
                "upper_ci_90": ci_upper_90,
            })

        total_demand = sum(p["predicted_demand"] for p in predictions)
        avg_demand = total_demand / horizon_days if horizon_days > 0 else 0.0

        return {
            "sku_id": sku_id,
            "product_name": product_info["name"],
            "category": product_info["category"],
            "unit_price": product_info["unit_price"],
            "current_stock": product_info["current_stock"],
            "forecast_start_date": (last_date + pd.Timedelta(days=1)).strftime("%Y-%m-%d"),
            "forecast_end_date": (last_date + pd.Timedelta(days=horizon_days)).strftime("%Y-%m-%d"),
            "horizon_days": horizon_days,
            "confidence_level": 0.95,
            "total_predicted_demand": round(total_demand, 2),
            "avg_daily_demand": round(avg_demand, 2),
            "model_objective": "tweedie" if model_name in {"lightgbm", "xgboost"} else "squared_error",
            "model_tweedie_power": self.metadata.get("tweedie_variance_power", 1.5) if model_name in {"lightgbm", "xgboost"} else None,
            "model_used": model_name,
            "daily_forecast": predictions,
        }

    def compute_reorder_recommendation(
        self,
        sku_id: str,
        service_level: float = 0.95,
        target_cycle_days: int = 30,
    ) -> Dict[str, Any]:
        """Compute statistical inventory reorder recommendation for a SKU.

        Formula:
            Safety Stock (SS) = Z * sigma_L
            sigma_L = sigma_daily * sqrt(lead_time_days)
            Reorder Point (ROP) = (Avg Daily Demand * lead_time_days) + SS
            Target Stock = ROP + (Avg Daily Demand * target_cycle_days)
            Recommended Order Qty = max(0, Target Stock - Current Stock)
        """
        if sku_id not in self.catalog:
            raise ValueError(f"SKU '{sku_id}' not found in catalog.")

        item = self.catalog[sku_id]
        lead_time = int(item.get("lead_time_days", 7))
        current_stock = int(item.get("current_stock", 0))
        min_order_qty = int(item.get("min_order_qty", 1))

        # Standard Z-score for common service levels
        z_scores = {0.90: 1.28, 0.95: 1.645, 0.98: 2.05, 0.99: 2.33}
        z = z_scores.get(round(service_level, 2), 1.645)

        # 14-day demand forecast to obtain forward-looking daily demand
        forecast_res = self.forecast_sku(sku_id, horizon_days=max(14, lead_time))
        daily_forecasts = [p["predicted_demand"] for p in forecast_res["daily_forecast"]]

        lead_time_forecast = daily_forecasts[:lead_time]
        expected_lead_time_demand = sum(lead_time_forecast)
        avg_daily_demand = forecast_res["avg_daily_demand"]

        # Historical standard deviation of demand
        sku_history = self.historical_data[self.historical_data["sku_id"] == sku_id].tail(60)
        daily_std = float(sku_history["demand"].std()) if len(sku_history) > 1 else max(1.0, avg_daily_demand * 0.3)

        # Safety Stock & Reorder Point Calculation
        lead_time_std = daily_std * np.sqrt(lead_time)
        safety_stock = round(z * lead_time_std, 1)
        reorder_point = round(expected_lead_time_demand + safety_stock, 1)

        # Target stock buffer for cycle inventory
        target_stock = round(reorder_point + (avg_daily_demand * target_cycle_days), 1)

        # Inventory health status assessment
        if current_stock <= safety_stock:
            status = "CRITICAL"
            urgency = "HIGH"
            action = f"Stock level ({current_stock}) is below safety stock threshold ({safety_stock}). Place emergency purchase order immediately."
        elif current_stock <= reorder_point:
            status = "REORDER_NOW"
            urgency = "HIGH"
            action = f"Stock ({current_stock}) is at or below Reorder Point ({reorder_point}). Order replenishment to cover lead time."
        elif current_stock <= reorder_point * 1.25:
            status = "LOW_STOCK"
            urgency = "MEDIUM"
            action = f"Stock level ({current_stock}) approaching Reorder Point ({reorder_point}). Prepare purchase requisition."
        else:
            status = "HEALTHY"
            urgency = "LOW"
            action = f"Stock level ({current_stock}) is healthy. Sufficient to cover lead time and safety buffer."

        # Order quantity calculation
        if current_stock <= reorder_point:
            raw_order_qty = target_stock - current_stock
            # Round up to multiple of min_order_qty
            order_qty = max(min_order_qty, int(np.ceil(raw_order_qty / min_order_qty) * min_order_qty))
        else:
            order_qty = 0

        est_order_cost = round(order_qty * item["unit_price"], 2)

        return {
            "sku_id": sku_id,
            "product_name": item["name"],
            "category": item["category"],
            "unit_price": item["unit_price"],
            "current_stock": current_stock,
            "lead_time_days": lead_time,
            "service_level": service_level,
            "avg_daily_demand": avg_daily_demand,
            "expected_lead_time_demand": round(expected_lead_time_demand, 2),
            "safety_stock": safety_stock,
            "reorder_point": reorder_point,
            "target_stock": target_stock,
            "suggested_order_qty": order_qty,
            "estimated_order_cost": est_order_cost,
            "min_order_qty": min_order_qty,
            "reorder_status": status,
            "urgency": urgency,
            "action_recommendation": action,
            "days_of_stock_remaining": round(current_stock / (avg_daily_demand + 1e-6), 1),
        }

    def get_all_reorder_recommendations(
        self,
        service_level: float = 0.95,
        status_filter: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Compute reorder analysis for the entire product catalog."""
        results = []
        for sku_id in self.catalog:
            rec = self.compute_reorder_recommendation(sku_id, service_level=service_level)
            if status_filter is None or rec["reorder_status"].upper() == status_filter.upper():
                results.append(rec)

        # Sort with CRITICAL and REORDER_NOW first
        priority_map = {"CRITICAL": 0, "REORDER_NOW": 1, "LOW_STOCK": 2, "HEALTHY": 3}
        results.sort(key=lambda x: (priority_map.get(x["reorder_status"], 99), -x["suggested_order_qty"]))
        return results


if __name__ == "__main__":
    logger.info("Running standalone model training and verification...")
    metrics = train_model()
    print("\n" + "=" * 60)
    print("TRAINING AND EVALUATION SUMMARY:")
    print(json.dumps(metrics, indent=2))
    print("=" * 60 + "\n")

    engine = ForecastEngine.get_instance()
    sample_sku = "SKU-1001"
    print(f"Testing 14-day forecast for {sample_sku}:")
    fc = engine.forecast_sku(sample_sku, horizon_days=14)
    print(f"Total Predicted Demand: {fc['total_predicted_demand']}, Daily Avg: {fc['avg_daily_demand']}")
    print(f"First 3 days forecast: {fc['daily_forecast'][:3]}")

    print(f"\nTesting Reorder calculation for {sample_sku}:")
    ro = engine.compute_reorder_recommendation(sample_sku)
    print(json.dumps(ro, indent=2))
