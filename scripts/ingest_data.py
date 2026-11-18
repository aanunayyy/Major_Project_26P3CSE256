"""
Command-line data ingestion tool for Smart Agri Market Intelligence Platform.

Usage:
    python scripts/ingest_data.py --file data/raw/agmarknet_daily_mandi_prices_2024.csv
"""

import sys
import argparse
from pathlib import Path

# Ensure UTF-8 output on Windows consoles
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

# Add backend directory to sys.path
backend_dir = Path(__file__).resolve().parent.parent / "backend"
sys.path.insert(0, str(backend_dir))

from app.database.session import SessionLocal
from app.database.init_db import init_db
from app.services.ingestion_service import AgriculturalDataIngestionPipeline


def main():
    parser = argparse.ArgumentParser(description="Ingest Agmarknet / OGD India agricultural price datasets.")
    parser.add_argument(
        "--file",
        type=str,
        default="data/raw/agmarknet_daily_mandi_prices_2024.csv",
        help="Path to CSV dataset file to ingest.",
    )
    parser.add_argument(
        "--source",
        type=str,
        default="Agmarknet",
        help="Data source identifier string.",
    )
    args = parser.parse_args()

    file_path = Path(args.file)
    if not file_path.is_file():
        print(f"Error: Dataset file not found at: {file_path}")
        sys.exit(1)

    print(f"Starting ingestion of: {file_path}")
    db = SessionLocal()
    try:
        pipeline = AgriculturalDataIngestionPipeline(db)
        summary = pipeline.ingest_csv(str(file_path), source_name=args.source)

        print("=" * 60)
        print("DATA INGESTION REPORT")
        print("=" * 60)
        print(f"Source File:      {summary.source_file}")
        print(f"Total Rows:       {summary.total_rows}")
        print(f"Accepted Records: {summary.accepted_count}")
        print(f"Duplicates:       {summary.duplicate_count}")
        print(f"Rejected Records: {summary.rejected_count}")
        print(f"Crops Created:    {summary.crops_created}")
        print(f"Markets Created:  {summary.markets_created}")
        if summary.rejection_reasons:
            print("Rejection Details:")
            for reason, count in summary.rejection_reasons.items():
                print(f"  - {reason}: {count}")
        print(f"Status:           {summary.status.upper()}")
        print(f"Message:          {summary.message}")
        print("=" * 60)
    except Exception as e:
        print(f"Ingestion failed with error: {e}")
        sys.exit(1)
    finally:
        db.close()


if __name__ == "__main__":
    main()
