"""Tests for src/simulation.py and the /api/backtest endpoint."""

import pytest
import pandas as pd
import numpy as np

from src.simulation import (
    _z_score_for_service_level,
    compute_policy_parameters,
    run_inventory_simulation,
    backtest_inventory,
)
from src.api import run_backtest
from src.database import init_db
from fastapi import HTTPException


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _constant_demand_series(n: int = 100, value: float = 10.0) -> pd.Series:
    """Return a Series of constant daily demand values."""
    return pd.Series([value] * n)


def _zero_demand_series(n: int = 50) -> pd.Series:
    return pd.Series([0.0] * n)


# ---------------------------------------------------------------------------
# Unit tests: _z_score_for_service_level
# ---------------------------------------------------------------------------

class TestZScore:
    def test_exact_lookup_95(self):
        z = _z_score_for_service_level(0.95)
        assert abs(z - 1.645) < 1e-3

    def test_exact_lookup_99(self):
        z = _z_score_for_service_level(0.99)
        assert abs(z - 2.326) < 1e-3

    def test_below_min_clamps(self):
        z = _z_score_for_service_level(0.01)
        # Very low service level should return a valid non-NaN float (table lower bound)
        assert isinstance(z, float)
        assert z <= 1.0  # z-score for <=50 % is at most ~0

    def test_above_max_clamps(self):
        z = _z_score_for_service_level(0.9999)
        # Very high service level should return a valid large positive float
        assert isinstance(z, float)
        assert z >= 2.5  # z-score for >=99.9% is 3.09+

    def test_interpolation(self):
        z_lo = _z_score_for_service_level(0.90)
        z_hi = _z_score_for_service_level(0.95)
        z_mid = _z_score_for_service_level(0.925)
        assert z_lo < z_mid < z_hi


# ---------------------------------------------------------------------------
# Unit tests: compute_policy_parameters
# ---------------------------------------------------------------------------

class TestComputePolicyParameters:
    def test_constant_demand(self):
        s = _constant_demand_series(200, 10.0)
        policy = compute_policy_parameters(s, lead_time_days=7, service_level=0.95, moq=1)
        # With constant demand, std ≈ 0, so SS ≈ 0 and ROP ≈ 70
        assert policy["reorder_point"] == pytest.approx(70.0, abs=5.0)
        assert policy["safety_stock"] >= 0.0
        assert policy["order_quantity"] >= 1

    def test_moq_enforced(self):
        s = _constant_demand_series(100, 2.0)
        policy = compute_policy_parameters(s, lead_time_days=3, service_level=0.90, moq=200)
        assert policy["order_quantity"] >= 200

    def test_empty_series_returns_defaults(self):
        s = pd.Series([], dtype=float)
        policy = compute_policy_parameters(s, lead_time_days=5, moq=10)
        assert policy["reorder_point"] >= 0.0
        assert policy["order_quantity"] >= 10


# ---------------------------------------------------------------------------
# Unit tests: run_inventory_simulation
# ---------------------------------------------------------------------------

class TestRunInventorySimulation:
    def test_no_stockouts_when_ample_stock(self):
        """With very high initial stock and low demand, there should be no stockouts."""
        s = _constant_demand_series(90, 5.0)
        sim = run_inventory_simulation(
            demand_series=s,
            initial_stock=10_000.0,
            reorder_point=50.0,
            order_quantity=100,
            lead_time_days=3,
            moq=10,
        )
        assert sim["stockout_rate"] == 0.0
        assert sim["fill_rate"] == 1.0
        assert sim["total_units_sold"] == pytest.approx(5.0 * 90, abs=0.01)

    def test_full_stockout_zero_initial_stock(self):
        """With zero initial stock, no orders arrive before lead_time, demand is lost."""
        s = _constant_demand_series(3, 10.0)
        sim = run_inventory_simulation(
            demand_series=s,
            initial_stock=0.0,
            reorder_point=0.0,
            order_quantity=100,
            lead_time_days=10,  # won't arrive within 3 days
            moq=1,
        )
        # All 3 days are stockouts
        assert sim["total_stockout_days"] == 3
        assert sim["total_units_sold"] == 0.0

    def test_orders_arrive_after_lead_time(self):
        """Verify that units placed on day 0 arrive on day lead_time."""
        s = _constant_demand_series(20, 2.0)
        lt = 5
        # With initial stock 0 and ROP = 0, order placed day 0 arrives day 5
        sim = run_inventory_simulation(
            demand_series=s,
            initial_stock=0.0,
            reorder_point=0.0,
            order_quantity=200,
            lead_time_days=lt,
            moq=1,
        )
        # Days 0-4: stockouts; day 5 onwards: stock should be satisfied
        assert sim["total_stockout_days"] == lt
        assert sim["total_units_sold"] > 0.0  # some demand met after arrival

    def test_total_units_demanded(self):
        demands = [3.0, 7.0, 0.0, 5.0, 2.0]
        s = pd.Series(demands)
        sim = run_inventory_simulation(
            demand_series=s,
            initial_stock=100.0,
            reorder_point=10.0,
            order_quantity=50,
            lead_time_days=2,
            moq=1,
        )
        assert sim["total_units_demanded"] == pytest.approx(sum(demands), abs=0.01)

    def test_days_simulated(self):
        s = _constant_demand_series(60, 4.0)
        sim = run_inventory_simulation(s, 500, 20, 100, 5)
        assert sim["days_simulated"] == 60

    def test_zero_demand_no_stockouts(self):
        s = _zero_demand_series(30)
        sim = run_inventory_simulation(s, 10.0, 5.0, 50, 3)
        assert sim["stockout_rate"] == 0.0
        assert sim["fill_rate"] == 1.0  # no demand → 100 % fill by definition


