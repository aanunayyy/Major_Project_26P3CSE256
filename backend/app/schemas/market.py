from datetime import datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict


class MarketBase(BaseModel):
    name: str
    state: str
    district: str
    latitude: Optional[float] = None
    longitude: Optional[float] = None


class MarketCreate(MarketBase):
    pass


class MarketResponse(MarketBase):
    id: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
