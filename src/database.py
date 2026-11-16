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
from datetime import datetime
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
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)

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
                    lead_time_days, min_order_qty, base_daily_demand, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(sku_id) DO UPDATE SET
                    name = excluded.name,
                    category = excluded.category,
                    unit_price = excluded.unit_price,
                    current_stock = excluded.current_stock,
                    lead_time_days = excluded.lead_time_days,
                    min_order_qty = excluded.min_order_qty,
                    base_daily_demand = excluded.base_daily_demand,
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
        """, (new_stock, sku_id.strip()))
        return cursor.rowcount > 0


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


if __name__ == "__main__":
    init_db()
    items = get_catalog_items()
    print(f"Database initialized. Total catalog items: {len(items)}")
    orders = get_purchase_orders()
    print(f"Total Purchase Orders in DB: {len(orders)}")
