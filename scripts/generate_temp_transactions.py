"""Generate a deterministic, clearly labeled temporary synthetic daily sales dataset.

Uses real SKU attributes from ``data/raw/H&M-dataset-sample.csv`` to produce a
180-day daily demand panel in ``data/processed/temp_synthetic_daily_sales.csv``.
Every row is tagged with ``data_source="SYNTHETIC_DEMO"`` so it can never be
mistaken for real transaction records.
"""

from pathlib import Path

import numpy as np
import pandas as pd


ROOT_DIR = Path(__file__).resolve().parent.parent
CATALOG_PATH = ROOT_DIR / "data" / "raw" / "H&M-dataset-sample.csv"
OUTPUT_PATH = ROOT_DIR / "data" / "processed" / "temp_synthetic_daily_sales.csv"

NUM_DAYS = 180
MAX_SKUS = 200
START_DATE = "2025-07-01"
RANDOM_SEED = 42


def generate_synthetic_daily_sales(
    catalog_path: Path = CATALOG_PATH,
    output_path: Path = OUTPUT_PATH,
    num_days: int = NUM_DAYS,
    max_skus: int = MAX_SKUS,
    start_date: str = START_DATE,
    seed: int = RANDOM_SEED,
) -> pd.DataFrame:
    """Build deterministic daily SKU demand records from the raw product catalog."""
    catalog = pd.read_csv(catalog_path)
    required_cols = ["product_code", "category", "color", "size"]
    missing = [col for col in required_cols if col not in catalog.columns]
    if missing:
        raise ValueError(f"Catalog is missing required columns: {missing}")

    rng = np.random.default_rng(seed)

    # Deduplicate by product_code and deterministically sample SKUs across categories.
    skus_df = (
        catalog[required_cols]
        .dropna(subset=["product_code"])
        .drop_duplicates(subset=["product_code"])
        .sort_values("product_code")
        .reset_index(drop=True)
    )
    if len(skus_df) > max_skus:
        chosen_idx = np.sort(rng.choice(len(skus_df), size=max_skus, replace=False))
        skus_df = skus_df.iloc[chosen_idx].reset_index(drop=True)

    dates = pd.date_range(start=start_date, periods=num_days, freq="D")

    # Assign deterministic category-level and SKU-level demand parameters.
    categories = skus_df["category"].fillna("UNKNOWN").unique()
    cat_effect = {cat: float(rng.uniform(0.8, 1.4)) for cat in sorted(categories)}

    records = []
    dow_effect = np.array([0.92, 0.95, 0.98, 1.02, 1.10, 1.28, 1.20])

    for row in skus_df.itertuples(index=False):
        sku = str(row.product_code)
        category = "UNKNOWN" if pd.isna(row.category) else str(row.category)
        color = "UNKNOWN" if pd.isna(row.color) else str(row.color)
        size = row.size

        base_rate = float(rng.uniform(4.0, 22.0)) * cat_effect[category]
        phase = float(rng.uniform(0.0, 2.0 * np.pi))
        trend_slope = float(rng.uniform(-0.01, 0.02))

        prev_demand = base_rate
        for day_idx, date in enumerate(dates):
            seasonal = 1.0 + 0.15 * np.sin(2.0 * np.pi * day_idx / 30.0 + phase)
            dow_mult = dow_effect[date.day_of_week]
            expected = max(
                0.5,
                0.55 * (base_rate * seasonal * dow_mult + trend_slope * day_idx)
                + 0.45 * prev_demand,
            )
            units = int(rng.poisson(lam=expected))
            prev_demand = float(units)

            records.append(
                {
                    "date": date.strftime("%Y-%m-%d"),
                    "sku": sku,
                    "category": category,
                    "color": color,
                    "size": size,
                    "units_sold": units,
                    "data_source": "SYNTHETIC_DEMO",
                }
            )

    df_out = pd.DataFrame(records)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    df_out.to_csv(output_path, index=False)
    return df_out


def main() -> None:
    """Generate the temporary synthetic sales CSV and print summary details."""
    df_out = generate_synthetic_daily_sales()
    print("[SYNTHETIC_DEMO] Temporary synthetic daily sales generated.")
    print(f"Output path: {OUTPUT_PATH}")
    print(
        f"Shape: {df_out.shape[0]} rows x {df_out.shape[1]} cols | "
        f"SKUs: {df_out['sku'].nunique()} | "
        f"Date range: {df_out['date'].min()} to {df_out['date'].max()}"
    )
    print(f"data_source values: {df_out['data_source'].unique().tolist()}")


if __name__ == "__main__":
    main()
