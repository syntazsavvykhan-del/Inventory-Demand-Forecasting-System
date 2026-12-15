# StockWise Intelligence — Model Performance Log

## Baseline Linear Regression Run (2026-12-14 23:18:26)

- **Data Tag:** `[SYNTHETIC_DEMO - NOT FOR FINAL REPORT]`
- **Input Dataset:** `data/processed/temp_synthetic_daily_sales.csv`
- **Model:** `sklearn.linear_model.LinearRegression`
- **Total Model Features:** 69 (numeric: 9, one-hot `category` fitted on Train only)
- **Numeric Features:** `lag_1, lag_7, lag_14, rolling_mean_7, rolling_mean_14, rolling_std_7, day_of_week, month, is_weekend`

### Chronological Split Summary

| Split | Date Range | Rows | Unique Dates | Unique SKUs |
| --- | --- | ---: | ---: | ---: |
| Train | 2025-07-15 to 2025-11-07 | 23200 | 116 | 200 |
| Validation | 2025-11-08 to 2025-12-02 | 5000 | 25 | 200 |
| Test | 2025-12-03 to 2025-12-27 | 5000 | 25 | 200 |

### Evaluation Metrics [SYNTHETIC_DEMO - NOT FOR FINAL REPORT]

| Split | MAE | RMSE | R^2 |
| --- | ---: | ---: | ---: |
| Validation | 3.4003 | 4.3683 | 0.7461 |
| Test | 3.3721 | 4.3098 | 0.7428 |

---

## Baseline Linear Regression Run (2026-12-15 15:32:15)

- **Data Tag:** `[REAL_HM_TRANSACTIONS]`
- **Input Dataset:** `data/processed/hm_daily_demand.csv`
- **Model:** `sklearn.linear_model.LinearRegression`
- **Total Model Features:** 17 (numeric: 9, one-hot `category` fitted on Train only)
- **Numeric Features:** `lag_1, lag_7, lag_14, rolling_mean_7, rolling_mean_14, rolling_std_7, day_of_week, month, is_weekend`

### Chronological Split Summary

| Split | Date Range | Rows | Unique Dates | Unique SKUs |
| --- | --- | ---: | ---: | ---: |
| Train | 2019-10-07 to 2020-06-08 | 49200 | 246 | 200 |
| Validation | 2020-06-09 to 2020-07-31 | 10600 | 53 | 200 |
| Test | 2020-08-01 to 2020-09-22 | 10600 | 53 | 200 |

### Evaluation Metrics [REAL_HM_TRANSACTIONS]

| Split | MAE | RMSE | R^2 |
| --- | ---: | ---: | ---: |
| Validation | 6.8761 | 11.0792 | 0.7260 |
| Test | 5.4286 | 8.3675 | 0.7677 |
