"""SQLite Database Layer for StockWise Demand Forecasting and Inventory Reordering.

Stores:
1. Catalog (`catalog` table): SKU metadata, pricing, current stock, lead times.
2. Historical Daily Sales (`daily_sales` table): Continuous daily SKU sales matrix.
3. Purchase Orders (`purchase_orders` table): Generated replenishment purchase orders (POs).
"""

from __future__ import annotations

import json
import logging
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, Generator, List, Optional

import pandas as pd

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

# Base Directories and Paths
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DEFAULT_DB_PATH = BASE_DIR / "stockwise.db"
CATALOG_PATH = DATA_DIR / "catalog.json"
PROCESSED_SALES_PATH = DATA_DIR / "processed_daily_sales.csv"


def get_db_path(custom_path: Optional[Path] = None) -> Path:
    """Return configured SQLite database file path."""
    return custom_path or DEFAULT_DB_PATH


@contextmanager
def get_db_connection(db_path: Optional[Path] = None) -> Generator[sqlite3.Connection, None, None]:
    """Context manager for SQLite connection with row_factory enabled."""
    target_path = get_db_path(db_path)
    target_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(target_path), timeout=30.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        yield conn
        conn.commit()
    except Exception as e:
        conn.rollback()
        logger.error(f"Database transaction error: {e}")
        raise
    finally:
        conn.close()


def init_db(db_path: Optional[Path] = None, seed_if_empty: bool = True) -> None:
    """Initialize database schema with tables and indexes, and seed if empty."""
    target_path = get_db_path(db_path)
    logger.info(f"Initializing SQLite database at: {target_path}")

    with get_db_connection(target_path) as conn:
        cursor = conn.cursor()

        # 1. SKU Catalog Table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS catalog (
                sku_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                category TEXT NOT NULL,
                unit_price REAL NOT NULL,
                current_stock INTEGER NOT NULL DEFAULT 0,
                lead_time_days INTEGER NOT NULL DEFAULT 7,
                min_order_qty INTEGER NOT NULL DEFAULT 1,
                base_daily_demand REAL DEFAULT 5.0,
                supplier TEXT DEFAULT 'StockWise Vendor',
                location TEXT DEFAULT 'bayonne',
                image TEXT DEFAULT './assets/camera_360.jpg',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)

        # Migrate older catalog tables without UI metadata columns
        existing_cols = {
            row[1] for row in cursor.execute("PRAGMA table_info(catalog);").fetchall()
        }
        if "supplier" not in existing_cols:
            cursor.execute("ALTER TABLE catalog ADD COLUMN supplier TEXT DEFAULT 'StockWise Vendor';")
        if "location" not in existing_cols:
            cursor.execute("ALTER TABLE catalog ADD COLUMN location TEXT DEFAULT 'bayonne';")
        if "image" not in existing_cols:
            cursor.execute("ALTER TABLE catalog ADD COLUMN image TEXT DEFAULT './assets/camera_360.jpg';")

        # 2. Historical Daily Sales Table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS daily_sales (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date TEXT NOT NULL,
                sku_id TEXT NOT NULL,
                demand REAL NOT NULL DEFAULT 0.0,
                unit_price REAL NOT NULL,
                transaction_count INTEGER NOT NULL DEFAULT 0,
                total_revenue REAL NOT NULL DEFAULT 0.0,
                is_promotion INTEGER NOT NULL DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (sku_id) REFERENCES catalog (sku_id),
                UNIQUE (date, sku_id)
            );
        """)

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_daily_sales_sku_date 
            ON daily_sales (sku_id, date);
        """)
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_daily_sales_date 
            ON daily_sales (date);
        """)

        # 3. Purchase Orders (POs) Table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS purchase_orders (
                order_id TEXT PRIMARY KEY,
                sku_id TEXT NOT NULL,
                product_name TEXT NOT NULL,
                order_quantity INTEGER NOT NULL,
                unit_price REAL NOT NULL,
                total_cost REAL NOT NULL,
                lead_time_days INTEGER NOT NULL,
                placed_at TEXT NOT NULL,
                estimated_delivery_date TEXT NOT NULL,
                reorder_status_before TEXT,
                projected_stock_after INTEGER NOT NULL,
                status TEXT NOT NULL DEFAULT 'CONFIRMED',
                notes TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (sku_id) REFERENCES catalog (sku_id)
            );
        """)

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_po_sku 
            ON purchase_orders (sku_id);
        """)
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_po_placed_at 
            ON purchase_orders (placed_at);
        """)

        # 4. Data Imports History Table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS imports (
                import_id TEXT PRIMARY KEY,
                file_name TEXT NOT NULL,
                file_type TEXT NOT NULL,
                imported_at TEXT NOT NULL,
                records_processed INTEGER NOT NULL DEFAULT 0,
                successful_records INTEGER NOT NULL DEFAULT 0,
                failed_records INTEGER NOT NULL DEFAULT 0,
                status TEXT NOT NULL DEFAULT 'Completed',
                user_name TEXT NOT NULL DEFAULT 'Supply Operations',
                file_size_label TEXT DEFAULT '0 KB',
                details_json TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)

        # Backfill rich UI metadata for seeded SKUs when still blank/default
        _default_sku_meta = {
            "SKU-1001": ("Apex Dynamics", "bayonne", "./assets/camera_360.jpg"),
            "SKU-1002": ("SensTek", "bayonne", "./assets/iot_sensor.jpg"),
            "SKU-1003": ("HyperGear", "dallas", "./assets/theta_camera.jpg"),
            "SKU-1004": ("Apex Dynamics", "rotterdam", "./assets/camera_360.jpg"),
            "SKU-1005": ("Theta", "bayonne", "./assets/theta_camera.jpg"),
            "SKU-1006": ("SensTek", "dallas", "./assets/iot_sensor.jpg"),
            "SKU-1007": ("Jaunt", "rotterdam", "./assets/theta_camera.jpg"),
            "SKU-1008": ("Jaunt", "bayonne", "./assets/camera_360.jpg"),
        }
        for sku_id, (sup, loc, img) in _default_sku_meta.items():
            cursor.execute("""
                UPDATE catalog
                SET supplier = COALESCE(NULLIF(supplier, 'StockWise Vendor'), ?),
                    location = CASE WHEN location IS NULL OR location = '' THEN ? ELSE location END,
                    image = CASE WHEN image IS NULL OR image = '' THEN ? ELSE image END
                WHERE sku_id = ?;
            """, (sup, loc, img, sku_id))
            cursor.execute("""
                UPDATE catalog
                SET location = ?
                WHERE sku_id = ? AND location = 'bayonne' AND ? != 'bayonne';
            """, (loc, sku_id, loc))
            cursor.execute("""
                UPDATE catalog
                SET image = ?
                WHERE sku_id = ? AND image = './assets/camera_360.jpg' AND ? != './assets/camera_360.jpg';
            """, (img, sku_id, img))

    if seed_if_empty:
        sync_from_files_if_empty(target_path)


