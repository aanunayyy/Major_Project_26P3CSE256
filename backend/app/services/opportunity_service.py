import logging
from datetime import datetime, date, timezone
from typing import List, Optional, Dict, Any
from sqlalchemy.orm import Session

from app.models.crop import Crop
from app.models.market import Market
from app.models.price import PriceRecord
from app.schemas.market_comparison import (
    MarketComparisonResponse,
    MarketOpportunityItem,
    NetReturnCalculationRequest,
)
from app.services.transport_service import TransportationCostService
from app.services.net_return_service import NetReturnService
from app.services.risk_service import MarketRiskAnalysisService
from app.services.forecast_service import MandiPriceForecastingService

logger = logging.getLogger(__name__)


class MarketOpportunityScoringEngine:
    """
    Core decision-support engine.
    Compares multiple mandis for a commodity, evaluates transportation costs,
    expected net returns, and computes an explainable 0–100 opportunity score.
    """

    def __init__(self, db: Session):
        self.db = db
        self.transport_service = TransportationCostService(db)
        self.net_return_service = NetReturnService(db)
        self.risk_service = MarketRiskAnalysisService(db)
        self.forecast_service = MandiPriceForecastingService(db)

    def compare_markets(
        self,
        crop_id: int,
        quantity_quintals: float = 10.0,
        origin_market_id: Optional[int] = None,
        origin_latitude: Optional[float] = None,
        origin_longitude: Optional[float] = None,
        cost_per_km: float = 3.50,
        manual_distance_km: Optional[float] = None,
        use_forecast: bool = True,
        forecast_horizon_days: int = 7,
    ) -> MarketComparisonResponse:
        crop = self.db.query(Crop).filter(Crop.id == crop_id).first()
        if not crop:
            raise ValueError(f"Crop with ID {crop_id} not found.")

        # Find all mandis that have price observations for this crop
        market_ids_with_prices = [
            r[0]
            for r in self.db.query(PriceRecord.market_id)
            .filter(PriceRecord.crop_id == crop_id)
            .distinct()
            .all()
        ]

        if not market_ids_with_prices:
            return MarketComparisonResponse(
                crop_id=crop.id,
                crop_name=crop.name,
                quantity_quintals=quantity_quintals,
                origin_mandi=None,
                cost_per_km=cost_per_km,
                compared_markets_count=0,
                generated_at=datetime.now(timezone.utc),
                best_market_by_net_return=None,
                best_market_by_price=None,
                recommendations=[],
                executive_summary=f"No price records found for {crop.name} in any registered mandis.",
                caveat="Market comparison requires historical or current mandi transaction records.",
            )

        candidate_markets = self.db.query(Market).filter(Market.id.in_(market_ids_with_prices)).all()

        origin_market = None
        origin_name = "Farmer Location"
        if origin_market_id:
            origin_market = self.db.query(Market).filter(Market.id == origin_market_id).first()
            if origin_market:
                origin_name = f"{origin_market.name} ({origin_market.state})"

        # 1. First pass: Collect price, net returns, transport, and risk for all candidate markets
        market_data: List[Dict[str, Any]] = []

        for mkt in candidate_markets:
            # Latest observed record
            latest_price_rec = (
                self.db.query(PriceRecord)
                .filter(PriceRecord.crop_id == crop.id, PriceRecord.market_id == mkt.id)
                .order_by(PriceRecord.observation_date.desc())
                .first()
            )
            if not latest_price_rec:
                continue

            # Transport estimate
            transport_res = self.transport_service.calculate_transport_cost(
                dest_market_id=mkt.id,
                origin_market_id=origin_market_id,
                origin_lat=origin_latitude,
                origin_lon=origin_longitude,
                manual_distance_km=manual_distance_km,
                cost_per_km=cost_per_km,
                quantity_quintals=quantity_quintals,
            )

            # Net return calculation
            net_req = NetReturnCalculationRequest(
                crop_id=crop.id,
                market_id=mkt.id,
                quantity_quintals=quantity_quintals,
                use_forecast=use_forecast,
                forecast_horizon_days=forecast_horizon_days,
                origin_market_id=origin_market_id,
                manual_distance_km=manual_distance_km,
                cost_per_km=cost_per_km,
            )
            net_res = self.net_return_service.calculate_net_return(net_req)

            # Check if forecast is available
            forecast_price = None
            forecast_date = None
            forecast_avail = False
            try:
                is_supported, _, _ = self.forecast_service.is_series_supported(crop, mkt)
                if is_supported:
                    fc = self.forecast_service.generate_forecast(crop.id, mkt.id, horizon_days=forecast_horizon_days, persist_to_db=False)
                    if fc.forecasts:
                        forecast_price = fc.forecasts[-1].predicted_modal_price
                        forecast_date = fc.forecasts[-1].forecast_date
                        forecast_avail = True
            except Exception as e:
                logger.debug("Forecast unavailable for %s at %s: %s", crop.name, mkt.name, e)

            # Risk evaluation
            risk_res = self.risk_service.evaluate_market_risk(crop.id, mkt.id, window_days=30)

            market_data.append({
                "market": mkt,
                "latest_price": latest_price_rec.modal_price,
                "latest_date": latest_price_rec.observation_date,
                "forecast_price": forecast_price,
                "forecast_date": forecast_date,
                "forecast_avail": forecast_avail,
                "distance_km": transport_res.distance_km,
                "distance_source": transport_res.distance_source,
                "transport_cost": transport_res.total_transport_cost,
                "transport_cost_per_qtl": transport_res.cost_per_quintal,
                "gross_revenue": net_res.gross_revenue,
                "net_return": net_res.net_return,
                "net_return_per_qtl": net_res.net_return_per_quintal,
                "risk": risk_res,
            })

        if not market_data:
            raise ValueError("No comparable mandi data found.")

        # 2. Second pass: Calculate relative opportunity scores (0 to 100)
        net_returns = [item["net_return_per_qtl"] for item in market_data]
        max_net = max(net_returns)
        min_net = min(net_returns)
        net_range = max(1.0, max_net - min_net)

        scored_items: List[MarketOpportunityItem] = []

        for item in market_data:
            mkt = item["market"]
            risk = item["risk"]

            # Component 1: Net Return Relative Score (60 points max)
            net_score = 60.0 * ((item["net_return_per_qtl"] - min_net) / net_range)
            net_score = round(max(0.0, min(60.0, net_score)), 1)

            # Component 2: Stability & Risk Score (20 points max)
            if risk.status == "evaluated":
                cv = risk.coefficient_of_variation_pct or 5.0
                if cv < 2.5:
                    stability_score = 20.0
                elif cv <= 6.0:
                    stability_score = 14.0
                else:
                    stability_score = 8.0
            else:
                stability_score = 10.0  # Neutral for limited data

            # Component 3: Data Quality & Forecast Availability (20 points max)
            # Forecast presence: 12 pts
            # Observation freshness: 8 pts
            quality_score = 0.0
            if item["forecast_avail"]:
                quality_score += 12.0
            else:
                quality_score += 4.0

            # Freshness
            days_old = (date.today() - item["latest_date"]).days if hasattr(item["latest_date"], "days") else 5
            if days_old <= 3:
                quality_score += 8.0
            elif days_old <= 14:
                quality_score += 5.0
            else:
                quality_score += 2.0

            total_score = round(net_score + stability_score + quality_score, 1)

            if total_score >= 75.0:
                grade = "High Opportunity"
            elif total_score >= 50.0:
                grade = "Moderate Opportunity"
            else:
                grade = "Low Opportunity"

            # Dynamic Recommendation Note
            diff_from_best = max_net - item["net_return_per_qtl"]
            if diff_from_best == 0:
                note = (
                    f"Top opportunity for {quantity_quintals} Qtl: Maximizes estimated net return "
                    f"at ₹{item['net_return']:,.2f} (₹{item['net_return_per_qtl']:.2f}/Qtl) "
                    f"even after ₹{item['transport_cost']:,.2f} transport expense."
                )
            elif item["transport_cost"] > (diff_from_best * quantity_quintals):
                note = (
                    f"Higher transport burden (₹{item['transport_cost']:,.2f} for {item['distance_km']} km) "
                    f"reduces net realized return by ₹{diff_from_best:.2f}/Qtl compared to the top option."
                )
            else:
                note = (
                    f"Estimated net return is ₹{diff_from_best:.2f}/Qtl below top market. "
                    f"{risk.volatility_label.capitalize()}."
                )

            scored_items.append(
                MarketOpportunityItem(
                    rank=0,  # updated after sort
                    market_id=mkt.id,
                    market_name=mkt.name,
                    state=mkt.state,
                    district=mkt.district,
                    crop_id=crop.id,
                    crop_name=crop.name,
                    latest_actual_price=item["latest_price"],
                    latest_actual_date=item["latest_date"],
                    forecast_price=item["forecast_price"],
                    forecast_date=item["forecast_date"],
                    forecast_available=item["forecast_avail"],
                    distance_km=item["distance_km"],
                    distance_source=item["distance_source"],
                    estimated_transport_cost=item["transport_cost"],
                    transport_cost_per_quintal=item["transport_cost_per_qtl"],
                    gross_revenue=item["gross_revenue"],
                    estimated_net_return=item["net_return"],
                    net_return_per_quintal=item["net_return_per_qtl"],
                    opportunity_score=total_score,
                    opportunity_status="calculated",
                    opportunity_grade=grade,
                    volatility_label=risk.volatility_label,
                    score_breakdown={
                        "net_return_score_max_60": net_score,
                        "price_stability_score_max_20": stability_score,
                        "data_and_forecast_quality_max_20": quality_score,
                    },
                    recommendation_note=note,
                )
            )

        # 3. Sort primarily by estimated net return descending (with opportunity score as tie-breaker)
        # to ensure the primary recommendation is the most financially suitable mandi
        scored_items.sort(key=lambda x: (x.estimated_net_return, x.opportunity_score), reverse=True)
        for idx, itm in enumerate(scored_items):
            itm.rank = idx + 1

        top_by_net = scored_items[0] if scored_items else None
        top_by_price = max(scored_items, key=lambda x: x.latest_actual_price) if scored_items else None
        lowest_transport = min(scored_items, key=lambda x: x.estimated_transport_cost) if scored_items else None

        for itm in scored_items:
            itm.is_best_net_return = bool(top_by_net and itm.market_id == top_by_net.market_id)
            itm.is_highest_price = bool(top_by_price and itm.market_id == top_by_price.market_id)
            itm.is_lowest_transport = bool(lowest_transport and itm.market_id == lowest_transport.market_id)

        # Executive summary
        exec_summary = (
            f"Compared {len(scored_items)} mandis for selling {quantity_quintals} Quintals of {crop.name}. "
            f"'{top_by_net.market_name}' yields the highest estimated net return of ₹{top_by_net.estimated_net_return:,.2f} "
            f"(₹{top_by_net.net_return_per_quintal:.2f}/Qtl). "
        ) if top_by_net else ""
        if top_by_price and top_by_net and top_by_price.market_id != top_by_net.market_id:
            exec_summary += (
                f"Note: '{top_by_price.market_name}' offers a higher gross price (₹{top_by_price.latest_actual_price:.2f}/Qtl), "
                f"but transportation deductions (₹{top_by_price.estimated_transport_cost:,.2f}) make '{top_by_net.market_name}' "
                f"₹{top_by_net.estimated_net_return - top_by_price.estimated_net_return:,.2f} more profitable."
            )

        caveat = (
            "Opportunity scores and net returns are engineering estimates for decision support. "
            "They depend on user-specified quantities, vehicle transport rates, and historical mandi series. "
            "Actual realized auction prices depend on crop quality, daily arrival volumes, and local buyer bidding."
        )

        return MarketComparisonResponse(
            crop_id=crop.id,
            crop_name=crop.name,
            quantity_quintals=quantity_quintals,
            origin_mandi=origin_name,
            cost_per_km=cost_per_km,
            compared_markets_count=len(scored_items),
            generated_at=datetime.now(timezone.utc),
            best_market_by_net_return=top_by_net.market_name if top_by_net else None,
            best_market_by_price=top_by_price.market_name if top_by_price else None,
            lowest_transport_market=lowest_transport.market_name if lowest_transport else None,
            recommendations=scored_items,
            executive_summary=exec_summary,
            caveat=caveat,
        )
