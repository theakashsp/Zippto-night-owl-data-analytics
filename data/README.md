# Data Directory Guide

- `data/raw/` — Local raw dataset extracted from the competition ZIP archive (git-ignored to keep customer-level data out of the public repository).
- `data/processed/` — Contains:
  - Local-only row-level artifacts (`zippto.duckdb`, `orders_clean.parquet`, `refunds_clean.parquet`) — git-ignored.
  - Compact, anonymized aggregate artifacts (`agg_*.parquet`, `agg_*.csv`, `summary_metrics.json`) — committed for fast, zero-login Streamlit Community Cloud deployment.

To rebuild all processed files from scratch:

```bash
python src/run_pipeline.py
```