def seed_catalog(items: List[Dict[str, Any]], db_path: Optional[Path] = None) -> int:
    """Insert or update SKU catalog items in SQLite."""
    with get_db_connection(db_path) as conn:
        cursor = conn.cursor()
        now = datetime.now().isoformat()
        inserted = 0
        for it in items:
            cursor.execute("""
                INSERT INTO catalog (
                    sku_id, name, category, unit_price, current_stock,
                    lead_time_days, min_order_qty, base_daily_demand,
                    supplier, location, image, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(sku_id) DO UPDATE SET
                    name = excluded.name,
                    category = excluded.category,
                    unit_price = excluded.unit_price,
                    current_stock = excluded.current_stock,
                    lead_time_days = excluded.lead_time_days,
                    min_order_qty = excluded.min_order_qty,
                    base_daily_demand = excluded.base_daily_demand,
                    supplier = excluded.supplier,
                    location = excluded.location,
                    image = excluded.image,
                    updated_at = excluded.updated_at;
            """, (
                it["sku_id"],
                it["name"],
                it.get("category", "General"),
                float(it["unit_price"]),
                int(it.get("current_stock", 0)),
                int(it.get("lead_time_days", 7)),
                int(it.get("min_order_qty", 1)),
                float(it.get("base_daily_demand", 5.0)),
                it.get("supplier", "StockWise Vendor"),
                it.get("location", "bayonne"),
                it.get("image", "./assets/camera_360.jpg"),
                now,
            ))
            inserted += 1
    logger.info(f"Seeded {inserted} catalog items into SQLite.")
    return inserted


def seed_daily_sales_from_df(df: pd.DataFrame, db_path: Optional[Path] = None) -> int:
    """Bulk insert daily sales records into daily_sales table."""
    records = []
    for _, row in df.iterrows():
        records.append((
            str(row["date"]),
            str(row["sku_id"]),
            float(row["demand"]),
            float(row["unit_price"]),
            int(row.get("transaction_count", 0)),
            float(row.get("total_revenue", round(row["demand"] * row["unit_price"], 2))),
            int(row.get("is_promotion", 0)),
        ))

    with get_db_connection(db_path) as conn:
        cursor = conn.cursor()
        cursor.executemany("""
            INSERT OR REPLACE INTO daily_sales (
                date, sku_id, demand, unit_price, transaction_count, total_revenue, is_promotion
            ) VALUES (?, ?, ?, ?, ?, ?, ?);
        """, records)
        count = len(records)

    logger.info(f"Seeded {count} daily sales records into SQLite daily_sales table.")
    return count


