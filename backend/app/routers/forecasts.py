from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.schemas.forecast import ForecastBatchResponse
from app.services.forecast_service import MandiPriceForecastingService

router = APIRouter(prefix="/forecasts", tags=["Forecasts"])


@router.get("", response_model=ForecastBatchResponse)
def get_price_forecast(
    crop_id: int = Query(..., description="ID of the crop commodity"),
    market_id: int = Query(..., description="ID of the APMC mandi"),
    horizon_days: int = Query(7, ge=1, le=30, description="Forecast horizon in days (1-30)"),
    db: Session = Depends(get_db),
) -> ForecastBatchResponse:
    """
    Generate forward modal price forecast for target crop and market.
    Predictions are generated using the trained time-series estimator with
    compound multi-step uncertainty intervals.
    """
    service = MandiPriceForecastingService(db)
    try:
        return service.generate_forecast(
            crop_id=crop_id,
            market_id=market_id,
            horizon_days=horizon_days,
            persist_to_db=True,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Forecasting engine error: {str(e)}")
