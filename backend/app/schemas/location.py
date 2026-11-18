from typing import Optional
from pydantic import BaseModel, Field


class ApproximateLocationResponse(BaseModel):
    city: Optional[str] = Field(None, description="Approximate city or municipality")
    region: Optional[str] = Field(None, description="State or administrative region")
    country: Optional[str] = Field(None, description="Country name")
    country_code: Optional[str] = Field(None, description="ISO country code")
    latitude: Optional[float] = Field(None, description="Approximate centroid latitude")
    longitude: Optional[float] = Field(None, description="Approximate centroid longitude")
    approximate: bool = Field(True, description="Denotes IP-derived regional approximation")
    source: str = Field("none", description="Source provider identifier")
    status: str = Field("unavailable", description="Status indicator: 'success' or 'unavailable'")
    message: Optional[str] = Field(None, description="Status context or user explanation")
