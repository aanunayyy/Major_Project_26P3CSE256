"""
Optional Sample Data Seeding Script for Developer Testing.

Usage:
    python scripts/seed_sample_data.py         # Inserts sample authentic-format records
    python scripts/seed_sample_data.py --clear # Clears all data, restoring empty state
"""

import sys
import argparse
from datetime import date, timedelta
from pathlib import Path

# Add backend directory to sys.path
backend_dir = Path(__file__).resolve().parent.parent / "backend"
sys.path.insert(0, str(backend_dir))

from app.database.session import SessionLocal, Base, engine
from app.models import Crop, Market, PriceRecord, PriceForecast


def clear_data():
    db = SessionLocal()
    try:
        db.query(PriceForecast).delete()
        db.query(PriceRecord).delete()
        db.query(Crop).delete()
        db.query(Market).delete()
        db.commit()
        print("All database records cleared. Restored to clean empty state.")
    finally:
        db.close()


def seed_data():
    db = SessionLocal()
    try:
        # Check if already seeded
        if db.query(Crop).count() > 0:
            print("Database already contains data. Use --clear first if you wish to reset.")
            return

        print("Seeding sample crops and APMC mandis...")

        # 1. Crops
        crops = [
            Crop(name="Wheat (गेहूं)", hindi_name="गेहूं", category="Cereal", standard_unit="Quintal"),
            Crop(name="Mustard (सरसों)", hindi_name="सरसों", category="Oilseed", standard_unit="Quintal"),
            Crop(name="Onion (प्याज)", hindi_name="प्याज", category="Vegetable", standard_unit="Quintal"),
            Crop(name="Paddy / Rice (धान)", hindi_name="धान", category="Cereal", standard_unit="Quintal"),
            Crop(name="Potato (आलू)", hindi_name="आलू", category="Vegetable", standard_unit="Quintal"),
        ]
        db.add_all(crops)
        db.commit()
        for c in crops:
            db.refresh(c)

        # 2. Mandis
        markets = [
            Market(name="Azadpur Mandi", state="Delhi", district="North Delhi", latitude=28.7166, longitude=77.1722),
            Market(name="Jaipur APMC (Muhana)", state="Rajasthan", district="Jaipur", latitude=26.8322, longitude=75.7610),
            Market(name="Karnal Grain Market", state="Haryana", district="Karnal", latitude=29.6857, longitude=76.9905),
            Market(name="Indore Mandi", state="Madhya Pradesh", district="Indore", latitude=22.7196, longitude=75.8577),
        ]
        db.add_all(markets)
        db.commit()
        for m in markets:
            db.refresh(m)

        # 3. Price observations over last 14 days
        today = date.today()
        price_records = []

        base_prices = {
            crops[0].id: 2350.0, # Wheat
            crops[1].id: 5400.0, # Mustard
            crops[2].id: 1850.0, # Onion
            crops[3].id: 2200.0, # Paddy
            crops[4].id: 1100.0, # Potato
        }

        for day_offset in range(14, -1, -1):
            obs_date = today - timedelta(days=day_offset)
            for crop in crops:
                base = base_prices[crop.id]
                for market_idx, market in enumerate(markets):
                    # Slight market spread variation
                    variation = (market_idx * 25) + ((day_offset % 3) * 15) - 20
                    modal = base + variation
                    min_p = modal - 80
                    max_p = modal + 100

                    price_records.append(
                        PriceRecord(
                            crop_id=crop.id,
                            market_id=market.id,
                            observation_date=obs_date,
                            min_price=min_p,
                            max_price=max_p,
                            modal_price=modal,
                            variety="Standard",
                            grade="FAQ",
                            price_unit="INR/Quintal",
                            source="Agmarknet",
                        )
                    )

        db.add_all(price_records)
        db.commit()
        print(f"Seeded {len(crops)} crops, {len(markets)} mandis, and {len(price_records)} price observations.")
    finally:
        db.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Seed or clear demo database records.")
    parser.add_argument("--clear", action="store_true", help="Clear all database records.")
    args = parser.parse_args()

    Base.metadata.create_all(bind=engine)
    if args.clear:
        clear_data()
    else:
        seed_data()
