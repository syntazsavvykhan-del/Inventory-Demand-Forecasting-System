"""Retail Data Pipeline: Ingestion, Cleaning, and Continuous Daily SKU Aggregation.

This module implements:
- Ingestion of raw retail transaction records from data/raw/*.csv
- Fallback realistic synthetic raw retail transaction generator (with dirty data:
  mixed date formats, nulls, negative quantities/returns, varied timestamps)
- Data cleaning: missing value handling, whitespace trimming, invalid record filtering
- Date standardization: parses diverse datetime formats into standard YYYY-MM-DD
- Continuous Daily SKU Sales Matrix: Cartesian product of all calendar days and SKUs,
  guaranteeing zero gaps in the time-series and filling zero-sale days with 0.
- Persistence to data/processed_daily_sales.csv for downstream model training.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

# Base Paths
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
RAW_DIR = DATA_DIR / "raw"
PROCESSED_FILE = DATA_DIR / "processed_daily_sales.csv"
CATALOG_PATH = DATA_DIR / "catalog.json"


def ensure_pipeline_directories() -> None:
    """Ensure data and raw directories exist."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    RAW_DIR.mkdir(parents=True, exist_ok=True)


def load_catalog_metadata() -> List[Dict[str, Any]]:
    """Load product catalog dictionary from SQLite if available, falling back to catalog.json."""
    try:
        from src.database import get_catalog_items, DEFAULT_DB_PATH
        if DEFAULT_DB_PATH.exists():
            db_items = get_catalog_items()
            if db_items:
                return db_items
    except Exception:
        pass

    if CATALOG_PATH.exists():
        with open(CATALOG_PATH, "r", encoding="utf-8") as f:
            return json.load(f)

    # Fallback default catalog if catalog.json does not exist yet
    default_catalog = [
        {"sku_id": "SKU-1001", "name": "UltraBook Pro 15-inch", "category": "Laptops", "unit_price": 1299.99, "lead_time_days": 7, "min_order_qty": 10, "base_daily_demand": 5.2},
        {"sku_id": "SKU-1002", "name": "Ergonomic Wireless Mouse", "category": "Peripherals", "unit_price": 49.99, "lead_time_days": 4, "min_order_qty": 25, "base_daily_demand": 18.5},
        {"sku_id": "SKU-1003", "name": "RGB Mechanical Keyboard", "category": "Peripherals", "unit_price": 119.99, "lead_time_days": 5, "min_order_qty": 15, "base_daily_demand": 12.0},
        {"sku_id": "SKU-1004", "name": "34-inch Curved 4K Monitor", "category": "Displays", "unit_price": 549.99, "lead_time_days": 10, "min_order_qty": 5, "base_daily_demand": 4.1},
        {"sku_id": "SKU-1005", "name": "Noise-Cancelling Headphones", "category": "Audio", "unit_price": 249.99, "lead_time_days": 6, "min_order_qty": 20, "base_daily_demand": 9.4},
        {"sku_id": "SKU-1006", "name": "USB-C Multiport Hub 7-in-1", "category": "Accessories", "unit_price": 39.99, "lead_time_days": 3, "min_order_qty": 50, "base_daily_demand": 24.0},
        {"sku_id": "SKU-1007", "name": "Smart Fitness Band Pro", "category": "Wearables", "unit_price": 89.99, "lead_time_days": 5, "min_order_qty": 20, "base_daily_demand": 8.0},
        {"sku_id": "SKU-1008", "name": "Full HD 1080p Streaming Webcam", "category": "Peripherals", "unit_price": 69.99, "lead_time_days": 4, "min_order_qty": 15, "base_daily_demand": 7.5},
    ]
    with open(CATALOG_PATH, "w", encoding="utf-8") as f:
        json.dump(default_catalog, f, indent=2)
    return default_catalog


