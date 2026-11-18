from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, Float, Date, DateTime, ForeignKey, Index
from sqlalchemy.orm import relationship

from app.database.session import Base


class PriceForecast(Base):
    """
    Stores ML price predictions.
    Forecast date, generation date, model metadata and predicted price are kept
    conceptually separate from actual observed market prices.
    """
    __tablename__ = "price_forecasts"

    id = Column(Integer, primary_key=True, index=True)
    crop_id = Column(Integer, ForeignKey("crops.id", ondelete="CASCADE"), nullable=False, index=True)
    market_id = Column(Integer, ForeignKey("markets.id", ondelete="CASCADE"), nullable=False, index=True)
    forecast_date = Column(Date, nullable=False, index=True)
    predicted_modal_price = Column(Float, nullable=False)
    confidence_lower = Column(Float, nullable=True)
    confidence_upper = Column(Float, nullable=True)
    model_version = Column(String(50), nullable=False)
    model_name = Column(String(100), nullable=False)
    generated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    # Relationships
    crop = relationship("Crop", back_populates="forecasts")
    market = relationship("Market", back_populates="forecasts")

    __table_args__ = (
        Index("ix_forecast_crop_market_date", "crop_id", "market_id", "forecast_date"),
    )

    def __repr__(self) -> str:
        return f"<PriceForecast(id={self.id}, crop_id={self.crop_id}, market_id={self.market_id}, predicted={self.predicted_modal_price}, target_date={self.forecast_date})>"
