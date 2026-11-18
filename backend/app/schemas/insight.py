from datetime import date
from typing import Optional, Dict, Any
from pydantic import BaseModel


class SummaryInsightResponse(BaseModel):
    total_crops: int
    total_markets: int
    total_price_records: int
    earliest_date: Optional[date] = None
    latest_date: Optional[date] = None
    average_modal_price: Optional[float] = None
    min_observed_price: Optional[float] = None
    max_observed_price: Optional[float] = None
    sample_highest_priced: Optional[Dict[str, Any]] = None
    sample_lowest_priced: Optional[Dict[str, Any]] = None
    status: str
    message: str
