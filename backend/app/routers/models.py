from typing import List, Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models.model_metric import ModelMetric
from app.schemas.model_metric import ModelMetricResponse

router = APIRouter(prefix="/models", tags=["Models"])


@router.get("/metrics", response_model=List[ModelMetricResponse])
def get_model_metrics(
    crop_id: Optional[int] = Query(None, description="Filter metrics by crop ID"),
    market_id: Optional[int] = Query(None, description="Filter metrics by market ID"),
    limit: int = Query(100, ge=1, le=200),
    db: Session = Depends(get_db),
) -> List[ModelMetricResponse]:
    """
    Retrieve evaluation metrics for trained price forecasting models.
    Includes test MAE, RMSE, MAPE, baseline benchmarks, and R² scores.
    """
    query = db.query(ModelMetric)
    if crop_id:
        query = query.filter(ModelMetric.crop_id == crop_id)
    if market_id:
        query = query.filter(ModelMetric.market_id == market_id)

    clean_limit = limit if isinstance(limit, int) else 100
    return query.order_by(ModelMetric.trained_at.desc()).limit(clean_limit).all()
