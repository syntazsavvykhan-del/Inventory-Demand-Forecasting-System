"""Aggregate raw H&M transactions into a clean 12-month daily SKU demand panel.

Reads ``data/raw/transactions_train.csv`` in chunks (chunksize=1,000,000) to stay
memory-safe, filters to the last 12 months of available transaction dates,
selects the top 200 ``article_id``s by total units sold, reindexes all 200
articles across every date in the 12-month window (filling zero-sale days),
joins catalog metadata from ``data/raw/articles.csv``, and saves the output to
``data/processed/hm_daily_demand.csv``.
"""

from pathlib import Path

import pandas as pd


ROOT_DIR = Path(__file__).resolve().parent.parent
ARTICLES_PATH = ROOT_DIR / "data" / "raw" / "articles.csv"
TRANSACTIONS_PATH = ROOT_DIR / "data" / "raw" / "transactions_train.csv"
OUTPUT_PATH = ROOT_DIR / "data" / "processed" / "hm_daily_demand.csv"

CHUNK_SIZE = 1_000_000
TOP_N_ARTICLES = 200


def find_max_transaction_date(
    transactions_path: Path = TRANSACTIONS_PATH,
    chunksize: int = CHUNK_SIZE,
) -> pd.Timestamp:
    """Find the latest transaction date (t_dat) using a single chunked scan."""
    max_dat: str | None = None
    reader = pd.read_csv(
        transactions_path,
        usecols=["t_dat"],
        dtype={"t_dat": "string"},
        chunksize=chunksize,
    )
    for chunk in reader:
        valid_dates = chunk["t_dat"].dropna()
        if not valid_dates.empty:
            c_max = str(valid_dates.max())
            if max_dat is None or c_max > max_dat:
                max_dat = c_max

    if max_dat is None:
        raise ValueError("No valid t_dat values found in transactions_train.csv.")
    return pd.to_datetime(max_dat)


def aggregate_daily_demand(
    transactions_path: Path = TRANSACTIONS_PATH,
    articles_path: Path = ARTICLES_PATH,
    output_path: Path = OUTPUT_PATH,
    chunksize: int = CHUNK_SIZE,
    top_n: int = TOP_N_ARTICLES,
) -> pd.DataFrame:
    """Build the 12-month top-N daily demand panel from raw H&M CSVs."""
    max_date = find_max_transaction_date(transactions_path, chunksize=chunksize)
    # Inclusive 12-month window ending on max_date (e.g., 2019-09-23 to 2020-09-22).
    cutoff_date = max_date - pd.DateOffset(months=12) + pd.Timedelta(days=1)
    cutoff_str = cutoff_date.strftime("%Y-%m-%d")
    max_str = max_date.strftime("%Y-%m-%d")

    chunk_aggs = []
    reader = pd.read_csv(
        transactions_path,
        usecols=["t_dat", "article_id", "price"],
        dtype={"t_dat": "string", "article_id": "string", "price": "float64"},
        chunksize=chunksize,
    )
    for chunk in reader:
        filtered = chunk[chunk["t_dat"] >= cutoff_str]
        if filtered.empty:
            continue

        grouped = (
            filtered.groupby(["t_dat", "article_id"], as_index=False)
            .agg(
                units_sold=("article_id", "size"),
                price_sum=("price", "sum"),
                price_count=("price", "count"),
            )
        )
        chunk_aggs.append(grouped)

    if not chunk_aggs:
        raise ValueError(f"No transactions found on or after {cutoff_str}.")

    daily_raw = (
        pd.concat(chunk_aggs, ignore_index=True)
        .groupby(["t_dat", "article_id"], as_index=False)
        .agg(
            units_sold=("units_sold", "sum"),
            price_sum=("price_sum", "sum"),
            price_count=("price_count", "sum"),
        )
    )
    daily_raw["avg_price"] = daily_raw["price_sum"] / daily_raw["price_count"].replace(0, pd.NA)
    daily_raw["date"] = pd.to_datetime(daily_raw["t_dat"])
    daily_raw = daily_raw.rename(columns={"article_id": "sku"})

    # Select top N articles by total units sold across the 12-month window.
    top_skus = (
        daily_raw.groupby("sku")["units_sold"]
        .sum()
        .nlargest(top_n)
        .index.tolist()
    )
    daily_top = daily_raw[daily_raw["sku"].isin(top_skus)][
        ["date", "sku", "units_sold", "avg_price"]
    ].copy()

    # Reindex every selected article across every date in the 12-month window.
    all_dates = pd.date_range(start=cutoff_date, end=max_date, freq="D")
    full_index = pd.MultiIndex.from_product(
        [sorted(top_skus), all_dates], names=["sku", "date"]
    )
    panel = (
        daily_top.set_index(["sku", "date"])
        .reindex(full_index)
        .reset_index()
    )
    panel["units_sold"] = panel["units_sold"].fillna(0).astype(int)
    panel["avg_price"] = (
        panel.sort_values(["sku", "date"])
        .groupby("sku")["avg_price"]
        .transform(lambda s: s.ffill().bfill())
    )

    # Join product metadata from data/raw/articles.csv.
    articles = pd.read_csv(
        articles_path,
        usecols=[
            "article_id",
            "prod_name",
            "product_group_name",
            "product_type_name",
            "colour_group_name",
        ],
        dtype={"article_id": "string"},
    ).rename(
        columns={
            "article_id": "sku",
            "product_group_name": "category",
            "colour_group_name": "color",
        }
    )

    panel = panel.merge(articles, on="sku", how="left")
    panel["data_source"] = "REAL_HM_TRANSACTIONS"
    panel["date"] = panel["date"].dt.strftime("%Y-%m-%d")

    ordered_cols = [
        "date",
        "sku",
        "category",
        "product_type_name",
        "color",
        "units_sold",
        "prod_name",
        "avg_price",
        "data_source",
    ]
    panel = (
        panel[ordered_cols]
        .sort_values(["sku", "date"])
        .reset_index(drop=True)
    )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    panel.to_csv(output_path, index=False)

    print("=== H&M Real Daily Demand Aggregation Summary ===")
    print(f"Source transactions window: {cutoff_str} to {max_str} ({len(all_dates)} days)")
    print(f"Output saved to: {output_path}")
    print(f"Shape: {panel.shape[0]:,} rows x {panel.shape[1]} columns")
    print(f"Unique SKUs (article_id): {panel['sku'].nunique()}")
    print(f"Total units sold: {panel['units_sold'].sum():,}")
    zero_pct = (panel["units_sold"] == 0).mean() * 100
    print(f"Zero-demand rows: {(panel['units_sold'] == 0).sum():,} ({zero_pct:.2f}%)")
    print(f"data_source: {panel['data_source'].unique().tolist()}")
    print("\nMissing values per column:")
    print(panel.isna().sum().to_string())
    return panel


def main() -> None:
    """CLI entry point for daily demand aggregation."""
    aggregate_daily_demand()


if __name__ == "__main__":
    main()
