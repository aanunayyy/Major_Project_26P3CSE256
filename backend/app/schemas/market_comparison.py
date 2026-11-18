from datetime import date, datetime
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field


class TransportEstimateRequest(BaseModel):
    origin_market_id: Optional[int] = None
    destination_market_id: int
    origin_latitude: Optional[float] = None
    origin_longitude: Optional[float] = None
    manual_distance_km: Optional[float] = None
    cost_per_km: float = Field(default=3.50, ge=0.5, le=50.0)
    additional_fixed_charges: float = Field(default=0.0, ge=0.0)
    quantity_quintals: float = Field(default=10.0, gt=0.0)


class TransportBreakdown(BaseModel):
    origin_name: str
    destination_name: str
    distance_km: float
    distance_source: str  # "geodesic_with_winding_factor" | "manual_input" | "default_estimate"
    cost_per_km: float
    variable_cost: float
    additional_fixed_charges: float
    total_transport_cost: float
    cost_per_quintal: float
    disclaimer: str


class NetReturnCalculationRequest(BaseModel):
    crop_id: int
    market_id: int
    quantity_quintals: float = Field(default=10.0, gt=0.0)
    unit_price: Optional[float] = Field(default=None, gt=0.0)
    use_forecast: bool = True
    forecast_horizon_days: int = Field(default=7, ge=1, le=30)
    origin_market_id: Optional[int] = None
    manual_distance_km: Optional[float] = None
    cost_per_km: float = Field(default=3.50, ge=0.5, le=50.0)
    additional_transport_charges: float = Field(default=0.0, ge=0.0)
    mandi_cess_percent: float = Field(default=1.5, ge=0.0, le=10.0)  # Standard APMC cess ~1-2%
    handling_charge_per_quintal: float = Field(default=15.0, ge=0.0)  # Loading/unloading per bag/quintal


class NetReturnBreakdown(BaseModel):
    crop_id: int
    crop_name: str
    market_id: int
    market_name: str
    quantity_quintals: float
    price_per_quintal: float
    price_basis: str  # "machine_learning_forecast" | "latest_observed_mandi_price"
    price_date: date
    gross_revenue: float
    transport_cost: float
    mandi_cess_amount: float
    handling_charges: float
    total_deductions: float
    net_return: float
    net_return_per_quintal: float
    currency: str = "INR"
    unit: str = "Quintal"
    explanation: str


class MarketRiskMetrics(BaseModel):
    market_id: int
    market_name: str
    crop_id: int
    crop_name: str
    observation_window_days: int
    observations_count: int
    status: str  # "evaluated" | "insufficient_data"
    coefficient_of_variation_pct: Optional[float] = None
    std_dev_price: Optional[float] = None
    volatility_label: str  # "Lower observed historical volatility" | "Moderate" | "Higher" | "Limited historical data"
    recent_7d_change_pct: Optional[float] = None
    momentum_direction: str  # "Upward" | "Stable" | "Downward" | "Unavailable"
    forecast_rmse: Optional[float] = None
    forecast_uncertainty_label: str
    risk_summary: str
    disclaimer: str
    mean_price: Optional[float] = None
    min_price: Optional[float] = None
    max_price: Optional[float] = None
    risk_level: Optional[str] = None  # "LOW" | "MODERATE" | "HIGH"
    trend_direction: Optional[str] = None  # "UPWARD" | "DOWNWARD" | "STABLE"
    price_change_pct: Optional[float] = None  # alias for recent_7d_change_pct


class AnomalyItem(BaseModel):
    observation_date: date
    modal_price: float
    window_median_price: float
    absolute_deviation: float
    modified_z_score: float
    alert_type: str  # "Statistical Spike" | "Statistical Dip"
    severity: str  # "Moderate" | "Severe"
    explanation: str
    actual_modal_price: Optional[float] = None
    rolling_median: Optional[float] = None
    anomaly_type: Optional[str] = None  # "SPIKE" | "DROP"


class AnomalyAnalysisResponse(BaseModel):
    crop_id: int
    crop_name: str
    market_id: int
    market_name: str
    total_records_analyzed: int
    anomalies_detected_count: int
    total_anomalies_detected: Optional[int] = None
    status: str  # "analyzed" | "insufficient_baseline"
    anomalies: List[AnomalyItem]
    methodology: str


class MarketOpportunityItem(BaseModel):
    rank: int
    market_id: int
    market_name: str
    state: str
    district: str
    crop_id: int
    crop_name: str
    latest_actual_price: float
    latest_actual_date: date
    forecast_price: Optional[float] = None
    forecast_date: Optional[date] = None
    forecast_available: bool
    distance_km: float
    distance_source: str
    estimated_transport_cost: float
    transport_cost_per_quintal: float
    gross_revenue: float
    estimated_net_return: float
    net_return_per_quintal: float
    opportunity_score: float  # 0 to 100
    opportunity_status: str  # "calculated" | "insufficient_data"
    opportunity_grade: str  # "High Opportunity" | "Moderate Opportunity" | "Low Opportunity"
    volatility_label: str
    is_best_net_return: bool = False
    is_highest_price: bool = False
    is_lowest_transport: bool = False
    score_breakdown: Dict[str, float]
    recommendation_note: str


class MarketComparisonResponse(BaseModel):
    crop_id: int
    crop_name: str
    quantity_quintals: float
    origin_mandi: Optional[str] = None
    cost_per_km: float
    compared_markets_count: int
    generated_at: datetime
    best_market_by_net_return: Optional[str] = None
    best_market_by_price: Optional[str] = None
    lowest_transport_market: Optional[str] = None
    recommendations: List[MarketOpportunityItem]
    executive_summary: str
    caveat: str
