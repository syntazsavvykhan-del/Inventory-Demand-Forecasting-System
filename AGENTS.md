# StockWise Intelligence — Project Rules

- **Python-First Stack:** Use Python, Pandas, NumPy, Streamlit, Plotly, Scikit-learn, and XGBoost. Do not introduce Next.js, React, or TypeScript.
- **General-Purpose Inventory Forecasting:** Build domain-agnostic forecasting and inventory logic; do not hardcode apparel-only assumptions.
- **Raw Data Immutability:** Never modify, overwrite, or delete files inside `data/raw/`. Write all cleaned or derived outputs to `data/processed/`.
- **Chronological Splits Only:** Never use random train/test splitting on time-series data. Always split strictly by date (Train -> Validation -> Test).
- **Zero Temporal Data Leakage:** Compute all lag and rolling features strictly from past observations using `.shift(1)` (never include current or future target values).
- **Label Synthetic vs. Real Data:** Clearly tag any synthetic/demo datasets, console tables, and model logs with `SYNTHETIC_DEMO` so they are never confused with real transaction data.
- **Verify Everything Empirically:** Never invent dataset columns, values, shapes, or metrics. Always verify by running Python scripts against the actual data files.
- **SKU Granularity Caution:** Do not assume product identifiers (such as `product_code` or `article_id`) represent size-level SKUs without verifying variant/size granularity in the dataset.