def generate_sample_raw_transactions(
    num_days: int = 730,
    output_filename: str = "retail_transactions_raw.csv",
) -> Path:
    """Generate realistic raw transactional logs with real-world messiness.

    Features simulated:
    - Multiple individual customer baskets per day.
    - Mixed date formats ('YYYY-MM-DD HH:MM:SS', 'MM/DD/YYYY', 'YYYY/MM/DD', ISO strings).
    - Missing fields (null customer_id, occasional null price or quantity).
    - Trailing/leading whitespace around SKU IDs.
    - Intermittent zero sales days (naturally occurring when no customer purchases).
    - Customer returns (negative quantity) and promotional flags.
    """
    ensure_pipeline_directories()
    catalog = load_catalog_metadata()
    out_path = RAW_DIR / output_filename

    end_date = pd.Timestamp.now().normalize()
    start_date = end_date - pd.Timedelta(days=num_days - 1)
    dates = pd.date_range(start=start_date, end=end_date, freq="D")

    records = []
    np.random.seed(101)
    tx_counter = 100000

    date_format_choices = [
        "%Y-%m-%d %H:%M:%S",
        "%m/%d/%Y %H:%M",
        "%Y/%m/%d %H:%M:%S",
        "%Y-%m-%d",
    ]

    for d in dates:
        # Determine if this day is a promo day
        is_promo = 1 if np.random.rand() < 0.06 else 0
        dow = d.dayofweek
        weekend_boost = 1.35 if dow in [4, 5, 6] else 0.9
        season_boost = 1.4 if d.month in [11, 12] else 1.0

        for item in catalog:
            sku = item["sku_id"]
            base = item["base_daily_demand"]
            price = item["unit_price"]

            # Probability of zero sales on this day
            zero_prob = max(0.08, min(0.35, 1.0 / (base + 0.1)))
            if np.random.rand() < zero_prob:
                continue

            # Expected number of customer transactions for this SKU today
            lambda_tx = max(1.0, (base / 1.8) * weekend_boost * season_boost * (1.5 if is_promo else 1.0))
            num_tx = np.random.poisson(lambda_tx)

            for _ in range(num_tx):
                tx_counter += 1
                # Random time during business hours (8am - 10pm)
                hour = np.random.randint(8, 22)
                minute = np.random.randint(0, 60)
                second = np.random.randint(0, 60)
                tx_time = d + pd.Timedelta(hours=hour, minutes=minute, seconds=second)

                # Format date string with varying format to test standardization
                fmt = np.random.choice(date_format_choices, p=[0.5, 0.25, 0.15, 0.1])
                tx_date_str = tx_time.strftime(fmt)

                # Basket quantity (mostly 1 to 3 items, rarely higher)
                qty = int(np.random.choice([1, 2, 3, 4, 5], p=[0.65, 0.20, 0.08, 0.05, 0.02]))

                # Intentional real-world data noise:
                # 1. Whitespace in SKU ID
                sku_val = f" {sku} " if np.random.rand() < 0.05 else sku

                # 2. Occasional missing unit_price
                price_val = None if np.random.rand() < 0.01 else price

                # 3. Occasional missing customer ID
                cust_id = None if np.random.rand() < 0.08 else f"CUST-{np.random.randint(1000, 9999)}"

                # 4. Occasional return transaction (-1 quantity)
                if np.random.rand() < 0.02:
                    qty = -1

                channel = np.random.choice(["Online", "Retail Store", "Mobile App"], p=[0.5, 0.35, 0.15])

                records.append({
                    "transaction_id": f"TX-{tx_counter}",
                    "transaction_date": tx_date_str,
                    "sku_id": sku_val,
                    "quantity": qty,
                    "unit_price": price_val,
                    "channel": channel,
                    "customer_id": cust_id,
                    "is_promotion": is_promo,
                })

    # Add a few dirty/null rows intentionally for cleaning tests
    records.append({
        "transaction_id": f"TX-{tx_counter + 1}",
        "transaction_date": "INVALID_DATE_STRING",
        "sku_id": "SKU-1001",
        "quantity": 1,
        "unit_price": 1299.99,
        "channel": "Online",
        "customer_id": "CUST-9999",
        "is_promotion": 0,
    })
    records.append({
        "transaction_id": f"TX-{tx_counter + 2}",
        "transaction_date": "2025-05-10 12:00:00",
        "sku_id": None,  # Missing SKU
        "quantity": 2,
        "unit_price": 49.99,
        "channel": "Retail Store",
        "customer_id": "CUST-9998",
        "is_promotion": 0,
    })

    raw_df = pd.DataFrame(records)
    raw_df.to_csv(out_path, index=False)
    logger.info(f"Generated sample raw retail transactions: {len(raw_df)} rows saved to {out_path}")
    return out_path


