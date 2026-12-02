"""
Idempotent production bootstrap script for Render / Cloud deployments.

Behavior:
1. Initializes database schema safely (never drops or overwrites existing tables).
2. If database already contains price records, skips CSV ingestion without altering existing data.
3. If target database is empty (e.g., fresh PostgreSQL or Persistent Disk):
   - Uses existing raw CSV dataset if present, or generates the standard dataset.
   - Ingests records idempotently into crops, markets, and price_records.
4. Ensures model_metrics are populated from models/*_meta.json (fast path) and
   trains any missing *.joblib pipelines if needed.
"""

import json
import logging
import runpy
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import settings
from app.database.init_db import init_db
from app.database.session import SessionLocal
from app.ml.trainer import PriceModelTrainer, slugify
from app.models import Crop, Market, ModelMetric, PriceRecord
from app.services.ingestion_service import AgriculturalDataIngestionPipeline

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("bootstrap_db")


def _seed_metrics_from_meta(db, model_dir: Path) -> int:
    """Loads precomputed evaluation metrics from models/*_meta.json without re-training."""
    meta_files = sorted(model_dir.glob("*_meta.json"))
    if not meta_files:
        return 0

    crop_map = {c.name: c.id for c in db.query(Crop).all()}
    market_map = {m.name: m.id for m in db.query(Market).all()}

    inserted = 0
    for meta_path in meta_files:
        try:
            with open(meta_path, "r", encoding="utf-8") as f:
                meta = json.load(f)
            crop_name = meta["crop_name"]
            market_name = meta["market_name"]
            trained_at_raw = meta.get("trained_at")
            trained_at = (
                datetime.fromisoformat(trained_at_raw)
                if trained_at_raw
                else datetime.now(timezone.utc)
            )
            variety = meta.get("variety", "Standard")
            features = ",".join(meta.get("features_used", []))
            db.add(
                ModelMetric(
                    model_name=meta["model_name"],
                    model_version=meta["model_version"],
                    crop_name=crop_name,
                    market_name=market_name,
                    crop_id=crop_map.get(crop_name),
                    market_id=market_map.get(market_name),
                    horizon_days=int(meta.get("horizon_days", 7)),
                    train_samples=int(meta["train_samples"]),
                    test_samples=int(meta["test_samples"]),
                    mae=float(meta["mae"]),
                    rmse=float(meta["rmse"]),
                    mape=float(meta["mape"]),
                    baseline_mae=float(meta["baseline_mae"]),
                    baseline_rmse=float(meta["baseline_rmse"]),
                    baseline_mape=float(meta["baseline_mape"]),
                    r2_score=float(meta["r2_score"]),
                    features_used=f"variety:{variety};{features}",
                    trained_at=trained_at,
                )
            )
            inserted += 1
        except Exception as exc:
            logger.warning("Failed to seed metric from %s: %s", meta_path.name, exc)

    if inserted > 0:
        db.commit()
    return inserted


def bootstrap() -> None:
    init_db()
    db = SessionLocal()
    try:
        crop_count = db.query(Crop).count()
        price_count = db.query(PriceRecord).count()
        metric_count = db.query(ModelMetric).count()
        logger.info(
            "Current DB state -> crops: %d, price_records: %d, model_metrics: %d",
            crop_count,
            price_count,
            metric_count,
        )

        # 1. Populate database only if empty
        if price_count == 0:
            raw_csv = REPO_ROOT / "data" / "raw" / "agmarknet_daily_mandi_prices_2024.csv"
            if not raw_csv.is_file():
                logger.info("Raw CSV dataset not found on disk; generating dataset...")
                runpy.run_path(str(REPO_ROOT / "scripts" / "generate_raw_dataset.py"), run_name="__main__")

            if raw_csv.is_file():
                logger.info("Ingesting agricultural dataset from %s...", raw_csv)
                pipeline = AgriculturalDataIngestionPipeline(db)
                summary = pipeline.ingest_csv(str(raw_csv), source_name="Agmarknet")
                logger.info(
                    "Ingestion complete -> accepted: %d, duplicates: %d, rejected: %d",
                    summary.accepted_count,
                    summary.duplicate_count,
                    summary.rejected_count,
                )
            else:
                logger.warning("Raw CSV dataset still unavailable; skipping seed.")
        else:
            logger.info("Database already populated; skipping CSV ingestion.")

        # 2. Ensure ML artifacts (*.joblib) & model_metrics exist
        model_dir = Path(settings.MODEL_DIR)
        model_dir.mkdir(parents=True, exist_ok=True)
        existing_joblib = list(model_dir.glob("*_model.joblib"))
        metric_count = db.query(ModelMetric).count()

        if len(existing_joblib) > 0 and metric_count == 0:
            seeded = _seed_metrics_from_meta(db, model_dir)
            logger.info("Seeded %d ModelMetric rows from *_meta.json.", seeded)
            metric_count = db.query(ModelMetric).count()

        if len(existing_joblib) == 0 or metric_count == 0:
            logger.info("Training missing ML models (joblib files: %d, metrics: %d)...", len(existing_joblib), metric_count)
            trainer = PriceModelTrainer(db, model_dir=str(model_dir))
            series_list = (
                db.query(PriceRecord.crop_id, PriceRecord.market_id, Crop.name, Market.name)
                .join(Crop, PriceRecord.crop_id == Crop.id)
                .join(Market, PriceRecord.market_id == Market.id)
                .group_by(PriceRecord.crop_id, PriceRecord.market_id, Crop.name, Market.name)
                .all()
            )
            trained = 0
            for crop_id, market_id, crop_name, market_name in series_list:
                model_path = model_dir / f"{slugify(crop_name)}_{slugify(market_name)}_model.joblib"
                if model_path.is_file() and metric_count > 0:
                    continue
                try:
                    trainer.train_and_evaluate(crop_id=crop_id, market_id=market_id, horizon_days=7)
                    trained += 1
                except Exception as exc:
                    logger.debug("Skipped %s @ %s: %s", crop_name, market_name, exc)
            logger.info("ML bootstrap finished (%d series trained).", trained)
        else:
            logger.info("ML artifacts & metrics ready (%d joblib files, %d metric rows).", len(existing_joblib), metric_count)
    finally:
        db.close()


if __name__ == "__main__":
    bootstrap()
