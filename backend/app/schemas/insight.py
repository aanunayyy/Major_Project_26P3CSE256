from datetime import date
from typing import Optional, Dict, Any, List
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


class StatePriceAggregate(BaseModel):
    state: str
    avg_price: float
    min_price: float
    max_price: float
    markets_count: int
    records_count: int


class InterMandiSpreadItem(BaseModel):
    crop_id: int
    crop_name: str
    high_market_name: str
    high_market_state: Optional[str] = None
    high_price: float
    high_date: date
    low_market_name: str
    low_market_state: Optional[str] = None
    low_price: float
    low_date: date
    spread: float
    markets_compared: int


class VolatilityAuditItem(BaseModel):
    crop_id: int
    crop_name: str
    market_id: int
    market_name: str
    market_state: Optional[str] = None
    observations_count: int
    volatility_cv_pct: Optional[float] = None
    std_dev_price: Optional[float] = None
    mean_price: Optional[float] = None
    risk_level: str
    anomalies_count: int = 0
    anomaly_status: str
    status: str


class AnalystDashboardResponse(BaseModel):
    active_crops_count: int
    active_markets_count: int
    active_states_count: int
    categories_count: int
    total_price_records: int
    average_modal_price: Optional[float] = None
    state_aggregates: List[StatePriceAggregate]
    inter_mandi_spreads: List[InterMandiSpreadItem]
    volatility_audit: List[VolatilityAuditItem]
    status: str
    message: str