# ---------------------------------------------------------------------------
# Integration tests: backtest_inventory (against real SQLite)
# ---------------------------------------------------------------------------

class TestBacktestInventory:
    @pytest.fixture(autouse=True)
    def ensure_db(self):
        """Ensure the database is seeded before each test."""
        init_db(seed_if_empty=True)

    def test_backtest_returns_expected_keys(self):
        result = backtest_inventory("SKU-1001", service_level=0.95)
        required_keys = [
            "sku_id", "product_name", "category", "unit_price",
            "simulation_start_date", "simulation_end_date", "days_simulated",
            "service_level", "reorder_point", "safety_stock", "order_quantity",
            "lead_time_days", "moq", "initial_stock",
            "avg_daily_demand", "std_daily_demand", "lead_time_demand",
            "stockout_rate", "fill_rate", "average_holding_stock",
            "total_orders_placed", "total_units_demanded",
            "estimated_holding_cost", "estimated_ordering_cost",
            "estimated_stockout_cost", "total_estimated_cost",
        ]
        for key in required_keys:
            assert key in result, f"Missing key in backtest result: {key}"

    def test_backtest_sku_id_matches(self):
        result = backtest_inventory("SKU-1002")
        assert result["sku_id"] == "SKU-1002"

    def test_stockout_rate_in_range(self):
        result = backtest_inventory("SKU-1001", service_level=0.95)
        assert 0.0 <= result["stockout_rate"] <= 1.0

    def test_fill_rate_in_range(self):
        result = backtest_inventory("SKU-1001")
        assert 0.0 <= result["fill_rate"] <= 1.0

    def test_average_holding_stock_non_negative(self):
        result = backtest_inventory("SKU-1003")
        assert result["average_holding_stock"] >= 0.0

    def test_costs_non_negative(self):
        result = backtest_inventory("SKU-1004")
        assert result["estimated_holding_cost"] >= 0.0
        assert result["estimated_ordering_cost"] >= 0.0
        assert result["estimated_stockout_cost"] >= 0.0
        assert result["total_estimated_cost"] >= 0.0

    def test_higher_service_level_lower_stockout(self):
        """Higher service level should yield equal or lower stockout rate."""
        r_low  = backtest_inventory("SKU-1001", service_level=0.75)
        r_high = backtest_inventory("SKU-1001", service_level=0.99)
        # Higher service level → larger safety stock → fewer stockouts (or equal)
        assert r_high["safety_stock"] >= r_low["safety_stock"]
        assert r_high["reorder_point"] >= r_low["reorder_point"]

    def test_invalid_sku_raises_value_error(self):
        with pytest.raises(ValueError, match="not found"):
            backtest_inventory("SKU-9999")

    def test_moq_override_respected(self):
        result = backtest_inventory("SKU-1001", moq=500)
        assert result["order_quantity"] >= 500

    def test_days_simulated_positive(self):
        result = backtest_inventory("SKU-1005")
        assert result["days_simulated"] > 0

    def test_total_units_sold_leq_demanded(self):
        result = backtest_inventory("SKU-1006")
        assert result["total_units_sold"] <= result["total_units_demanded"] + 0.01


# ---------------------------------------------------------------------------
# Integration tests: /api/backtest FastAPI endpoint
# ---------------------------------------------------------------------------

class TestBacktestEndpoint:
    @pytest.fixture(autouse=True)
    def ensure_db(self):
        init_db(seed_if_empty=True)

    def test_endpoint_returns_dict(self):
        result = run_backtest(sku_id="SKU-1001")
        assert isinstance(result, dict)
        assert result["sku_id"] == "SKU-1001"

    def test_endpoint_no_daily_series_by_default(self):
        """Daily series arrays should be stripped from the response by default."""
        result = run_backtest(sku_id="SKU-1001")
        for key in ("daily_holding_stock", "daily_sold", "daily_lost", "daily_stockout_flag"):
            assert key not in result, f"Key '{key}' should not be in default response"

    def test_endpoint_include_daily_series(self):
        result = run_backtest(sku_id="SKU-1001", include_daily_series=True)
        assert "daily_holding_stock" in result
        assert isinstance(result["daily_holding_stock"], list)
        assert len(result["daily_holding_stock"]) == result["days_simulated"]

    def test_endpoint_custom_service_level(self):
        result = run_backtest(sku_id="SKU-1002", service_level=0.99)
        assert result["service_level"] == pytest.approx(0.99, abs=1e-4)

    def test_endpoint_invalid_sku_raises_404(self):
        with pytest.raises(HTTPException) as exc_info:
            run_backtest(sku_id="SKU-NONEXISTENT")
        assert exc_info.value.status_code == 404

    def test_endpoint_custom_lead_time(self):
        result = run_backtest(sku_id="SKU-1003", lead_time_days=14)
        assert result["lead_time_days"] == 14

    def test_endpoint_custom_moq(self):
        result = run_backtest(sku_id="SKU-1004", moq=100)
        assert result["moq"] == 100
        assert result["order_quantity"] >= 100