def sync_from_files_if_empty(db_path: Optional[Path] = None) -> None:
    """Populate catalog and sales from JSON/CSV files if database is fresh."""
    target_path = get_db_path(db_path)
    with get_db_connection(target_path) as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM catalog;")
        catalog_count = cursor.fetchone()[0]
        cursor.execute("SELECT COUNT(*) FROM daily_sales;")
        sales_count = cursor.fetchone()[0]

    # Seed catalog if empty
    if catalog_count == 0 and CATALOG_PATH.exists():
        with open(CATALOG_PATH, "r", encoding="utf-8") as f:
            catalog_items = json.load(f)
        seed_catalog(catalog_items, db_path=target_path)

    # Seed daily sales if empty
    if sales_count == 0 and PROCESSED_SALES_PATH.exists():
        df_sales = pd.read_csv(PROCESSED_SALES_PATH)
        seed_daily_sales_from_df(df_sales, db_path=target_path)


# ============================================================================
# CRUD Functions: Catalog
# ============================================================================

def get_catalog_items(
    category: Optional[str] = None,
    search: Optional[str] = None,
    db_path: Optional[Path] = None,
) -> List[Dict[str, Any]]:
    """Retrieve all catalog items from SQLite with optional filtering."""
    query = "SELECT * FROM catalog WHERE 1=1"
    params: List[Any] = []

    if category:
        query += " AND LOWER(category) = LOWER(?)"
        params.append(category.strip())

    if search:
        query += " AND (LOWER(sku_id) LIKE ? OR LOWER(name) LIKE ?)"
        term = f"%{search.strip().lower()}%"
        params.extend([term, term])

    query += " ORDER BY sku_id ASC;"

    with get_db_connection(db_path) as conn:
        cursor = conn.cursor()
        cursor.execute(query, params)
        rows = cursor.fetchall()
        return [dict(row) for row in rows]


def get_catalog_item_by_id(sku_id: str, db_path: Optional[Path] = None) -> Optional[Dict[str, Any]]:
    """Get single SKU item by ID."""
    with get_db_connection(db_path) as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM catalog WHERE sku_id = ?;", (sku_id.strip(),))
        row = cursor.fetchone()
        return dict(row) if row else None


def update_catalog_stock(sku_id: str, new_stock: int, db_path: Optional[Path] = None) -> bool:
    """Update inventory stock level for a SKU in SQLite."""
    with get_db_connection(db_path) as conn:
        cursor = conn.cursor()
        cursor.execute("""
            UPDATE catalog 
            SET current_stock = ?, updated_at = CURRENT_TIMESTAMP
            WHERE sku_id = ?;
        """, (max(0, int(new_stock)), sku_id.strip()))
        return cursor.rowcount > 0


