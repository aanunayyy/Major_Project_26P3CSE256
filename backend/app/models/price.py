from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, Float, Date, DateTime, ForeignKey, Index, UniqueConstraint
from sqlalchemy.orm import relationship

from app.database.session import Base


class PriceRecord(Base):
    __tablename__ = "price_records"

    id = Column(Integer, primary_key=True, index=True)
    crop_id = Column(Integer, ForeignKey("crops.id", ondelete="CASCADE"), nullable=False, index=True)
    market_id = Column(Integer, ForeignKey("markets.id", ondelete="CASCADE"), nullable=False, index=True)
    observation_date = Column(Date, nullable=False, index=True)
    min_price = Column(Float, nullable=False)
    max_price = Column(Float, nullable=False)
    modal_price = Column(Float, nullable=False)
    variety = Column(String(100), default="Standard", nullable=True)
    grade = Column(String(50), default="FAQ", nullable=True)
    arrival_qty_tonnes = Column(Float, nullable=True)
    price_unit = Column(String(30), default="INR/Quintal", nullable=False)
    source = Column(String(100), default="Agmarknet", nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    # Relationships
    crop = relationship("Crop", back_populates="prices")
    market = relationship("Market", back_populates="prices")

    __table_args__ = (
        Index("ix_price_crop_market_date", "crop_id", "market_id", "observation_date"),
        UniqueConstraint("crop_id", "market_id", "observation_date", "variety", name="uq_price_crop_market_date_variety"),
    )

    def __repr__(self) -> str:
        return f"<PriceRecord(id={self.id}, crop_id={self.crop_id}, market_id={self.market_id}, modal={self.modal_price}, date={self.observation_date})>"
