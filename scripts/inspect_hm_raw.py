"""Inspect the raw H&M Kaggle dataset files (articles.csv and transactions_train.csv)."""

from pathlib import Path

import pandas as pd


ROOT_DIR = Path(__file__).resolve().parent.parent
ARTICLES_PATH = ROOT_DIR / "data" / "raw" / "articles.csv"
TRANSACTIONS_PATH = ROOT_DIR / "data" / "raw" / "transactions_train.csv"
CHUNK_SIZE = 1_000_000


def inspect_articles(articles_path: Path = ARTICLES_PATH) -> None:
    """Inspect data/raw/articles.csv without modifying it."""
    articles = pd.read_csv(articles_path, dtype={"article_id": "string"})
    rows, cols = articles.shape

    print("=== 1. articles.csv Inspection ===")
    print(f"Path: {articles_path}")
    print(f"Shape: {rows:,} rows x {cols} columns")
    print(f"Unique article_id count: {articles['article_id'].nunique(dropna=True):,}\n")

    missing_count = articles.isna().sum()
    missing_pct = (missing_count / len(articles) * 100).round(2)
    missing_df = pd.DataFrame(
        {
            "column": articles.columns,
            "missing_count": missing_count.values,
            "missing_pct": missing_pct.values,
        }
    )
    print("Missing Values (articles.csv):")
    print(missing_df.to_string(index=False))
    print()

    print("Top 10 product_group_name Values:")
    print(articles["product_group_name"].value_counts(dropna=False).head(10).to_string())
    print()


def inspect_transactions(
    transactions_path: Path = TRANSACTIONS_PATH,
    chunksize: int = CHUNK_SIZE,
) -> None:
    """Inspect data/raw/transactions_train.csv in memory-safe chunks."""
    usecols = ["t_dat", "article_id", "price", "sales_channel_id"]
    dtypes = {
        "t_dat": "string",
        "article_id": "string",
        "price": "float64",
        "sales_channel_id": "float64",
    }

    total_rows = 0
    min_dat: str | None = None
    max_dat: str | None = None
    unique_articles: set[str] = set()
    missing_counts = {col: 0 for col in usecols}

    reader = pd.read_csv(
        transactions_path,
        usecols=usecols,
        dtype=dtypes,
        chunksize=chunksize,
    )

    for chunk in reader:
        total_rows += len(chunk)

        for col in usecols:
            missing_counts[col] += int(chunk[col].isna().sum())

        valid_dates = chunk["t_dat"].dropna()
        if not valid_dates.empty:
            c_min = str(valid_dates.min())
            c_max = str(valid_dates.max())
            min_dat = c_min if min_dat is None or c_min < min_dat else min_dat
            max_dat = c_max if max_dat is None or c_max > max_dat else max_dat

        unique_articles.update(chunk["article_id"].dropna().unique().tolist())

    print("=== 2. transactions_train.csv Inspection (Chunked) ===")
    print(f"Path: {transactions_path}")
    print(f"Total rows: {total_rows:,}")
    print(f"Exact date range (t_dat): {min_dat} to {max_dat}")
    print(f"Total unique article_id count: {len(unique_articles):,}\n")

    missing_df = pd.DataFrame(
        [
            {"column": col, "missing_count": missing_counts[col]}
            for col in usecols
        ]
    )
    print("Missing Value Counts (selected columns):")
    print(missing_df.to_string(index=False))
    print()


def main() -> None:
    """Run raw inspection on articles.csv and transactions_train.csv."""
    inspect_articles()
    inspect_transactions()
    print("=== 3. SKU Granularity Note ===")
    print(
        "Granularity Note: article_id represents H&M's article/color level "
        "and does not include size-level granularity."
    )


if __name__ == "__main__":
    main()
