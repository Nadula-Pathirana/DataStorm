"""
Data Storm 7.0 — Bronze Layer Ingestion
Team: Axion

PURPOSE:
- Raw ingestion ONLY (no transformations, no validation)
- Preserve source data as-is into Parquet format
- Generate ingestion metadata logs

STRICT RULE:
- No cleaning
- No schema validation
- No type casting
- No rejection logic
"""

from pathlib import Path
import pandas as pd
import json
from datetime import datetime
import os

# =========================
# CONFIGURATION
# =========================

CONFIG = {
    "BASE_PATH": Path("."),
    "RAW_PATH": Path("data/raw"),
    "BRONZE_PATH": Path("data/bronze"),
    "LOG_PATH": Path("logs"),

    "FILES": {
        "transactions": "transactions_history_final.csv",
        "outlets": "outlet_master.csv",
        "coordinates": "outlet_coordinates.csv",
        "seasonality": "distributor_seasonality_details.csv",
        "holidays": "holiday_list.csv"
    }
}


# =========================
# UTILITIES
# =========================

def create_directories():
    """Create required Bronze + log directories."""
    CONFIG["BRONZE_PATH"].mkdir(parents=True, exist_ok=True)
    CONFIG["LOG_PATH"].mkdir(parents=True, exist_ok=True)


def log_event(logs, dataset, status, rows=None, cols=None, file_size=None, error=None):
    """Append ingestion metadata event."""
    logs.append({
        "timestamp": datetime.now().isoformat(),
        "dataset": dataset,
        "status": status,
        "rows": rows,
        "columns": cols,
        "file_size_mb": file_size,
        "error": error
    })


def load_raw_file(file_path: Path):
    """Load CSV exactly as-is (NO transformations)."""
    return pd.read_csv(file_path, low_memory=False)


def save_bronze(df: pd.DataFrame, output_path: Path):
    """Save raw dataframe to Bronze as parquet."""
    df.to_parquet(output_path, engine="pyarrow", index=False)


# =========================
# MAIN PIPELINE
# =========================

def main():

    print("\n==============================")
    print(" BRONZE LAYER INGESTION")
    print("==============================\n")

    create_directories()

    logs = []
    summary = []

    for dataset_name, filename in CONFIG["FILES"].items():

        raw_file = CONFIG["RAW_PATH"] / filename
        output_file = CONFIG["BRONZE_PATH"] / f"{dataset_name}.parquet"

        print(f"\n📂 Processing: {dataset_name}")
        print(f"   File: {filename}")

        # -------------------------
        # Step 1: File existence
        # -------------------------
        if not raw_file.exists():
            print(f"   ❌ Missing file: {raw_file}")
            log_event(logs, dataset_name, "FAILED", error="File not found")
            continue

        try:
            # -------------------------
            # Step 2: Load raw file
            # -------------------------
            file_size_mb = raw_file.stat().st_size / (1024 * 1024)
            df = load_raw_file(raw_file)

            rows, cols = df.shape

            print(f"   ✅ Loaded successfully")
            print(f"   Rows: {rows:,} | Columns: {cols}")

            # Show schema snapshot (no validation)
            print(f"   Columns: {list(df.columns)}")

            # -------------------------
            # Step 3: Save to Bronze
            # -------------------------
            save_bronze(df, output_file)

            print(f"   💾 Saved to Bronze: {output_file}")

            # -------------------------
            # Step 4: Logging
            # -------------------------
            log_event(
                logs,
                dataset_name,
                "SUCCESS",
                rows=rows,
                cols=cols,
                file_size=round(file_size_mb, 3)
            )

            summary.append({
                "dataset": dataset_name,
                "rows": rows,
                "columns": cols,
                "status": "SUCCESS"
            })

        except Exception as e:
            print(f"   ❌ Error: {str(e)}")

            log_event(
                logs,
                dataset_name,
                "FAILED",
                error=str(e)
            )

            summary.append({
                "dataset": dataset_name,
                "rows": 0,
                "columns": 0,
                "status": "FAILED"
            })

    # =========================
    # FINAL SUMMARY REPORT
    # =========================

    print("\n==============================")
    print(" INGESTION SUMMARY")
    print("==============================")

    summary_df = pd.DataFrame(summary)
    print(summary_df)

    # Save logs
    log_file = CONFIG["LOG_PATH"] / "bronze_ingestion_log.json"

    with open(log_file, "w") as f:
        json.dump(logs, f, indent=2)

    print(f"\n📄 Log saved to: {log_file}")

    print("\n==============================")
    print(" BRONZE LAYER COMPLETE")
    print("==============================\n")


if __name__ == "__main__":
    main()