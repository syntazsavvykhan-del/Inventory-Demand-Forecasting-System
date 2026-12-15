"""Domain-agnostic preprocessing and leakage-free feature engineering pipeline."""

from typing import Dict, List, Tuple

import numpy as np
import pandas as pd
from sklearn.preprocessing import OneHotEncoder


REQUIRED_DEMAND_COLUMNS = ("date", "sku", "units_sold")
NUMERIC_FEATURE_COLUMNS = [
    "lag_1",
    "lag_7",
    "lag_14",
    "rolling_mean_7",
    "rolling_mean_14",
    "rolling_std_7",
    "day_of_week",
    "month",
    "is_weekend",
]


def clean_and_sort_demand(df: pd.DataFrame) -> pd.DataFrame:
    """Validate, clean, deduplicate, and chronologically sort daily SKU demand.

    Args:
        df: Daily SKU demand DataFrame containing at least ``date``, ``sku``, and
            ``units_sold`` columns.

    Returns:
        Cleaned DataFrame sorted strictly by ``["sku", "date"]``.
    """
    missing_cols = [col for col in REQUIRED_DEMAND_COLUMNS if col not in df.columns]
    if missing_cols:
        raise ValueError(f"Input DataFrame is missing required columns: {missing_cols}")

    cleaned = df.copy()
    cleaned["date"] = pd.to_datetime(cleaned["date"], errors="coerce")
    cleaned = cleaned.dropna(subset=["date", "sku"]).copy()

    cleaned["sku"] = cleaned["sku"].astype(str).str.strip()
    cleaned = cleaned[cleaned["sku"] != ""].copy()

    cleaned["units_sold"] = pd.to_numeric(cleaned["units_sold"], errors="coerce")
    cleaned["units_sold"] = cleaned["units_sold"].fillna(0.0).clip(lower=0.0)

    for attr_col in ("category", "color", "size"):
        if attr_col not in cleaned.columns:
            cleaned[attr_col] = "UNKNOWN"
        else:
            cleaned[attr_col] = (
                cleaned[attr_col]
                .astype("string")
                .fillna("UNKNOWN")
                .astype(str)
                .replace({"": "UNKNOWN", "nan": "UNKNOWN", "<NA>": "UNKNOWN"})
            )

    agg_spec: Dict[str, str] = {"units_sold": "sum"}
    for col in cleaned.columns:
        if col not in ("sku", "date", "units_sold"):
            agg_spec[col] = "first"

    cleaned = (
        cleaned.groupby(["sku", "date"], as_index=False, sort=True)
        .agg(agg_spec)
        .sort_values(["sku", "date"], kind="mergesort")
        .reset_index(drop=True)
    )
    return cleaned


def engineer_features(
    df: pd.DataFrame,
    target_col: str = "units_sold",
    drop_na_lags: bool = True,
) -> pd.DataFrame:
    """Create strictly past-only lag, rolling, and calendar features per SKU.

    Every lag and rolling feature is computed after ``.shift(1)`` within each
    SKU group so that target values at date ``t`` or later are never visible.

    Args:
        df: Cleaned DataFrame sorted by ``["sku", "date"]``.
        target_col: Name of the demand target column.
        drop_na_lags: Whether to drop initial rows per SKU lacking full lag history.

    Returns:
        Feature-engineered DataFrame sorted by ``["sku", "date"]``.
    """
    if target_col not in df.columns:
        raise ValueError(f"Target column '{target_col}' not found in DataFrame.")

    feat_df = df.sort_values(["sku", "date"], kind="mergesort").reset_index(drop=True).copy()

    grouped_target = feat_df.groupby("sku", sort=False)[target_col]
    shifted_1 = grouped_target.shift(1)

    feat_df["lag_1"] = shifted_1
    feat_df["lag_7"] = grouped_target.shift(7)
    feat_df["lag_14"] = grouped_target.shift(14)

    shifted_group = shifted_1.groupby(feat_df["sku"], sort=False)
    feat_df["rolling_mean_7"] = shifted_group.transform(
        lambda s: s.rolling(window=7, min_periods=7).mean()
    )
    feat_df["rolling_mean_14"] = shifted_group.transform(
        lambda s: s.rolling(window=14, min_periods=14).mean()
    )
    feat_df["rolling_std_7"] = shifted_group.transform(
        lambda s: s.rolling(window=7, min_periods=7).std(ddof=1)
    )

    feat_df["day_of_week"] = feat_df["date"].dt.day_of_week.astype(int)
    feat_df["month"] = feat_df["date"].dt.month.astype(int)
    feat_df["is_weekend"] = (feat_df["day_of_week"] >= 5).astype(int)

    if "category" not in feat_df.columns:
        feat_df["category"] = "UNKNOWN"
    else:
        feat_df["category"] = feat_df["category"].fillna("UNKNOWN").astype(str)

    if drop_na_lags:
        feat_df = feat_df.dropna(subset=NUMERIC_FEATURE_COLUMNS).reset_index(drop=True)

    return feat_df


