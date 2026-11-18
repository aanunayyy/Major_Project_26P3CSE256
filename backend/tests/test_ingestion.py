import tempfile
from pathlib import Path
from datetime import date
import pandas as pd
import pytest

from app.services.ingestion_service import (
    AgriculturalDataIngestionPipeline,
    parse_date_safely,
    resolve_column_mappings,
)


def test_date_parsing_formats():
    assert parse_date_safely("15/05/2024") == date(2024, 5, 15)
    assert parse_date_safely("2024-05-15") == date(2024, 5, 15)
    assert parse_date_safely("15-05-2024") == date(2024, 5, 15)
    assert parse_date_safely("") is None
    assert parse_date_safely(None) is None
    assert parse_date_safely("invalid-date") is None


def test_column_mapping_resolution():
    cols_ogd = ["State", "District", "Market", "Commodity", "Variety", "Arrival_Date", "Min_Price", "Max_Price", "Modal_Price"]
    resolved = resolve_column_mappings(cols_ogd)
    assert resolved["commodity"] == "Commodity"
    assert resolved["market"] == "Market"
    assert resolved["date"] == "Arrival_Date"
    assert resolved["modal_price"] == "Modal_Price"

    # Missing required column should raise ValueError
    with pytest.raises(ValueError):
        resolve_column_mappings(["State", "District", "Price"])


def test_ingestion_and_idempotent_deduplication(db_session):
    pipeline = AgriculturalDataIngestionPipeline(db_session)

    # Create small synthetic test CSV
    with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False, encoding="utf-8") as f:
        f.write("State,District,Market,Commodity,Variety,Grade,Arrival_Date,Min_Price,Max_Price,Modal_Price,Price_Unit\n")
        f.write("Delhi,North Delhi,TestMandi,Wheat,Standard,FAQ,2024-01-01,2200,2300,2250,Rs/Quintal\n")
        f.write("Delhi,North Delhi,TestMandi,Wheat,Standard,FAQ,2024-01-02,2210,2310,2260,Rs/Quintal\n")
        # Duplicate row
        f.write("Delhi,North Delhi,TestMandi,Wheat,Standard,FAQ,2024-01-01,2200,2300,2250,Rs/Quintal\n")
        # Invalid row (missing price)
        f.write("Delhi,North Delhi,TestMandi,Wheat,Standard,FAQ,2024-01-03,2210,2310,,Rs/Quintal\n")
        # Invalid row (negative price)
        f.write("Delhi,North Delhi,TestMandi,Wheat,Standard,FAQ,2024-01-04,-50,2310,2250,Rs/Quintal\n")
        temp_csv = f.name

    try:
        summary = pipeline.ingest_csv(temp_csv, source_name="TestAgmarknet")
        assert summary.total_rows == 5
        assert summary.accepted_count == 2
        assert summary.duplicate_count == 1
        assert summary.rejected_count == 2
        assert summary.crops_created >= 0
        assert summary.markets_created >= 1

        # Repeated ingestion should be 100% idempotent (all 2 accepted rows now detected as duplicates)
        summary_2 = pipeline.ingest_csv(temp_csv, source_name="TestAgmarknet")
        assert summary_2.accepted_count == 0
        assert summary_2.duplicate_count == 3
    finally:
        Path(temp_csv).unlink(missing_ok=True)