def create_catalog_item(
    item: Dict[str, Any],
    seed_sales_days: int = 35,
    db_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Create a new SKU in catalog and seed baseline daily_sales if none exist."""
    sku_clean = item["sku_id"].strip()
    now_iso = datetime.now().isoformat()
    base_demand = float(item.get("base_daily_demand", 5.0))
    unit_price = float(item["unit_price"])

    with get_db_connection(db_path) as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT sku_id FROM catalog WHERE sku_id = ?;", (sku_clean,))
        if cursor.fetchone() is not None:
            raise ValueError(f"SKU '{sku_clean}' already exists in catalog.")

        cursor.execute("""
            INSERT INTO catalog (
                sku_id, name, category, unit_price, current_stock,
                lead_time_days, min_order_qty, base_daily_demand,
                supplier, location, image, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
        """, (
            sku_clean,
            item["name"].strip(),
            item.get("category", "General").strip() or "General",
            unit_price,
            max(0, int(item.get("current_stock", 0))),
            max(1, int(item.get("lead_time_days", 7))),
            max(1, int(item.get("min_order_qty", 1))),
            max(0.5, base_demand),
            (item.get("supplier") or "StockWise Vendor").strip(),
            (item.get("location") or "bayonne").strip().lower(),
            item.get("image") or "./assets/iot_sensor.jpg",
            now_iso,
        ))

        cursor.execute("SELECT COUNT(*) FROM daily_sales WHERE sku_id = ?;", (sku_clean,))
        existing_sales = cursor.fetchone()[0]
        if existing_sales == 0 and seed_sales_days > 0:
            max_date_row = cursor.execute("SELECT MAX(date) FROM daily_sales;").fetchone()
            end_dt = (
                datetime.strptime(max_date_row[0], "%Y-%m-%d").date()
                if max_date_row and max_date_row[0]
                else datetime.now().date()
            )
            sales_rows = []
            for offset in range(seed_sales_days - 1, -1, -1):
                d = end_dt - timedelta(days=offset)
                weekend_mult = 1.18 if d.weekday() in (4, 5) else 0.96
                demand_val = round(max(0.0, base_demand * weekend_mult), 2)
                tx_cnt = max(1, int(round(demand_val)))
                sales_rows.append((
                    d.isoformat(),
                    sku_clean,
                    demand_val,
                    unit_price,
                    tx_cnt,
                    round(demand_val * unit_price, 2),
                    0,
                ))
            cursor.executemany("""
                INSERT OR REPLACE INTO daily_sales (
                    date, sku_id, demand, unit_price, transaction_count, total_revenue, is_promotion
                ) VALUES (?, ?, ?, ?, ?, ?, ?);
            """, sales_rows)

        cursor.execute("SELECT * FROM catalog WHERE sku_id = ?;", (sku_clean,))
        return dict(cursor.fetchone())


def update_catalog_item(
    sku_id: str,
    current_stock: Optional[int] = None,
    stock_delta: Optional[int] = None,
    unit_price: Optional[float] = None,
    lead_time_days: Optional[int] = None,
    min_order_qty: Optional[int] = None,
    supplier: Optional[str] = None,
    location: Optional[str] = None,
    db_path: Optional[Path] = None,
) -> Optional[Dict[str, Any]]:
    """Adjust stock or metadata for an existing SKU and return updated row."""
    sku_clean = sku_id.strip()
    with get_db_connection(db_path) as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM catalog WHERE sku_id = ?;", (sku_clean,))
        row = cursor.fetchone()
        if row is None:
            return None
        current = dict(row)

        next_stock = int(current["current_stock"])
        if current_stock is not None:
            next_stock = max(0, int(current_stock))
        elif stock_delta is not None:
            next_stock = max(0, next_stock + int(stock_delta))

        cursor.execute("""
            UPDATE catalog
            SET current_stock = ?,
                unit_price = ?,
                lead_time_days = ?,
                min_order_qty = ?,
                supplier = ?,
                location = ?,
                updated_at = CURRENT_TIMESTAMP
            WHERE sku_id = ?;
        """, (
            next_stock,
            float(unit_price) if unit_price is not None else float(current["unit_price"]),
            int(lead_time_days) if lead_time_days is not None else int(current["lead_time_days"]),
            int(min_order_qty) if min_order_qty is not None else int(current["min_order_qty"]),
            supplier if supplier is not None else current.get("supplier", "StockWise Vendor"),
            location if location is not None else current.get("location", "bayonne"),
            sku_clean,
        ))
        cursor.execute("SELECT * FROM catalog WHERE sku_id = ?;", (sku_clean,))
        return dict(cursor.fetchone())


# ============================================================================
# CRUD Functions: Purchase Orders
# ============================================================================

def save_purchase_order(order: Dict[str, Any], db_path: Optional[Path] = None) -> Dict[str, Any]:
    """Save a new Purchase Order into SQLite and update catalog stock level."""
    target_path = get_db_path(db_path)
    now_str = order.get("placed_at") or datetime.now().isoformat()

    with get_db_connection(target_path) as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO purchase_orders (
                order_id, sku_id, product_name, order_quantity,
                unit_price, total_cost, lead_time_days, placed_at,
                estimated_delivery_date, reorder_status_before,
                projected_stock_after, status, notes
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
        """, (
            order["order_id"],
            order["sku_id"],
            order["product_name"],
            int(order["order_quantity"]),
            float(order["unit_price"]),
            float(order["total_cost"]),
            int(order["lead_time_days"]),
            now_str,
            order["estimated_delivery_date"],
            order.get("reorder_status_before", "UNKNOWN"),
            int(order["projected_stock_after"]),
            order.get("status", "CONFIRMED"),
            order.get("notes", ""),
        ))

        # Also update current stock in SQLite catalog
        cursor.execute("""
            UPDATE catalog 
            SET current_stock = ?, updated_at = CURRENT_TIMESTAMP
            WHERE sku_id = ?;
        """, (int(order["projected_stock_after"]), order["sku_id"]))

    logger.info(f"Saved Purchase Order {order['order_id']} for {order['sku_id']} into SQLite.")
    return order


def get_purchase_orders(
    sku_id: Optional[str] = None,
    limit: int = 100,
    db_path: Optional[Path] = None,
) -> List[Dict[str, Any]]:
    """Retrieve Purchase Orders from SQLite."""
    query = "SELECT * FROM purchase_orders WHERE 1=1"
    params: List[Any] = []

    if isinstance(sku_id, str) and sku_id.strip():
        query += " AND sku_id = ?"
        params.append(sku_id.strip())

    limit_val = int(limit) if isinstance(limit, (int, float)) else 100
    query += " ORDER BY created_at DESC LIMIT ?;"
    params.append(limit_val)

    with get_db_connection(db_path) as conn:
        cursor = conn.cursor()
        cursor.execute(query, params)
        rows = cursor.fetchall()
        return [dict(row) for row in rows]


def get_purchase_order_by_id(order_id: str, db_path: Optional[Path] = None) -> Optional[Dict[str, Any]]:
    """Get single Purchase Order by order_id."""
    with get_db_connection(db_path) as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM purchase_orders WHERE order_id = ?;", (order_id.strip(),))
        row = cursor.fetchone()
        return dict(row) if row else None


# ============================================================================
# CRUD Functions: Daily Sales
# ============================================================================

def get_daily_sales_dataframe(
    sku_id: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    db_path: Optional[Path] = None,
) -> pd.DataFrame:
    """Retrieve sales records from SQLite as a pandas DataFrame."""
    query = "SELECT date, sku_id, demand, unit_price, transaction_count, total_revenue, is_promotion FROM daily_sales WHERE 1=1"
    params: List[Any] = []

    if sku_id:
        query += " AND sku_id = ?"
        params.append(sku_id.strip())

    if start_date:
        query += " AND date >= ?"
        params.append(start_date)

    if end_date:
        query += " AND date <= ?"
        params.append(end_date)

    query += " ORDER BY sku_id ASC, date ASC;"

    with get_db_connection(db_path) as conn:
        df = pd.read_sql_query(query, conn, params=params)
        return df


# ============================================================================
# CRUD Functions: Data Imports History & Counts
# ============================================================================

def save_import_record(record: Dict[str, Any], db_path: Optional[Path] = None) -> Dict[str, Any]:
    """Persist a data ingestion upload record into SQLite."""
    with get_db_connection(db_path) as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO imports (
                import_id, file_name, file_type, imported_at,
                records_processed, successful_records, failed_records,
                status, user_name, file_size_label, details_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
        """, (
            record["import_id"],
            record["file_name"],
            record["file_type"],
            record["imported_at"],
            int(record.get("records_processed", 0)),
            int(record.get("successful_records", 0)),
            int(record.get("failed_records", 0)),
            record.get("status", "Completed"),
            record.get("user_name", "Supply Operations"),
            record.get("file_size_label", "0 KB"),
            json.dumps(record.get("details") or {}),
        ))
    return record


def get_import_records(limit: int = 50, db_path: Optional[Path] = None) -> List[Dict[str, Any]]:
    """Retrieve stored import history records, newest first."""
    with get_db_connection(db_path) as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM imports ORDER BY created_at DESC LIMIT ?;", (int(limit),))
        rows = cursor.fetchall()
        return [dict(r) for r in rows]


def get_db_counts(db_path: Optional[Path] = None) -> Dict[str, Any]:
    """Return row counts and date range summary from SQLite."""
    with get_db_connection(db_path) as conn:
        cursor = conn.cursor()
        catalog_count = cursor.execute("SELECT COUNT(*) FROM catalog;").fetchone()[0]
        sales_count = cursor.execute("SELECT COUNT(*) FROM daily_sales;").fetchone()[0]
        po_count = cursor.execute("SELECT COUNT(*) FROM purchase_orders;").fetchone()[0]
        imports_count = cursor.execute("SELECT COUNT(*) FROM imports;").fetchone()[0]
        date_bounds = cursor.execute("SELECT MIN(date), MAX(date) FROM daily_sales;").fetchone()
        return {
            "catalog_count": catalog_count,
            "daily_sales_count": sales_count,
            "purchase_orders_count": po_count,
            "imports_count": imports_count,
            "sales_min_date": date_bounds[0] if date_bounds else None,
            "sales_max_date": date_bounds[1] if date_bounds else None,
        }


if __name__ == "__main__":
    init_db()
    items = get_catalog_items()
    print(f"Database initialized. Total catalog items: {len(items)}")
    orders = get_purchase_orders()
    print(f"Total Purchase Orders in DB: {len(orders)}")
