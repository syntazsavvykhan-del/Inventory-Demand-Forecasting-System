"""Export standardized chronological train/val/test feature CSVs for team handoff."""

from pathlib import Path
import sys

import pandas as pd


ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.data_pipeline import (  # noqa: E402
    chronological_split,
    clean_and_sort_demand,
    engineer_features,
    prepare_train_val_test_matrices,
)

INPUT_PATH = ROOT_DIR / "data" / "processed" / "hm_daily_demand.csv"
PROCESSED_DIR = ROOT_DIR / "data" / "processed"
TARGET_COL = "units_sold"


def export_splits(
    input_path: Path = INPUT_PATH,
    output_dir: Path = PROCESSED_DIR,
) -> None:
    """Run the leakage-free pipeline and save train/val/test feature CSVs."""
    raw_df = pd.read_csv(input_path)
    cleaned_df = clean_and_sort_demand(raw_df)
    featured_df = engineer_features(cleaned_df, target_col=TARGET_COL)
    train_df, val_df, test_df = chronological_split(
        featured_df, train_frac=0.70, val_frac=0.15
    )

    x_train, y_train, x_val, y_val, x_test, y_test, feature_names = (
        prepare_train_val_test_matrices(
            train_df, val_df, test_df, target_col=TARGET_COL
        )
    )

    output_dir.mkdir(parents=True, exist_ok=True)
    splits = [
        ("Train", "train_features.csv", train_df, x_train, y_train),
        ("Validation", "val_features.csv", val_df, x_val, y_val),
        ("Test", "test_features.csv", test_df, x_test, y_test),
    ]

    print("=== Exported Chronological Feature Splits [REAL_HM_TRANSACTIONS] ===")
    print(f"Source dataset: {input_path}")
    print(f"Target column: {TARGET_COL}")
    print(f"Feature count: {len(feature_names)}")
    print(f"Feature columns: {feature_names}\n")

    for split_name, filename, raw_split_df, x_mat, y_vec in splits:
        out_df = x_mat.copy()
        out_df[TARGET_COL] = y_vec.values
        out_path = output_dir / filename
        out_df.to_csv(out_path, index=False)

        min_date = raw_split_df["date"].min().strftime("%Y-%m-%d")
        max_date = raw_split_df["date"].max().strftime("%Y-%m-%d")
        print(
            f"{split_name:10s} -> {out_path.name:18s} | "
            f"dates: {min_date} to {max_date} | "
            f"rows: {out_df.shape[0]:,} | "
            f"cols: {out_df.shape[1]} | "
            f"target: {TARGET_COL}"
        )


def main() -> None:
    """CLI entry point for exporting teammate split CSVs."""
    export_splits()


if __name__ == "__main__":
    main()
