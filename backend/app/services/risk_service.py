import logging
from typing import Optional
import numpy as np
import pandas as pd
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.crop import Crop
from app.models.market import Market
from app.models.price import PriceRecord
from app.models.model_metric import ModelMetric
from app.schemas.market_comparison import MarketRiskMetrics

logger = logging.getLogger(__name__)


class MarketRiskAnalysisService:
    """
    Evaluates historical price dispersion, short-term momentum, and model uncertainty.
    Does not manufacture risk probabilities or make financial safety claims.
    """

    def __init__(self, db: Session):
        self.db = db

    def evaluate_market_risk(
        self,
        crop_id: int,
        market_id: int,
        window_days: int = 30,
        variety: Optional[str] = None,
    ) -> MarketRiskMetrics:
        crop = self.db.query(Crop).filter(Crop.id == crop_id).first()
        market = self.db.query(Market).filter(Market.id == market_id).first()

        if not crop:
            raise ValueError(f"Crop #{crop_id} not found.")
        if not market:
            raise ValueError(f"Market #{market_id} not found.")

        clean_variety = variety.strip() if isinstance(variety, str) and variety.strip() and variety.strip().lower() != "all" else None

        # Query chronological daily prices; if a variety is specified, isolate to that variety.
        # Otherwise aggregate same-day observations by date so coexisting varieties do not create artificial zig-zag variance.
        daily_query = self.db.query(
            PriceRecord.observation_date,
            func.avg(PriceRecord.modal_price).label("avg_modal"),
        ).filter(PriceRecord.crop_id == crop_id, PriceRecord.market_id == market_id)

        if clean_variety:
            daily_query = daily_query.filter(PriceRecord.variety.ilike(clean_variety))

        records = (
            daily_query.group_by(PriceRecord.observation_date)
            .order_by(PriceRecord.observation_date.desc())
            .limit(window_days)
            .all()
        )

        disclaimer = (
            "Historical volatility quantifies past price dispersion across recorded mandi transactions. "
            "It does not represent a probability of financial loss, downside risk, or a guarantee of market safety."
        )

        # If insufficient records (< 10 observations)
        if len(records) < 10:
            return MarketRiskMetrics(
                market_id=market.id,
                market_name=market.name,
                crop_id=crop.id,
                crop_name=crop.name,
                observation_window_days=window_days,
                observations_count=len(records),
                status="insufficient_data",
                coefficient_of_variation_pct=None,
                std_dev_price=None,
                volatility_label="Limited historical data",
                recent_7d_change_pct=None,
                momentum_direction="Unavailable",
                forecast_rmse=None,
                forecast_uncertainty_label="Forecast uncertainty unavailable",
                risk_summary=f"Only {len(records)} price observations recorded. Minimum 10 observations required to calculate defensible volatility metrics.",
                disclaimer=disclaimer,
                mean_price=None,
                min_price=None,
                max_price=None,
                risk_level="LOW",
                trend_direction="STABLE",
                price_change_pct=None,
            )

        # Reverse to chronological order (oldest to newest)
        records = sorted(records, key=lambda x: x[0])
        prices = np.array([float(r[1]) for r in records], dtype=float)

        mean_price = float(np.mean(prices))
        std_price = float(np.std(prices))
        cv_pct = round((std_price / max(1.0, mean_price)) * 100.0, 2)

        # Classify Volatility Label
        if cv_pct < 2.5:
            vol_label = "Lower observed historical volatility"
            risk_lvl = "LOW"
        elif cv_pct <= 6.0:
            vol_label = "Moderate observed historical volatility"
            risk_lvl = "MODERATE"
        else:
            vol_label = "Higher observed historical volatility"
            risk_lvl = "HIGH"

        # Recent 7-observation momentum
        if len(prices) >= 7 and prices[-7] > 0:
            change_7d = round(((prices[-1] - prices[-7]) / prices[-7]) * 100.0, 2)
            if change_7d > 1.0:
                momentum = "Upward"
                t_dir = "UPWARD"
            elif change_7d < -1.0:
                momentum = "Downward"
                t_dir = "DOWNWARD"
            else:
                momentum = "Stable"
                t_dir = "STABLE"
        else:
            change_7d = None
            momentum = "Stable"
            t_dir = "STABLE"

        # Check for model uncertainty from ModelMetric table
        metric = (
            self.db.query(ModelMetric)
            .filter(ModelMetric.crop_id == crop_id, ModelMetric.market_id == market_id)
            .order_by(ModelMetric.trained_at.desc())
            .first()
        )

        rmse_val = round(metric.rmse, 2) if metric else None
        if rmse_val is not None:
            uncertainty_label = f"Measured holdout error: RMSE ±₹{rmse_val:.2f}/Quintal (MAPE: {metric.mape:.2f}%)"
        else:
            uncertainty_label = "Holdout model evaluation not registered for this series"

        change_str = f"{change_7d:+.2f}%" if change_7d is not None else "N/A"
        summary = (
            f"Over the last {len(records)} observations, modal price averaged ₹{mean_price:.2f}/Qtl "
            f"with a standard deviation of ₹{std_price:.2f}/Qtl (CV: {cv_pct}%). "
            f"7-day price momentum is {momentum.lower()} ({change_str})."
        )

        min_p = round(float(np.min(prices)), 2)
        max_p = round(float(np.max(prices)), 2)

        return MarketRiskMetrics(
            market_id=market.id,
            market_name=market.name,
            crop_id=crop.id,
            crop_name=crop.name,
            observation_window_days=window_days,
            observations_count=len(records),
            status="evaluated",
            coefficient_of_variation_pct=cv_pct,
            std_dev_price=round(std_price, 2),
            volatility_label=vol_label,
            recent_7d_change_pct=change_7d,
            momentum_direction=momentum,
            forecast_rmse=rmse_val,
            forecast_uncertainty_label=uncertainty_label,
            risk_summary=summary,
            disclaimer=disclaimer,
            mean_price=round(mean_price, 2),
            min_price=min_p,
            max_price=max_p,
            risk_level=risk_lvl,
            trend_direction=t_dir,
            price_change_pct=change_7d,
        )