def load_raw_transactions(raw_dir: Optional[Path] = None) -> pd.DataFrame:
    """Load all raw transaction CSV files from data/raw/ directory."""
    target_dir = raw_dir or RAW_DIR
    ensure_pipeline_directories()

    csv_files = list(target_dir.glob("*.csv"))
    if not csv_files:
        logger.warning(f"No raw transaction files found in {target_dir}. Generating synthetic transactions...")
        generate_sample_raw_transactions()
        csv_files = list(target_dir.glob("*.csv"))

    dfs = []
    for f in csv_files:
        logger.info(f"Loading raw transaction file: {f.name}")
        df_part = pd.read_csv(f, dtype=str)
        dfs.append(df_part)

    combined_df = pd.concat(dfs, ignore_index=True)
    logger.info(f"Loaded {len(combined_df)} total raw transaction records across {len(csv_files)} files.")
    return combined_df


def clean_raw_transactions(
    df: pd.DataFrame,
    catalog: Optional[List[Dict[str, Any]]] = None,
    require_quantity: bool = False,
    require_valid_skus: bool = False,
) -> pd.DataFrame:
    """Clean raw retail transactions:

    - Standardize column names
    - Filter missing or blank SKU IDs and normalize SKU strings
    - Standardize dates across disparate string/timestamp formats
    - Impute missing unit prices using catalog reference prices
    - Handle invalid and return quantities
    """
    cleaned = df.copy()

    # 1. Standardize column names (lowercase, stripped)
    cleaned.columns = [str(c).strip().lower() for c in cleaned.columns]

    # Map candidate date columns
    date_col = next(
        (c for c in ["transaction_date", "date", "timestamp", "order_date", "date_logged"] if c in cleaned.columns),
        None,
    )
    if not date_col:
        raise ValueError(f"Missing required Date column. Found columns: {list(cleaned.columns)}")

    # 2. Clean SKU IDs
    sku_col = next(
        (c for c in ["sku_id", "sku", "product_id", "item_id", "item_code", "product_code"] if c in cleaned.columns),
        None,
    )
    if not sku_col:
        raise ValueError(f"Missing required SKU ID column. Found columns: {list(cleaned.columns)}")

    initial_count = len(cleaned)

    # Drop records where SKU is null or empty
    cleaned = cleaned.dropna(subset=[sku_col]).copy()
    cleaned[sku_col] = cleaned[sku_col].astype(str).str.strip().str.upper()
    cleaned = cleaned[cleaned[sku_col] != ""]
    cleaned = cleaned[cleaned[sku_col] != "NAN"]

    if catalog is None:
        catalog = load_catalog_metadata()
    catalog_skus = {str(item["sku_id"]).strip().upper() for item in catalog}

    if require_valid_skus:
        if cleaned.empty:
            raise ValueError("No non-empty SKU ID rows found in uploaded file.")
        unknown_skus = sorted(set(cleaned[sku_col].tolist()) - catalog_skus)
        if unknown_skus:
            sample_unknown = ", ".join(unknown_skus[:8])
            suffix = f" (+{len(unknown_skus) - 8} more)" if len(unknown_skus) > 8 else ""
            raise ValueError(
                f"Unknown catalog SKU ID(s): {sample_unknown}{suffix}. "
                "Ensure every uploaded SKU matches an existing SKU in the catalog."
            )

    # 3. Standardize Dates
    cleaned["standard_date"] = pd.to_datetime(cleaned[date_col], errors="coerce", format="mixed")
    # Drop records where date couldn't be parsed
    invalid_dates_count = cleaned["standard_date"].isna().sum()
    if invalid_dates_count > 0:
        logger.warning(f"Dropping {invalid_dates_count} records with unparseable dates.")
        cleaned = cleaned.dropna(subset=["standard_date"]).copy()

    if cleaned.empty:
        raise ValueError("No rows with valid parseable dates remained after cleaning.")

    cleaned["date"] = cleaned["standard_date"].dt.strftime("%Y-%m-%d")

    # 4. Clean Quantity
    qty_col = next(
        (c for c in ["quantity", "qty", "units", "units_sold", "quantity_ordered", "volume", "demand"] if c in cleaned.columns),
        None,
    )
    if not qty_col:
        if require_quantity:
            raise ValueError(
                f"Missing required Units Sold / Quantity column. Found columns: {list(cleaned.columns)}"
            )
        cleaned["quantity"] = 1.0
    else:
        parsed_qty = pd.to_numeric(cleaned[qty_col], errors="coerce")
        if require_quantity and parsed_qty.isna().all():
            raise ValueError(f"Column '{qty_col}' contains no valid numeric quantity values.")
        cleaned["quantity"] = parsed_qty.fillna(1.0)

    # In retail transactions, return items have quantity < 0. For sales demand aggregation,
    # returns either offset daily demand or are clipped to avoid negative daily sales.
    # We retain the raw signed quantity so returns offset net purchases, but daily total is clipped >= 0.

    # 5. Clean Unit Price (Impute from catalog if missing)
    catalog_prices = {item["sku_id"]: float(item.get("unit_price", 0.0)) for item in catalog}

    price_col = next(
        (c for c in ["unit_price", "price", "item_price", "unit_cost", "cost_price", "cogs", "wholesale_price"] if c in cleaned.columns),
        None,
    )
    if price_col and price_col in cleaned.columns:
        cleaned["unit_price"] = pd.to_numeric(cleaned[price_col], errors="coerce")
    else:
        cleaned["unit_price"] = np.nan

    # Fill missing unit prices using catalog lookup
    cleaned["unit_price"] = cleaned["unit_price"].fillna(cleaned[sku_col].map(catalog_prices))
    cleaned["unit_price"] = cleaned["unit_price"].fillna(29.99)  # generic fallback

    # 6. Promotion flag
    promo_col = next((c for c in ["is_promotion", "is_promo", "promo"] if c in cleaned.columns), None)
    if promo_col and promo_col in cleaned.columns:
        cleaned["is_promotion"] = pd.to_numeric(cleaned[promo_col], errors="coerce").fillna(0).astype(int)
    else:
        cleaned["is_promotion"] = 0

    cleaned["sku_id"] = cleaned[sku_col]
    cols_to_keep = ["date", "sku_id", "quantity", "unit_price", "is_promotion"]
    cleaned = cleaned[cols_to_keep]

    logger.info(f"Cleaned raw transactions: {initial_count} initial -> {len(cleaned)} cleaned records.")
    return cleaned


