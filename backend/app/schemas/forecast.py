from datetime import date, datetime
from typing import Optional, List
from pydantic import BaseModel, ConfigDict


class PriceForecastBase(BaseModel):
    crop_id: int
    market_id: int
    forecast_date: date
    predicted_modal_price: float
    confidence_lower: Optional[float] = None
    confidence_upper: Optional[float] = None
    model_version: str
    model_name: str


class PriceForecastResponse(PriceForecastBase):
    id: int
    generated_at: datetime
    crop_name: Optional[str] = None
    market_name: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class ForecastBatchResponse(BaseModel):
    crop_id: int
    crop_name: str
    market_id: int
    market_name: str
    model_name: str
    model_version: str
    generated_at: datetime
    horizon_days: int
    forecasts: List[PriceForecastResponse]
