"""Baseline Linear Regression forecasting model with chronological evaluation."""

import argparse
from datetime import datetime
from pathlib import Path
import sys
from typing import Dict, List

import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, r2_score, root_mean_squared_error


ROOT_DIR = Path(__file__).resolve().parent.parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.data_pipeline import (  # noqa: E402
    NUMERIC_FEATURE_COLUMNS,
    chronological_split,
    clean_and_sort_demand,
    engineer_features,
    prepare_train_val_test_matrices,
)

DEFAULT_DATA_PATH = ROOT_DIR / "data" / "processed" / "hm_daily_demand.csv"
DEFAULT_LOG_PATH = ROOT_DIR / "docs" / "model_performance_log.md"


def evaluate_predictions(y_true: pd.Series, y_pred: np.ndarray) -> Dict[str, float]:
    """Compute MAE, RMSE, and R^2 regression metrics."""
    return {
        "mae": float(mean_absolute_error(y_true, y_pred)),
        "rmse": float(root_mean_squared_error(y_true, y_pred)),
        "r2": float(r2_score(y_true, y_pred)),
    }


def detect_data_tag(df: pd.DataFrame) -> str:
    """Return an explicit data-source tag (synthetic vs. real)."""
    if "data_source" in df.columns:
        sources = set(df["data_source"].dropna().astype(str).unique())
        if "SYNTHETIC_DEMO" in sources:
            return "[SYNTHETIC_DEMO - NOT FOR FINAL REPORT]"
        if "REAL_HM_TRANSACTIONS" in sources:
            return "[REAL_HM_TRANSACTIONS]"
    return "[REAL_DATA]"


def write_performance_log(
    log_path: Path,
    data_path: Path,
    tag: str,
    split_summary: List[Dict[str, str]],
    metrics_rows: List[Dict[str, object]],
    feature_count: int,
) -> None:
    """Append the chronological baseline evaluation summary to markdown."""
    log_path.parent.mkdir(parents=True, exist_ok=True)
    run_timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    try:
        display_data_path = data_path.resolve().relative_to(ROOT_DIR.resolve()).as_posix()
    except ValueError:
        display_data_path = data_path.as_posix()

    section_lines = [
        f"## Baseline Linear Regression Run ({run_timestamp})",
        "",
        f"- **Data Tag:** `{tag}`",
        f"- **Input Dataset:** `{display_data_path}`",
        "- **Model:** `sklearn.linear_model.LinearRegression`",
        f"- **Total Model Features:** {feature_count} (numeric: {len(NUMERIC_FEATURE_COLUMNS)}, one-hot `category` fitted on Train only)",
        f"- **Numeric Features:** `{', '.join(NUMERIC_FEATURE_COLUMNS)}`",
        "",
        "### Chronological Split Summary",
        "",
        "| Split | Date Range | Rows | Unique Dates | Unique SKUs |",
        "| --- | --- | ---: | ---: | ---: |",
    ]
    for row in split_summary:
        section_lines.append(
            f"| {row['split']} | {row['date_range']} | {row['rows']} | {row['dates']} | {row['skus']} |"
        )

    section_lines.extend(
        [
            "",
            f"### Evaluation Metrics {tag}",
            "",
            "| Split | MAE | RMSE | R^2 |",
            "| --- | ---: | ---: | ---: |",
        ]
    )
    for m in metrics_rows:
        section_lines.append(
            f"| {m['split']} | {m['mae']:.4f} | {m['rmse']:.4f} | {m['r2']:.4f} |"
        )
    section_lines.append("")

    section_text = "\n".join(section_lines)
    if log_path.exists() and log_path.read_text(encoding="utf-8").strip():
        existing = log_path.read_text(encoding="utf-8").rstrip()
        log_path.write_text(f"{existing}\n\n---\n\n{section_text}", encoding="utf-8")
    else:
        header = "# StockWise Intelligence — Model Performance Log\n\n"
        log_path.write_text(header + section_text, encoding="utf-8")


def run_baseline(
    data_path: Path = DEFAULT_DATA_PATH,
    log_path: Path = DEFAULT_LOG_PATH,
) -> Dict[str, Dict[str, float]]:
    """Load daily SKU demand, run pipeline, fit LinearRegression, and log metrics."""
    raw_df = pd.read_csv(data_path)
    tag = detect_data_tag(raw_df)

    cleaned_df = clean_and_sort_demand(raw_df)
    featured_df = engineer_features(cleaned_df)
    train_df, val_df, test_df = chronological_split(
        featured_df, train_frac=0.70, val_frac=0.15
    )

    x_train, y_train, x_val, y_val, x_test, y_test, feature_names = (
        prepare_train_val_test_matrices(train_df, val_df, test_df)
    )

    model = LinearRegression()
    model.fit(x_train, y_train)

    val_pred = model.predict(x_val)
    test_pred = model.predict(x_test)

    val_metrics = evaluate_predictions(y_val, val_pred)
    test_metrics = evaluate_predictions(y_test, test_pred)

    split_summary = []
    for name, part in (("Train", train_df), ("Validation", val_df), ("Test", test_df)):
        split_summary.append(
            {
                "split": name,
                "date_range": f"{part['date'].min().strftime('%Y-%m-%d')} to {part['date'].max().strftime('%Y-%m-%d')}",
                "rows": str(len(part)),
                "dates": str(part["date"].nunique()),
                "skus": str(part["sku"].nunique()),
            }
        )

    metrics_rows = [
        {"split": "Validation", **val_metrics},
        {"split": "Test", **test_metrics},
    ]

    print(f"=== Linear Regression Baseline {tag} ===")
    print(f"Dataset: {data_path}")
    print(f"Features: {len(feature_names)} total ({len(NUMERIC_FEATURE_COLUMNS)} numeric + one-hot category)\n")

    print("Chronological Split Summary:")
    split_table = pd.DataFrame(split_summary)
    print(split_table.to_string(index=False))
    print()

    print(f"Evaluation Metrics {tag}:")
    eval_table = pd.DataFrame(
        [
            {
                "Split": m["split"],
                "MAE": f"{m['mae']:.4f}",
                "RMSE": f"{m['rmse']:.4f}",
                "R2": f"{m['r2']:.4f}",
            }
            for m in metrics_rows
        ]
    )
    print(eval_table.to_string(index=False))
    print()

    write_performance_log(
        log_path=log_path,
        data_path=data_path,
        tag=tag,
        split_summary=split_summary,
        metrics_rows=metrics_rows,
        feature_count=len(feature_names),
    )
    print(f"Saved performance log to: {log_path}")

    return {"validation": val_metrics, "test": test_metrics}


def main() -> None:
    """CLI entry point for the Linear Regression baseline."""
    parser = argparse.ArgumentParser(
        description="Train and evaluate chronological Linear Regression baseline."
    )
    parser.add_argument(
        "--data-path",
        "--input",
        dest="data_path",
        type=Path,
        default=DEFAULT_DATA_PATH,
        help="Path to daily SKU demand CSV.",
    )
    parser.add_argument(
        "--log",
        type=Path,
        default=DEFAULT_LOG_PATH,
        help="Path to markdown performance log.",
    )
    args = parser.parse_args()
    run_baseline(data_path=args.data_path, log_path=args.log)


if __name__ == "__main__":
    main()
