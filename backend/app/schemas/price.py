from datetime import date, datetime
from typing import Optional, List
from pydantic import BaseModel, ConfigDict


class PriceRecordBase(BaseModel):
    crop_id: int
    market_id: int
    observation_date: date
    min_price: float
    max_price: float
    modal_price: float
    variety: Optional[str] = "Standard"
    grade: Optional[str] = "FAQ"
    arrival_qty_tonnes: Optional[float] = None
    price_unit: str = "INR/Quintal"
    source: Optional[str] = "Agmarknet"


class PriceRecordCreate(PriceRecordBase):
    pass


class PriceRecordResponse(PriceRecordBase):
    id: int
    created_at: datetime
    crop_name: Optional[str] = None
    market_name: Optional[str] = None
    market_state: Optional[str] = None
    market_district: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class PriceTrendPoint(BaseModel):
    date: date
    modal_price: float
    min_price: float
    max_price: float
    arrival_qty_tonnes: Optional[float] = None
    crop_name: Optional[str] = None
    market_name: Optional[str] = None
    records_count: int = 1


class PriceTrendsResponse(BaseModel):
    crop_id: Optional[int] = None
    crop_name: Optional[str] = None
    market_id: Optional[int] = None
    market_name: Optional[str] = None
    unit: str = "INR/Quintal"
    total_data_points: int
    arrivals_data_points: int = 0
    has_arrival_data: bool = False
    trends: List[PriceTrendPoint]
