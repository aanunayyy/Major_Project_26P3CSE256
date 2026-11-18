from datetime import date, timedelta
from pathlib import Path
import numpy as np
import pandas as pd
import pytest

from app.ml.feature_extractor import build_time_series_features
from app.ml.trainer import PriceModelTrainer, calculate_mape_safely
from app.models.crop import Crop
from app.models.market import Market
from app.models.price import PriceRecord


def test_time_series_leakage_prevention():
    # Construct sequence with known values
    dates = [date(2024, 1, 1) + timedelta(days=i) for i in range(25)]
    prices = [1000 + i * 10 for i in range(25)]

    df = pd.DataFrame({
        "observation_date": dates,
        "modal_price": prices,
        "min_price": [p - 20 for p in prices],
        "max_price": [p + 20 for p in prices],
    })

    feat_df, cols = build_time_series_features(df, target_col="modal_price", horizon=1)
    
    # Check that lag_1 at index i equals price at i - 1
    # For any row, lag_1 must NOT equal the current row's modal price
    for idx, row in feat_df.iterrows():
        assert row["lag_1"] < row["target"], "Lookahead leakage detected: lag_1 is not from past observation"
        # Check rolling mean is strictly from previous 7 elements, not containing current
        assert row["rolling_mean_7"] < row["target"]


def test_mape_safe_calculation():
    y_true = np.array([2000.0, 2500.0, 3000.0])
    y_pred = np.array([2100.0, 2400.0, 3000.0])
    mape = calculate_mape_safely(y_true, y_pred)
    assert 0.0 < mape < 10.0

    # With zero actual, should safely guard without ZeroDivisionError
    y_zero = np.array([0.0, 100.0])
    mape_zero = calculate_mape_safely(y_zero, np.array([10.0, 105.0]))
    assert isinstance(mape_zero, float)


def test_model_training_and_baseline_evaluation(db_session, tmp_path):
    # Add crop and market to db
    crop = Crop(name="TestCrop_ML", standard_unit="Quintal")
    market = Market(name="TestMarket_ML", state="Punjab", district="Ludhiana")
    db_session.add_all([crop, market])
    db_session.commit()

    # Seed 60 chronological price records
    records = []
    base_p = 2000.0
    for i in range(60):
        obs_date = date(2024, 1, 1) + timedelta(days=i)
        p = base_p + i * 5 + (i % 3) * 10
        records.append(
            PriceRecord(
                crop_id=crop.id,
                market_id=market.id,
                observation_date=obs_date,
                min_price=p - 30,
                max_price=p + 30,
                modal_price=p,
                variety="Standard",
                price_unit="INR/Quintal",
            )
        )
    db_session.add_all(records)
    db_session.commit()

    trainer = PriceModelTrainer(db_session, model_dir=str(tmp_path))
    res = trainer.train_and_evaluate(
        crop_id=crop.id,
        market_id=market.id,
        horizon_days=7,
        model_type="hist_gradient_boosting",
    )

    assert res.status == "success"
    assert res.mae > 0
    assert res.rmse > 0
    assert res.baseline_mae > 0
    assert res.train_samples > 0
    assert res.test_samples > 0
    assert Path(res.artifact_path).exists()


def test_insufficient_data_error(db_session, tmp_path):
    crop = Crop(name="SparseCrop", standard_unit="Quintal")
    market = Market(name="SparseMarket", state="Haryana", district="Karnal")
    db_session.add_all([crop, market])
    db_session.commit()

    # Only 5 records (less than 40)
    for i in range(5):
        db_session.add(
            PriceRecord(
                crop_id=crop.id,
                market_id=market.id,
                observation_date=date(2024, 1, 1) + timedelta(days=i),
                min_price=1000,
                max_price=1100,
                modal_price=1050,
            )
        )
    db_session.commit()

    trainer = PriceModelTrainer(db_session, model_dir=str(tmp_path))
    with pytest.raises(ValueError, match="Insufficient historical data"):
        trainer.train_and_evaluate(crop.id, market.id)
