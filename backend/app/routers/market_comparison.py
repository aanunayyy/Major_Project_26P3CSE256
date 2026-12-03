from typing import Optional, List
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.schemas.market_comparison import (
    MarketComparisonResponse,
    NetReturnCalculationRequest,
    NetReturnBreakdown,
    MarketRiskMetrics,
    MarketOpportunityItem,
)
from app.services.opportunity_service import MarketOpportunityScoringEngine
from app.services.net_return_service import NetReturnService
from app.services.risk_service import MarketRiskAnalysisService

router = APIRouter(prefix="/markets", tags=["Market Comparison & Net Returns"])


@router.get("/compare", response_model=MarketComparisonResponse)
def compare_mandis_for_crop(
    crop_id: int = Query(..., description="ID of the crop to compare"),
    quantity_quintals: float = Query(10.0, gt=0.0, description="Farmer produce quantity in Quintals"),
    origin_market_id: Optional[int] = Query(None, description="Optional origin APMC mandi ID"),
    origin_latitude: Optional[float] = Query(None, description="Optional origin GPS latitude"),
    origin_longitude: Optional[float] = Query(None, description="Optional origin GPS longitude"),
    cost_per_km: float = Query(3.50, ge=0.5, le=50.0, description="Estimated freight rate per km"),
    manual_distance_km: Optional[float] = Query(None, ge=0.0, description="Manual road distance override"),
    use_forecast: bool = Query(True, description="Whether to incorporate ML forecasts where available"),
    forecast_horizon_days: int = Query(7, ge=1, le=30, description="Forecast horizon in days"),
    db: Session = Depends(get_db),
) -> MarketComparisonResponse:
    """
    Compare multiple mandis for a selected crop.
    Evaluates latest actual prices, ML forecasts, freight transportation expenses,
    net returns, and computes an explainable 0-100 market opportunity score.
    """
    # Defensive parameter sanitation for direct python invocation and http
    dist_val = float(manual_distance_km) if isinstance(manual_distance_km, (int, float)) else None
    rate_val = float(cost_per_km) if isinstance(cost_per_km, (int, float)) else 3.50
    qty_val = float(quantity_quintals) if isinstance(quantity_quintals, (int, float)) else 10.0
    orig_id = int(origin_market_id) if isinstance(origin_market_id, int) else None
    orig_lat = float(origin_latitude) if isinstance(origin_latitude, (int, float)) else None
    orig_lon = float(origin_longitude) if isinstance(origin_longitude, (int, float)) else None
    fc_val = bool(use_forecast) if isinstance(use_forecast, bool) else True
    horizon_val = int(forecast_horizon_days) if isinstance(forecast_horizon_days, int) else 7

    engine = MarketOpportunityScoringEngine(db)
    try:
        return engine.compare_markets(
            crop_id=crop_id,
            quantity_quintals=qty_val,
            origin_market_id=orig_id,
            origin_latitude=orig_lat,
            origin_longitude=orig_lon,
            cost_per_km=rate_val,
            manual_distance_km=dist_val,
            use_forecast=fc_val,
            forecast_horizon_days=horizon_val,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Comparison engine error: {str(e)}")


@router.post("/net-return", response_model=NetReturnBreakdown)
def calculate_single_market_net_return(
    request: NetReturnCalculationRequest,
    db: Session = Depends(get_db),
) -> NetReturnBreakdown:
    """
    Compute itemized net return for a specific crop and market.
    Itemizes gross revenue, road freight, APMC cess, and bag handling charges.
    """
    service = NetReturnService(db)
    try:
        return service.calculate_net_return(request)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Net return service error: {str(e)}")


@router.get("/opportunities", response_model=List[MarketOpportunityItem])
def get_market_opportunities(
    crop_id: int = Query(..., description="ID of the crop"),
    quantity_quintals: float = Query(10.0, gt=0.0),
    origin_market_id: Optional[int] = Query(None),
    cost_per_km: float = Query(3.50, ge=0.5, le=50.0),
    db: Session = Depends(get_db),
) -> List[MarketOpportunityItem]:
    """
    Returns ranked opportunity scores and explanations for a crop across all participating mandis.
    """
    engine = MarketOpportunityScoringEngine(db)
    try:
        res = engine.compare_markets(
            crop_id=crop_id,
            quantity_quintals=quantity_quintals,
            origin_market_id=origin_market_id,
            cost_per_km=cost_per_km,
        )
        return res.recommendations
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.get("/risk", response_model=MarketRiskMetrics)
def get_market_risk(
    crop_id: int = Query(..., description="ID of the crop"),
    market_id: int = Query(..., description="ID of the market"),
    window_days: int = Query(30, ge=10, le=180, description="Observation history window in days"),
    variety: Optional[str] = Query(None, description="Optional crop variety"),
    db: Session = Depends(get_db),
) -> MarketRiskMetrics:
    """
    Evaluate market price volatility, price momentum, and model uncertainty.
    """
    service = MarketRiskAnalysisService(db)
    clean_variety = variety if isinstance(variety, str) else None
    try:
        return service.evaluate_market_risk(
            crop_id=crop_id, market_id=market_id, window_days=window_days, variety=clean_variety
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
