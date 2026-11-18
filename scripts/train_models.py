"""
CLI tool to train and evaluate ML price forecasting models for supported crop-market series.

Usage:
    python scripts/train_models.py
    python scripts/train_models.py --crop "Wheat (गेहूं)" --market "Azadpur" --horizon 7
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
from app.models.crop import Crop
from app.models.market import Market
from app.models.price import PriceRecord
from app.ml.trainer import PriceModelTrainer


def main():
    parser = argparse.ArgumentParser(description="Train and evaluate agricultural price forecasting models.")
    parser.add_argument("--crop", type=str, default=None, help="Crop name filter.")
    parser.add_argument("--market", type=str, default=None, help="Market name filter.")
    parser.add_argument("--horizon", type=int, default=7, help="Forecast horizon in days.")
    parser.add_argument("--model-type", type=str, default="hist_gradient_boosting", choices=["hist_gradient_boosting", "random_forest"])
    args = parser.parse_args()

    db = SessionLocal()
    trainer = PriceModelTrainer(db, model_dir="models")

    try:
        # Find all crop & market pairs with sufficient data
        query = (
            db.query(PriceRecord.crop_id, PriceRecord.market_id, Crop.name, Market.name)
            .join(Crop, PriceRecord.crop_id == Crop.id)
            .join(Market, PriceRecord.market_id == Market.id)
            .group_by(PriceRecord.crop_id, PriceRecord.market_id)
        )

        if args.crop:
            query = query.filter(Crop.name.ilike(f"%{args.crop}%"))
        if args.market:
            query = query.filter(Market.name.ilike(f"%{args.market}%"))

        series_list = query.all()
        if not series_list:
            print("No matching crop and market series found in database.")
            return

        print("=" * 80)
        print("AGRICULTURAL PRICE FORECASTING MODEL TRAINING & EVALUATION")
        print("=" * 80)
        print(f"Total Candidate Series to Process: {len(series_list)}")
        print(f"Forecast Horizon: {args.horizon} days | Model Algorithm: {args.model_type}")
        print("-" * 80)

        trained_count = 0
        for crop_id, market_id, crop_name, market_name in series_list:
            try:
                res = trainer.train_and_evaluate(
                    crop_id=crop_id,
                    market_id=market_id,
                    horizon_days=args.horizon,
                    model_type=args.model_type,
                )
                trained_count += 1
                print(
                    f"[PASS] {res.crop_name:<20} @ {res.market_name:<16} | "
                    f"MAE: Rs.{res.mae:.2f}/Q (Baseline: Rs.{res.baseline_mae:.2f}) | "
                    f"RMSE: Rs.{res.rmse:.2f} | MAPE: {res.mape:.2f}% | R2: {res.r2_score:.3f}",
                    flush=True,
                )
            except Exception as e:
                print(f"[FAIL] {crop_name} @ {market_name}: Skipped ({e})", flush=True)

        print("=" * 80)
        print(f"Training Complete. Successfully trained and serialized {trained_count} model pipelines into models/")
        print("=" * 80)
    finally:
        db.close()


if __name__ == "__main__":
    main()
