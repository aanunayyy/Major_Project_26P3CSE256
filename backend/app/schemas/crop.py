from datetime import datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict


class CropBase(BaseModel):
    name: str
    hindi_name: Optional[str] = None
    category: Optional[str] = None
    standard_unit: str = "Quintal"


class CropCreate(CropBase):
    pass


class CropResponse(CropBase):
    id: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
