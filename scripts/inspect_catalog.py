"""Inspect the raw H&M product catalog sample dataset."""

from pathlib import Path

import pandas as pd


DATA_PATH = (
    Path(__file__).resolve().parent.parent
    / "data"
    / "raw"
    / "H&M-dataset-sample.csv"
)


def main() -> None:
    """Load the raw catalog CSV and print schema, quality, and sample summaries."""
    pd.set_option("display.max_columns", None)
    pd.set_option("display.width", 1000)
    pd.set_option("display.max_colwidth", 60)

    df = pd.read_csv(DATA_PATH)
    rows, cols = df.shape

    print("=== 1. Dataset Shape ===")
    print(f"Rows: {rows}, Columns: {cols}\n")

    print("=== 2. Column Names and Data Types ===")
    dtypes_df = pd.DataFrame(
        {"column": df.columns, "dtype": df.dtypes.astype(str).values}
    )
    print(dtypes_df.to_string(index=False))
    print()

    print("=== 3. Missing Value Counts and Percentages ===")
    missing_count = df.isna().sum()
    missing_pct = (missing_count / len(df) * 100).round(2)
    missing_df = pd.DataFrame(
        {
            "column": df.columns,
            "missing_count": missing_count.values,
            "missing_pct": missing_pct.values,
        }
    )
    print(missing_df.to_string(index=False))
    print()

    print("=== 4. Duplicate product_code Count ===")
    dup_total = int(df["product_code"].duplicated().sum())
    dup_non_null = int(df["product_code"].dropna().duplicated().sum())
    print(f"Duplicate rows by product_code: {dup_total} (non-null duplicates: {dup_non_null})\n")

    print("=== 5. Unique Value Counts (Selected Columns) ===")
    selected_cols = ["brand", "category", "color", "size", "in_stock"]
    for col in selected_cols:
        print(f"{col}: {df[col].nunique(dropna=True)} unique non-null values")
    print()

    print("=== 6. Top 10 Categories by Item Count ===")
    top_categories = df["category"].value_counts(dropna=False).head(10)
    print(top_categories.to_string())
    print()

    print("=== 7. Sample Rows (5 rows) ===")
    sample_cols = [
        "product_code",
        "product_name",
        "category",
        "color",
        "size",
        "final_price",
        "in_stock",
    ]
    print(df[sample_cols].head(5).to_string(index=False))


if __name__ == "__main__":
    main()
