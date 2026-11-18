from datetime import datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict


class ModelMetricResponse(BaseModel):
    id: int
    model_name: str
    model_version: str
    crop_name: str
    market_name: str
    crop_id: Optional[int] = None
    market_id: Optional[int] = None
    horizon_days: int
    train_samples: int
    test_samples: int
    mae: float
    rmse: float
    mape: float
    baseline_mae: float
    baseline_rmse: float
    baseline_mape: float
    r2_score: float
    features_used: Optional[str] = None
    trained_at: datetime

    model_config = ConfigDict(from_attributes=True)