def chronological_split(
    df: pd.DataFrame,
    train_frac: float = 0.70,
    val_frac: float = 0.15,
) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Split a time-series DataFrame strictly by unique sorted dates.

    Args:
        df: Feature-engineered DataFrame containing a ``date`` column.
        train_frac: Fraction of unique dates allocated to training.
        val_frac: Fraction of unique dates allocated to validation.

    Returns:
        Tuple of ``(train_df, val_df, test_df)`` with disjoint chronological dates.
    """
    if not (0.0 < train_frac < 1.0) or not (0.0 < val_frac < 1.0):
        raise ValueError("train_frac and val_frac must lie strictly between 0 and 1.")
    if train_frac + val_frac >= 1.0:
        raise ValueError("train_frac + val_frac must be less than 1.0 to leave a test split.")

    unique_dates = np.sort(df["date"].dropna().unique())
    n_dates = len(unique_dates)
    if n_dates < 3:
        raise ValueError(f"Need at least 3 unique dates to split, got {n_dates}.")

    train_end_idx = max(1, int(np.floor(n_dates * train_frac)))
    val_end_idx = max(train_end_idx + 1, int(np.floor(n_dates * (train_frac + val_frac))))
    if val_end_idx >= n_dates:
        val_end_idx = n_dates - 1

    train_dates = set(unique_dates[:train_end_idx])
    val_dates = set(unique_dates[train_end_idx:val_end_idx])
    test_dates = set(unique_dates[val_end_idx:])

    train_df = df[df["date"].isin(train_dates)].sort_values(["date", "sku"]).reset_index(drop=True)
    val_df = df[df["date"].isin(val_dates)].sort_values(["date", "sku"]).reset_index(drop=True)
    test_df = df[df["date"].isin(test_dates)].sort_values(["date", "sku"]).reset_index(drop=True)
    return train_df, val_df, test_df


def prepare_train_val_test_matrices(
    train_df: pd.DataFrame,
    val_df: pd.DataFrame,
    test_df: pd.DataFrame,
    target_col: str = "units_sold",
    categorical_cols: Tuple[str, ...] = ("category",),
) -> Tuple[
    pd.DataFrame,
    pd.Series,
    pd.DataFrame,
    pd.Series,
    pd.DataFrame,
    pd.Series,
    List[str],
]:
    """Encode categorical attributes on train only and build model feature matrices.

    Fits ``OneHotEncoder(handle_unknown="ignore")`` strictly on ``train_df`` to
    prevent category-distribution leakage into validation or test splits.
    """
    encoder = OneHotEncoder(handle_unknown="ignore", sparse_output=False, dtype=float)
    cat_list = list(categorical_cols)

    train_cat_arr = encoder.fit_transform(train_df[cat_list])
    val_cat_arr = encoder.transform(val_df[cat_list])
    test_cat_arr = encoder.transform(test_df[cat_list])

    cat_feature_names = encoder.get_feature_names_out(cat_list).tolist()
    feature_names = list(NUMERIC_FEATURE_COLUMNS) + cat_feature_names

    def _assemble(split_df: pd.DataFrame, cat_arr: np.ndarray) -> Tuple[pd.DataFrame, pd.Series]:
        num_part = split_df[NUMERIC_FEATURE_COLUMNS].reset_index(drop=True)
        cat_part = pd.DataFrame(cat_arr, columns=cat_feature_names)
        x_mat = pd.concat([num_part, cat_part], axis=1)
        y_vec = split_df[target_col].reset_index(drop=True).astype(float)
        return x_mat, y_vec

    x_train, y_train = _assemble(train_df, train_cat_arr)
    x_val, y_val = _assemble(val_df, val_cat_arr)
    x_test, y_test = _assemble(test_df, test_cat_arr)
    return x_train, y_train, x_val, y_val, x_test, y_test, feature_names
