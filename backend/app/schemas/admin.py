from typing import Optional, List, Dict, Any
from pydantic import BaseModel


class DataImportRequest(BaseModel):
    file_path: Optional[str] = None
    dataset_format: str = "agmarknet"  # "agmarknet", "datagov", "generic"
    source_name: Optional[str] = "Agmarknet/OGD India"


class DataImportSummary(BaseModel):
    source_file: str
    total_rows: int
    accepted_count: int
    rejected_count: int
    skipped_count: int
    duplicate_count: int
    crops_created: int
    markets_created: int
    rejection_reasons: Dict[str, int]
    status: str
    message: str


class ModelTrainRequest(BaseModel):
    crop_name: Optional[str] = None
    market_name: Optional[str] = None
    crop_id: Optional[int] = None
    market_id: Optional[int] = None
    variety: Optional[str] = None
    horizon_days: int = 7
    model_type: str = "hist_gradient_boosting"  # "hist_gradient_boosting", "random_forest"


class ModelTrainResponse(BaseModel):
    model_name: str
    model_version: str
    crop_name: str
    market_name: str
    horizon_days: int
    train_samples: int
    test_samples: int
    mae: float
    rmse: float
    mape: float
    baseline_mae: float
    baseline_rmse: float
    baseline_mape: float
    r2_score: float
    features_used: List[str]
    artifact_path: str
    status: str
    message: str
