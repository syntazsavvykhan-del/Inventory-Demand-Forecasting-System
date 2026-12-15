"""Unit tests for the StockWise Intelligence preprocessing and feature pipeline."""

import numpy as np
import pandas as pd

from src.data_pipeline import (
    chronological_split,
    clean_and_sort_demand,
    engineer_features,
    prepare_train_val_test_matrices,
)


def _make_sample_demand(num_days: int = 30) -> pd.DataFrame:
    dates = pd.date_range("2025-01-01", periods=num_days, freq="D")
    rows = []
    for sku, cat in (("SKU_A", "Cat1"), ("SKU_B", "Cat2")):
        for i, d in enumerate(dates):
            rows.append(
                {
                    "date": d.strftime("%Y-%m-%d"),
                    "sku": sku,
                    "category": cat,
                    "color": "Black",
                    "size": np.nan,
                    "units_sold": float(i + (10 if sku == "SKU_A" else 20)),
                }
            )
    return pd.DataFrame(rows)


def test_clean_and_sort_handles_duplicates_and_missing_values() -> None:
    raw = pd.DataFrame(
        [
            {"date": "2025-01-02", "sku": "S1", "category": None, "units_sold": 5},
            {"date": "2025-01-01", "sku": "S1", "category": "Home", "units_sold": 2},
            {"date": "2025-01-01", "sku": "S1", "category": "Home", "units_sold": 3},
            {"date": "2025-01-03", "sku": "S1", "category": "Home", "units_sold": np.nan},
        ]
    )
    cleaned = clean_and_sort_demand(raw)
    assert len(cleaned) == 3
    assert cleaned["date"].is_monotonic_increasing
    assert cleaned.loc[0, "units_sold"] == 5.0  # 2 + 3 aggregated
    assert cleaned.loc[1, "category"] == "UNKNOWN"
    assert cleaned.loc[2, "units_sold"] == 0.0


def test_engineer_features_has_zero_temporal_leakage() -> None:
    df = clean_and_sort_demand(_make_sample_demand(num_days=25))
    feat = engineer_features(df, drop_na_lags=False)
    sku_a = feat[feat["sku"] == "SKU_A"].reset_index(drop=True)

    # At index 14 (day 15, units_sold == 24), lag_1 must equal day 14 (23), not 24.
    assert sku_a.loc[14, "units_sold"] == 24.0
    assert sku_a.loc[14, "lag_1"] == 23.0
    assert sku_a.loc[14, "lag_7"] == 17.0
    assert sku_a.loc[14, "lag_14"] == 10.0

    # rolling_mean_7 at index 14 uses days [7..13] -> values [17..23], mean == 20.0.
    assert np.isclose(sku_a.loc[14, "rolling_mean_7"], 20.0)
    # rolling_mean_14 at index 14 uses days [0..13] -> values [10..23], mean == 16.5.
    assert np.isclose(sku_a.loc[14, "rolling_mean_14"], 16.5)

    # Mutating future row (index 20) must not change features at index 14.
    df_mut = df.copy()
    mask = (df_mut["sku"] == "SKU_A") & (df_mut["date"] == df_mut["date"].unique()[20])
    df_mut.loc[mask, "units_sold"] = 9999.0
    feat_mut = engineer_features(df_mut, drop_na_lags=False)
    sku_a_mut = feat_mut[feat_mut["sku"] == "SKU_A"].reset_index(drop=True)
    assert sku_a_mut.loc[14, "lag_1"] == sku_a.loc[14, "lag_1"]
    assert sku_a_mut.loc[14, "rolling_mean_7"] == sku_a.loc[14, "rolling_mean_7"]


def test_chronological_split_and_train_only_encoder() -> None:
    df = clean_and_sort_demand(_make_sample_demand(num_days=40))
    feat = engineer_features(df, drop_na_lags=True)
    train_df, val_df, test_df = chronological_split(feat, train_frac=0.70, val_frac=0.15)

    assert train_df["date"].max() < val_df["date"].min()
    assert val_df["date"].max() < test_df["date"].min()

    # Unseen category in test split must be ignored cleanly without error or leakage.
    test_df = test_df.copy()
    test_df.loc[test_df.index[0], "category"] = "UNSEEN_CATEGORY"
    x_tr, y_tr, x_va, y_va, x_te, y_te, feat_names = prepare_train_val_test_matrices(
        train_df, val_df, test_df
    )
    assert list(x_tr.columns) == feat_names
    assert list(x_va.columns) == feat_names
    assert list(x_te.columns) == feat_names
    assert len(x_tr) == len(y_tr) and len(x_va) == len(y_va) and len(x_te) == len(y_te)