def aggregate_continuous_daily_matrix(
    cleaned_df: pd.DataFrame,
    catalog: Optional[List[Dict[str, Any]]] = None,
) -> pd.DataFrame:
    """Aggregate transactional data into a continuous daily SKU sales matrix.

    Key Requirements:
    1. Sum quantities per (date, sku_id).
    2. Construct full Cartesian product: [all_dates] x [all_catalog_skus].
    3. Fill zero-sale days with 0 demand.
    4. Forward-fill or populate unit prices and metadata for zero-sale days.
    """
    if catalog is None:
        catalog = load_catalog_metadata()

    catalog_map = {item["sku_id"]: item for item in catalog}
    all_skus = list(catalog_map.keys())

    # Step 1: Aggregate raw transactions by date and sku_id
    grouped = (
        cleaned_df.groupby(["date", "sku_id"])
        .agg(
            demand=("quantity", "sum"),
            transaction_count=("quantity", "count"),
            unit_price=("unit_price", "mean"),
            is_promotion=("is_promotion", "max"),
        )
        .reset_index()
    )

    # Net daily demand should not be negative (returns cannot exceed sales into negative stock)
    grouped["demand"] = grouped["demand"].clip(lower=0.0)

    # Step 2: Determine global date span
    min_date = pd.to_datetime(cleaned_df["date"].min())
    max_date = pd.to_datetime(cleaned_df["date"].max())
    full_dates = pd.date_range(start=min_date, end=max_date, freq="D").strftime("%Y-%m-%d")

    logger.info(
        f"Creating continuous daily grid across {len(full_dates)} days "
        f"({min_date.strftime('%Y-%m-%d')} to {max_date.strftime('%Y-%m-%d')}) for {len(all_skus)} SKUs."
    )

    # Step 3: Cartesian Product: Every date for every SKU
    grid = pd.MultiIndex.from_product(
        [full_dates, all_skus],
        names=["date", "sku_id"],
    ).to_frame().reset_index(drop=True)

    # Step 4: Left join aggregated sales onto full grid
    matrix = pd.merge(grid, grouped, on=["date", "sku_id"], how="left")

    # Step 5: Fill zero-sale days with 0
    zero_days_count = matrix["demand"].isna().sum()
    matrix["demand"] = matrix["demand"].fillna(0.0)
    matrix["transaction_count"] = matrix["transaction_count"].fillna(0).astype(int)
    matrix["is_promotion"] = matrix["is_promotion"].fillna(0).astype(int)

    # Populate unit price and metadata from catalog
    for sku, item in catalog_map.items():
        sku_mask = matrix["sku_id"] == sku
        catalog_price = item.get("unit_price", 29.99)
        matrix.loc[sku_mask, "unit_price"] = matrix.loc[sku_mask, "unit_price"].fillna(catalog_price)
        matrix.loc[sku_mask, "product_name"] = item.get("name", sku)
        matrix.loc[sku_mask, "category"] = item.get("category", "General")

    # Calculate total daily revenue
    matrix["total_revenue"] = (matrix["demand"] * matrix["unit_price"]).round(2)

    # Sort strictly by SKU and chronological date
    matrix = matrix.sort_values(["sku_id", "date"]).reset_index(drop=True)

    zero_pct = (matrix["demand"] == 0).mean() * 100.0
    logger.info(
        f"Daily SKU matrix created: {len(matrix)} total records. "
        f"Zero-sale days filled: {zero_days_count} ({zero_pct:.1f}% zero-demand days)."
    )
    return matrix


