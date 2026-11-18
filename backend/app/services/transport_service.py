import math
import logging
from typing import Optional, Tuple
from sqlalchemy.orm import Session

from app.models.market import Market
from app.schemas.market_comparison import TransportBreakdown

logger = logging.getLogger(__name__)

EARTH_RADIUS_KM = 6371.0
ROAD_WINDING_FACTOR = 1.25  # Standard multiplier for Indian road route vs great-circle distance


def calculate_haversine_distance(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculates great-circle distance in kilometers between two GPS coordinates."""
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)

    a = (
        math.sin(delta_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2.0) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    return EARTH_RADIUS_KM * c


class TransportationCostService:
    """
    Modular, transparent transportation cost estimation service.
    Estimates road travel distance and freight expenses without pretending to quote actual carrier rates.
    """

    def __init__(self, db: Session):
        self.db = db

    def estimate_distance(
        self,
        dest_market: Market,
        origin_market: Optional[Market] = None,
        origin_lat: Optional[float] = None,
        origin_lon: Optional[float] = None,
        manual_distance_km: Optional[float] = None,
    ) -> Tuple[float, str]:
        """
        Calculates estimated road distance in km and identifies source.
        Returns: (distance_km, source_description)
        """
        # 1. Manual user override
        if isinstance(manual_distance_km, (int, float)) and manual_distance_km >= 0:
            return float(manual_distance_km), "manual_input"

        # 2. Check if origin and destination are the exact same market
        if origin_market and origin_market.id == dest_market.id:
            return 0.0, "local_same_mandi"

        # 3. Geodesic coordinates between origin and destination
        o_lat = origin_lat if origin_lat is not None else (origin_market.latitude if origin_market else None)
        o_lon = origin_lon if origin_lon is not None else (origin_market.longitude if origin_market else None)

        d_lat = dest_market.latitude
        d_lon = dest_market.longitude

        if o_lat is not None and o_lon is not None and d_lat is not None and d_lon is not None:
            great_circle = calculate_haversine_distance(o_lat, o_lon, d_lat, d_lon)
            # Apply standard road winding multiplier
            estimated_road = round(great_circle * ROAD_WINDING_FACTOR, 1)
            return max(5.0, estimated_road), "geodesic_with_winding_factor"

        # 4. Fallback if coordinates missing: state-level heuristic
        if origin_market and origin_market.state.lower() == dest_market.state.lower():
            return 45.0, "intra_state_heuristic"

        return 120.0, "inter_state_heuristic"

    def calculate_transport_cost(
        self,
        dest_market_id: int,
        origin_market_id: Optional[int] = None,
        origin_lat: Optional[float] = None,
        origin_lon: Optional[float] = None,
        manual_distance_km: Optional[float] = None,
        cost_per_km: float = 3.50,
        additional_fixed_charges: float = 0.0,
        quantity_quintals: float = 10.0,
    ) -> TransportBreakdown:
        """
        Calculates total vehicle freight cost and per-quintal transportation burden.
        """
        dest_market = self.db.query(Market).filter(Market.id == dest_market_id).first()
        if not dest_market:
            raise ValueError(f"Destination Market #{dest_market_id} not found.")

        origin_market = None
        origin_name = "Farmer Location"
        if origin_market_id:
            origin_market = self.db.query(Market).filter(Market.id == origin_market_id).first()
            if origin_market:
                origin_name = f"{origin_market.name} ({origin_market.state})"

        distance_km, source_type = self.estimate_distance(
            dest_market=dest_market,
            origin_market=origin_market,
            origin_lat=origin_lat,
            origin_lon=origin_lon,
            manual_distance_km=manual_distance_km,
        )

        # Vehicle trip variable cost
        variable_cost = round(distance_km * cost_per_km, 2)
        total_cost = round(variable_cost + additional_fixed_charges, 2)
        cost_per_qtl = round(total_cost / max(1.0, quantity_quintals), 2)

        disclaimer = (
            "Transportation cost is an engineering estimate based on route distance "
            "and user-configured rates. Actual vehicle hire quotations may vary with local driver rates."
        )

        return TransportBreakdown(
            origin_name=origin_name,
            destination_name=f"{dest_market.name} ({dest_market.district}, {dest_market.state})",
            distance_km=distance_km,
            distance_source=source_type,
            cost_per_km=cost_per_km,
            variable_cost=variable_cost,
            additional_fixed_charges=additional_fixed_charges,
            total_transport_cost=total_cost,
            cost_per_quintal=cost_per_qtl,
            disclaimer=disclaimer,
        )
