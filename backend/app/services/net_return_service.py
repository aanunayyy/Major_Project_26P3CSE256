import logging
from datetime import date
from typing import Optional
from sqlalchemy.orm import Session

from app.models.crop import Crop
from app.models.market import Market
from app.models.price import PriceRecord
from app.schemas.market_comparison import NetReturnBreakdown, NetReturnCalculationRequest
from app.services.transport_service import TransportationCostService
from app.services.forecast_service import MandiPriceForecastingService

logger = logging.getLogger(__name__)


class NetReturnService:
    """
    Calculates gross revenue, itemized deductions, and expected net farmer returns.
    Maintains rigorous separation between actual observed prices and machine learning forecasts.
    """

    def __init__(self, db: Session):
        self.db = db
        self.transport_service = TransportationCostService(db)
        self.forecast_service = MandiPriceForecastingService(db)

    def calculate_net_return(self, req: NetReturnCalculationRequest) -> NetReturnBreakdown:
        crop = self.db.query(Crop).filter(Crop.id == req.crop_id).first()
        market = self.db.query(Market).filter(Market.id == req.market_id).first()

        if not crop:
            raise ValueError(f"Crop #{req.crop_id} not found.")
        if not market:
            raise ValueError(f"Market #{req.market_id} not found.")

        # Determine selling price
        price_per_qtl: float
        price_basis: str
        price_date: date

        if req.unit_price is not None and req.unit_price > 0:
            price_per_qtl = float(req.unit_price)
            price_basis = "user_supplied_unit_price"
            price_date = date.today()
        elif req.use_forecast:
            # Attempt to use ML forecast
            try:
                forecast_res = self.forecast_service.generate_forecast(
                    crop_id=req.crop_id,
                    market_id=req.market_id,
                    horizon_days=req.forecast_horizon_days,
                    persist_to_db=False,
                )
                target_fc = forecast_res.forecasts[-1]
                price_per_qtl = target_fc.predicted_modal_price
                price_basis = f"machine_learning_forecast ({forecast_res.model_name} {target_fc.model_version})"
                price_date = target_fc.forecast_date
            except Exception as e:
                logger.info("Forecast unavailable, falling back to latest observed price: %s", e)
                # Fallback to latest actual observed record
                latest_p = (
                    self.db.query(PriceRecord)
                    .filter(PriceRecord.crop_id == req.crop_id, PriceRecord.market_id == req.market_id)
                    .order_by(PriceRecord.observation_date.desc())
                    .first()
                )
                if not latest_p:
                    raise ValueError(f"No price records or forecast models exist for {crop.name} at {market.name}.")
                price_per_qtl = latest_p.modal_price
                price_basis = "latest_observed_mandi_price (Historical Baseline)"
                price_date = latest_p.observation_date
        else:
            latest_p = (
                self.db.query(PriceRecord)
                .filter(PriceRecord.crop_id == req.crop_id, PriceRecord.market_id == req.market_id)
                .order_by(PriceRecord.observation_date.desc())
                .first()
            )
            if not latest_p:
                raise ValueError(f"No price records found for {crop.name} at {market.name}.")
            price_per_qtl = latest_p.modal_price
            price_basis = "latest_observed_mandi_price (Historical)"
            price_date = latest_p.observation_date

        # Gross revenue
        gross_revenue = round(price_per_qtl * req.quantity_quintals, 2)

        # Transport cost breakdown
        transport_info = self.transport_service.calculate_transport_cost(
            dest_market_id=req.market_id,
            origin_market_id=req.origin_market_id,
            manual_distance_km=req.manual_distance_km,
            cost_per_km=req.cost_per_km,
            additional_fixed_charges=req.additional_transport_charges,
            quantity_quintals=req.quantity_quintals,
        )
        total_transport = transport_info.total_transport_cost

        # Mandi User Fee / APMC cess (applied to gross transaction value)
        mandi_cess = round((gross_revenue * req.mandi_cess_percent) / 100.0, 2)

        # Handling charges (loading/unloading per quintal)
        handling = round(req.handling_charge_per_quintal * req.quantity_quintals, 2)

        total_deductions = round(total_transport + mandi_cess + handling, 2)
        net_return = round(gross_revenue - total_deductions, 2)
        net_return_per_qtl = round(net_return / max(1.0, req.quantity_quintals), 2)

        explanation = (
            f"Selling {req.quantity_quintals} Quintals of {crop.name} at {market.name} "
            f"at ₹{price_per_qtl:.2f}/Qtl yields ₹{gross_revenue:,.2f} gross revenue. "
            f"After transport (₹{total_transport:,.2f}), APMC cess (₹{mandi_cess:,.2f}), and "
            f"handling (₹{handling:,.2f}), the estimated net realized return is ₹{net_return:,.2f} "
            f"(₹{net_return_per_qtl:.2f}/Qtl)."
        )

        return NetReturnBreakdown(
            crop_id=crop.id,
            crop_name=crop.name,
            market_id=market.id,
            market_name=market.name,
            quantity_quintals=req.quantity_quintals,
            price_per_quintal=price_per_qtl,
            price_basis=price_basis,
            price_date=price_date,
            gross_revenue=gross_revenue,
            transport_cost=total_transport,
            mandi_cess_amount=mandi_cess,
            handling_charges=handling,
            total_deductions=total_deductions,
            net_return=net_return,
            net_return_per_quintal=net_return_per_qtl,
            currency="INR",
            unit="Quintal",
            explanation=explanation,
        )