def run_pipeline(
    raw_dir: Optional[Path] = None,
    output_path: Optional[Path] = None,
) -> pd.DataFrame:
    """Execute complete data pipeline: Load -> Clean -> Standardize -> Aggregate -> Save."""
    ensure_pipeline_directories()
    dest = output_path or PROCESSED_FILE

    logger.info("Step 1: Ingesting raw retail transactions...")
    raw_df = load_raw_transactions(raw_dir=raw_dir)

    logger.info("Step 2: Cleaning missing values and standardizing dates...")
    catalog = load_catalog_metadata()
    cleaned_df = clean_raw_transactions(raw_df, catalog=catalog)

    logger.info("Step 3: Aggregating into continuous daily SKU sales matrix...")
    daily_matrix = aggregate_continuous_daily_matrix(cleaned_df, catalog=catalog)

    logger.info(f"Step 4: Saving processed sales matrix to {dest}...")
    daily_matrix.to_csv(dest, index=False)
    logger.info(f"Pipeline successfully completed! File saved at {dest} ({len(daily_matrix)} rows).")

    return daily_matrix


if __name__ == "__main__":
    df_result = run_pipeline()
    print("\n" + "=" * 60)
    print("PROCESSED DAILY SKU SALES MATRIX PREVIEW:")
    print(df_result.head(10)[["date", "sku_id", "demand", "unit_price", "transaction_count", "total_revenue"]])
    print(f"\nTotal Rows: {len(df_result)}, Date Range: {df_result['date'].min()} to {df_result['date'].max()}")
    print("=" * 60)
