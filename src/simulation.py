"""Inventory Simulation: Continuous-Review Replenishment Backtesting.

This module implements a continuous-review (s, Q) inventory policy simulator:
  - Reorder Point (ROP): trigger an order when on-hand stock falls to or below ROP.
  - Safety Stock (SS): buffer stock computed from service level and demand variability.
  - Minimum Order Quantity (MOQ): smallest allowable replenishment batch size.
  - Lead Time: supplier lead time in days (stock arrives lead_time days after order placement).

The backtest is run against the full historical daily demand record loaded from SQLite.

Outputs per SKU:
  - stockout_rate         : fraction of days where stock was exhausted (stock == 0 and demand > 0).
  - fill_rate             : fraction of daily demand that was satisfied.
  - average_holding_stock : mean end-of-day on-hand inventory over the simulation period.
  - total_orders_placed   : number of replenishment orders triggered.
  - total_units_ordered   : cumulative units ordered across all POs.
  - total_units_demanded  : cumulative historical demand used in the backtest.
  - total_units_sold      : units sold (capped by available stock each day).
  - days_simulated        : number of calendar days in the backtest window.
  - reorder_point         : computed or supplied ROP used in the simulation.
  - safety_stock          : computed or supplied SS used in the simulation.
  - order_quantity        : fixed order batch size (max(moq, demand_coverage)).
  - lead_time_days        : supplier lead time used.
  - service_level         : target service level used to derive SS.
  - estimated_holding_cost: total holding cost = avg_holding * unit_price * days_simulated * holding_rate.
  - estimated_order_cost  : total ordering cost = orders_placed * order_cost_per_po.
  - estimated_stockout_cost: lost-sale cost = lost_units * unit_price * stockout_penalty_pct.
  - total_estimated_cost  : sum of holding + ordering + stockout costs.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Cost parameter defaults  (can be overridden per call)
# ---------------------------------------------------------------------------
DEFAULT_HOLDING_RATE = 0.25        # 25 % of unit price per year (daily = /365)
DEFAULT_ORDER_COST_PER_PO = 50.0   # fixed cost to place one purchase order ($)
DEFAULT_STOCKOUT_PENALTY_PCT = 0.3  # lost-sale cost = 30 % of unit price per unit lost


def _z_score_for_service_level(service_level: float) -> float:
    """Return the z-score for a one-sided normal distribution at the given service level.

    Uses a lookup table for common values; falls back to scipy if available.
    """
    table = {
        0.50: 0.000, 0.75: 0.674, 0.80: 0.842, 0.85: 1.036,
        0.90: 1.282, 0.92: 1.405, 0.95: 1.645, 0.97: 1.881,
        0.98: 2.054, 0.99: 2.326, 0.995: 2.576, 0.999: 3.090,
    }
    # Exact match first
    if service_level in table:
        return table[service_level]

    # Try scipy for arbitrary values
    try:
        from scipy.stats import norm  # type: ignore
        return float(norm.ppf(service_level))
    except ImportError:
        pass

    # Linear interpolation across sorted table keys
    keys = sorted(table.keys())
    if service_level <= keys[0]:
        return table[keys[0]]
    if service_level >= keys[-1]:
        return table[keys[-1]]
    for i in range(len(keys) - 1):
        lo, hi = keys[i], keys[i + 1]
        if lo <= service_level <= hi:
            t = (service_level - lo) / (hi - lo)
            return table[lo] + t * (table[hi] - table[lo])
    return 1.645  # fallback to 95 %


def compute_policy_parameters(
    demand_series: pd.Series,
    lead_time_days: int,
    service_level: float = 0.95,
    moq: int = 1,
    coverage_days: int = 30,
) -> Dict[str, float]:
    """Derive ROP, Safety Stock, and suggested order quantity from historical demand.

    Args:
        demand_series:  Daily demand Series (chronological).
        lead_time_days: Supplier lead time in days.
        service_level:  Target cycle service level (e.g. 0.95).
        moq:            Minimum Order Quantity (units).
        coverage_days:  Days of average demand the order quantity should cover.

    Returns:
        dict with keys: safety_stock, reorder_point, order_quantity.
    """
    demand_arr = demand_series.dropna().values
    if len(demand_arr) == 0:
        return {"safety_stock": 0.0, "reorder_point": float(moq), "order_quantity": int(moq)}

    avg_daily = float(np.mean(demand_arr))
    std_daily = float(np.std(demand_arr, ddof=1)) if len(demand_arr) > 1 else avg_daily * 0.3

    z = _z_score_for_service_level(service_level)
    safety_stock = round(z * std_daily * np.sqrt(lead_time_days), 2)
    lead_time_demand = round(avg_daily * lead_time_days, 2)
    reorder_point = round(lead_time_demand + safety_stock, 2)

    # Order quantity = max(MOQ, coverage_days worth of average demand)
    coverage_qty = max(moq, int(np.ceil(avg_daily * coverage_days)))
    order_quantity = coverage_qty

    return {
        "safety_stock": safety_stock,
        "reorder_point": reorder_point,
        "order_quantity": order_quantity,
        "avg_daily_demand": round(avg_daily, 4),
        "std_daily_demand": round(std_daily, 4),
        "lead_time_demand": lead_time_demand,
    }


def run_inventory_simulation(
    demand_series: pd.Series,
    initial_stock: float,
    reorder_point: float,
    order_quantity: int,
    lead_time_days: int,
    moq: int = 1,
) -> Dict[str, Any]:
    """Simulate a continuous-review (s, Q) inventory system day by day.

    Policy:
      1. Receive any scheduled order arrivals for today.
      2. Satisfy demand from on-hand stock; excess demand is lost (lost-sales model).
      3. If (on_hand_stock - open_orders_en_route) <= reorder_point, place a new PO
         of `order_quantity` units (minimum moq), scheduled to arrive in `lead_time_days`.

    Args:
        demand_series:   Daily demand Series, index must be date-like or integer.
        initial_stock:   Starting on-hand inventory (units).
        reorder_point:   Stock level at or below which a replenishment is triggered.
        order_quantity:  Fixed batch size per order.
        lead_time_days:  Days until an order arrives after being placed.
        moq:             Minimum order quantity (order_quantity is already >= moq).

    Returns:
        dict with day-by-day lists and aggregate metrics.
    """
    demands = demand_series.values.astype(float)
    n_days = len(demands)

    stock = float(initial_stock)
    # Pipeline: dict mapping arrival_day_index -> quantity
    pipeline: Dict[int, float] = {}

    # Tracking arrays
    holding_stock_eod: List[float] = []   # end-of-day stock after demand satisfied
    daily_sold: List[float] = []
    daily_lost: List[float] = []
    daily_stockout_flag: List[int] = []
    orders_placed_days: List[int] = []

    total_orders = 0
    total_units_ordered = 0

    for day in range(n_days):
        # 1. Receive arrivals scheduled for today
        if day in pipeline:
            stock += pipeline.pop(day)

        # 2. Satisfy demand (lost-sales: cannot backorder)
        d = demands[day]
        sold = min(d, stock)
        lost = max(0.0, d - stock)
        stock -= sold
        stock = max(0.0, stock)   # guard floating-point negatives

        daily_sold.append(sold)
        daily_lost.append(lost)
        holding_stock_eod.append(stock)

        # Stockout: demand existed but could not be fully met
        stockout_flag = 1 if (d > 0 and lost > 0) else 0
        daily_stockout_flag.append(stockout_flag)

        # 3. Replenishment check: net stock (on-hand minus pipeline) vs ROP
        pipeline_qty = sum(pipeline.values())
        net_position = stock + pipeline_qty

        if net_position <= reorder_point:
            qty = max(order_quantity, moq)
            arrival_day = day + lead_time_days
            pipeline[arrival_day] = pipeline.get(arrival_day, 0.0) + qty
            orders_placed_days.append(day)
            total_orders += 1
            total_units_ordered += qty

    # Aggregate metrics
    n_stockout_days = sum(daily_stockout_flag)
    total_demand = float(np.sum(demands))
    total_sold = float(np.sum(daily_sold))
    total_lost = float(np.sum(daily_lost))

    stockout_rate = n_stockout_days / n_days if n_days > 0 else 0.0
    fill_rate = (total_sold / total_demand) if total_demand > 0 else 1.0
    avg_holding = float(np.mean(holding_stock_eod)) if holding_stock_eod else 0.0

    return {
        "days_simulated": n_days,
        "stockout_rate": round(stockout_rate, 6),
        "fill_rate": round(fill_rate, 6),
        "average_holding_stock": round(avg_holding, 4),
        "total_stockout_days": n_stockout_days,
        "total_orders_placed": total_orders,
        "total_units_ordered": total_units_ordered,
        "total_units_demanded": round(total_demand, 2),
        "total_units_sold": round(total_sold, 2),
        "total_units_lost": round(total_lost, 2),
        # Raw daily series (optional — useful for charting)
        "daily_holding_stock": [round(v, 2) for v in holding_stock_eod],
        "daily_sold": [round(v, 2) for v in daily_sold],
        "daily_lost": [round(v, 2) for v in daily_lost],
        "daily_stockout_flag": daily_stockout_flag,
    }


def backtest_inventory(
    sku_id: str,
    service_level: float = 0.95,
    lead_time_days: Optional[int] = None,
    moq: Optional[int] = None,
    reorder_point: Optional[float] = None,
    safety_stock: Optional[float] = None,
    order_quantity: Optional[int] = None,
    initial_stock: Optional[float] = None,
    holding_rate: float = DEFAULT_HOLDING_RATE,
    order_cost_per_po: float = DEFAULT_ORDER_COST_PER_PO,
    stockout_penalty_pct: float = DEFAULT_STOCKOUT_PENALTY_PCT,
    db_path=None,
) -> Dict[str, Any]:
    """Run a full continuous-review inventory backtest for a given SKU.

    Parameters auto-derived from catalog + demand history if not supplied:
      - lead_time_days : from catalog.lead_time_days
      - moq            : from catalog.min_order_qty
      - initial_stock  : from catalog.current_stock
      - reorder_point  : computed via compute_policy_parameters()
      - safety_stock   : computed via compute_policy_parameters()
      - order_quantity : computed via compute_policy_parameters()

    Args:
        sku_id:               SKU identifier (must exist in catalog).
        service_level:        Target fill/cycle service level (0.5 – 0.999).
        lead_time_days:       Override catalog lead time (days).
        moq:                  Override catalog minimum order quantity.
        reorder_point:        Override computed ROP.
        safety_stock:         Override computed safety stock.
        order_quantity:       Override computed order-batch size.
        initial_stock:        Override catalog current stock.
        holding_rate:         Annual holding cost rate as a fraction of unit price.
        order_cost_per_po:    Fixed cost per purchase order placed ($).
        stockout_penalty_pct: Lost-sale cost as a fraction of unit price per unit lost.
        db_path:              Optional custom SQLite database path.

    Returns:
        dict containing simulation inputs, computed policy, and performance metrics.

    Raises:
        ValueError: if SKU not found in catalog or has insufficient demand history.
    """
    # Import here to avoid circular imports
    try:
        from src.database import get_catalog_item_by_id, get_daily_sales_dataframe
    except ImportError:
        from database import get_catalog_item_by_id, get_daily_sales_dataframe

    # ------------------------------------------------------------------ #
    # 1. Load catalog metadata
    # ------------------------------------------------------------------ #
    item = get_catalog_item_by_id(sku_id, db_path=db_path)
    if item is None:
        raise ValueError(f"SKU '{sku_id}' not found in catalog.")

    lt = int(lead_time_days) if lead_time_days is not None else int(item["lead_time_days"])
    min_qty = int(moq) if moq is not None else int(item["min_order_qty"])
    unit_price = float(item["unit_price"])
    start_stock = float(initial_stock) if initial_stock is not None else float(item["current_stock"])
    product_name = item["name"]
    category = item["category"]

    # ------------------------------------------------------------------ #
    # 2. Load historical daily demand from SQLite
    # ------------------------------------------------------------------ #
    df = get_daily_sales_dataframe(sku_id=sku_id, db_path=db_path)
    if df.empty or len(df) < 2:
        raise ValueError(
            f"Insufficient demand history for SKU '{sku_id}': found {len(df)} records. "
            "Seed the database with at least 2 days of sales data."
        )

    df = df.sort_values("date").reset_index(drop=True)
    demand_series = df["demand"].fillna(0.0)

    # ------------------------------------------------------------------ #
    # 3. Derive policy parameters (unless overridden)
    # ------------------------------------------------------------------ #
    policy = compute_policy_parameters(
        demand_series=demand_series,
        lead_time_days=lt,
        service_level=service_level,
        moq=min_qty,
        coverage_days=max(lt * 2, 30),   # cover at least 2 lead times or 30 days
    )

    rop = float(reorder_point) if reorder_point is not None else policy["reorder_point"]
    ss  = float(safety_stock)  if safety_stock  is not None else policy["safety_stock"]
    oq  = int(order_quantity)  if order_quantity is not None else int(policy["order_quantity"])
    oq  = max(oq, min_qty)     # enforce MOQ

    logger.info(
        f"[Backtest] SKU={sku_id} | Days={len(demand_series)} | "
        f"ROP={rop:.2f} | SS={ss:.2f} | OQ={oq} | LT={lt}d | SL={service_level*100:.1f}%"
    )

    # ------------------------------------------------------------------ #
    # 4. Run simulation
    # ------------------------------------------------------------------ #
    sim = run_inventory_simulation(
        demand_series=demand_series,
        initial_stock=start_stock,
        reorder_point=rop,
        order_quantity=oq,
        lead_time_days=lt,
        moq=min_qty,
    )

    # ------------------------------------------------------------------ #
    # 5. Cost estimates
    # ------------------------------------------------------------------ #
    n_days = sim["days_simulated"]
    daily_holding_rate = holding_rate / 365.0
    holding_cost = round(sim["average_holding_stock"] * unit_price * daily_holding_rate * n_days, 2)
    ordering_cost = round(sim["total_orders_placed"] * order_cost_per_po, 2)
    stockout_cost = round(sim["total_units_lost"] * unit_price * stockout_penalty_pct, 2)
    total_cost = round(holding_cost + ordering_cost + stockout_cost, 2)

    # ------------------------------------------------------------------ #
    # 6. Build result dict
    # ------------------------------------------------------------------ #
    # Date range info
    start_date = df["date"].iloc[0] if not df.empty else "N/A"
    end_date   = df["date"].iloc[-1] if not df.empty else "N/A"

    return {
        # SKU identity
        "sku_id": sku_id,
        "product_name": product_name,
        "category": category,
        "unit_price": unit_price,
        # Simulation window
        "simulation_start_date": str(start_date),
        "simulation_end_date":   str(end_date),
        "days_simulated":        n_days,
        # Policy parameters used
        "service_level":   round(service_level, 4),
        "reorder_point":   round(rop, 2),
        "safety_stock":    round(ss, 2),
        "order_quantity":  oq,
        "lead_time_days":  lt,
        "moq":             min_qty,
        "initial_stock":   round(start_stock, 2),
        # Demand statistics
        "avg_daily_demand":   policy["avg_daily_demand"],
        "std_daily_demand":   policy["std_daily_demand"],
        "lead_time_demand":   policy["lead_time_demand"],
        "total_units_demanded": sim["total_units_demanded"],
        # Performance metrics
        "stockout_rate":         sim["stockout_rate"],
        "fill_rate":             sim["fill_rate"],
        "total_stockout_days":   sim["total_stockout_days"],
        "average_holding_stock": sim["average_holding_stock"],
        "total_orders_placed":   sim["total_orders_placed"],
        "total_units_ordered":   sim["total_units_ordered"],
        "total_units_sold":      sim["total_units_sold"],
        "total_units_lost":      sim["total_units_lost"],
        # Cost estimates
        "estimated_holding_cost":  holding_cost,
        "estimated_ordering_cost": ordering_cost,
        "estimated_stockout_cost": stockout_cost,
        "total_estimated_cost":    total_cost,
        "cost_assumptions": {
            "annual_holding_rate_pct":    holding_rate * 100,
            "order_cost_per_po_usd":      order_cost_per_po,
            "stockout_penalty_pct":       stockout_penalty_pct * 100,
        },
        # Day-level series (stripped by the API endpoint unless include_daily_series=True)
        "daily_holding_stock":  sim["daily_holding_stock"],
        "daily_sold":           sim["daily_sold"],
        "daily_lost":           sim["daily_lost"],
        "daily_stockout_flag":  sim["daily_stockout_flag"],
    }
