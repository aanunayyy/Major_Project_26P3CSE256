from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models.crop import Crop
from app.models.market import Market
from app.schemas.admin import (
    DataImportRequest,
    DataImportSummary,
    ModelTrainRequest,
    ModelTrainResponse,
)
from app.services.ingestion_service import AgriculturalDataIngestionPipeline
from app.ml.trainer import PriceModelTrainer

router = APIRouter(prefix="/admin", tags=["Admin"])


@router.post("/data/import", response_model=DataImportSummary, status_code=status.HTTP_200_OK)
def trigger_data_import(
    request: DataImportRequest,
    db: Session = Depends(get_db),
) -> DataImportSummary:
    """
    Ingest an agricultural price dataset (CSV).
    Validates records, standardizes commodity/mandi names, deduplicates, and loads into database.
    """
    file_path = request.file_path or "data/raw/agmarknet_daily_mandi_prices_2024.csv"
    if not Path(file_path).is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Dataset file not found at: {file_path}",
        )

    pipeline = AgriculturalDataIngestionPipeline(db)
    try:
        return pipeline.ingest_csv(file_path, source_name=request.source_name or "Agmarknet")
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Data ingestion pipeline error: {str(e)}",
        )


@router.post("/models/train", response_model=ModelTrainResponse, status_code=status.HTTP_200_OK)
def trigger_model_training(
    request: ModelTrainRequest,
    db: Session = Depends(get_db),
) -> ModelTrainResponse:
    """
    Train and evaluate a price forecasting model on historical records.
    Uses strict chronological train/test split and benchmarks against naive moving averages.
    """
    crop_id = request.crop_id
    market_id = request.market_id

    # Lookup by name if IDs omitted
    if not crop_id and request.crop_name:
        crop = db.query(Crop).filter(Crop.name.ilike(f"%{request.crop_name.strip()}%")).first()
        if crop:
            crop_id = crop.id
        else:
            raise HTTPException(status_code=404, detail=f"Crop '{request.crop_name}' not found.")

    if not market_id and request.market_name:
        market = db.query(Market).filter(Market.name.ilike(f"%{request.market_name.strip()}%")).first()
        if market:
            market_id = market.id
        else:
            raise HTTPException(status_code=404, detail=f"Market '{request.market_name}' not found.")

    if not crop_id or not market_id:
        raise HTTPException(
            status_code=400,
            detail="Must specify either crop_id & market_id or crop_name & market_name.",
        )

    trainer = PriceModelTrainer(db)
    try:
        return trainer.train_and_evaluate(
            crop_id=crop_id,
            market_id=market_id,
            variety=request.variety,
            horizon_days=request.horizon_days,
            model_type=request.model_type,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Model training pipeline failed: {str(e)}",
        )
