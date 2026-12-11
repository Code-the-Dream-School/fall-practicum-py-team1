import json
from datetime import datetime, timedelta, timezone
from unittest.mock import Mock

import numpy as np
import pandas as pd
import pytest

from model.src.io import load_all_gold, load_model_with_metadata, load_some_gold
from model.src.predict import _get_timeframes, _next_hour, fetch_or_predict, predict
from model.src.preprocess import (
    add_lagged_data,
    add_periodicity,
    basic_encoding,
    get_time_info,
)
from model.src.train import baseline_model, save_model_with_metadata


def test_basic_encoding_maps_time_categories():
    df = pd.DataFrame({
        "time_of_day": ["Morning", "Night"],
        "day_of_week": ["Monday", "Sunday"],
    })

    encoded = basic_encoding(df)

    assert encoded["time_of_day"].tolist() == [0, 3]
    assert encoded["day_of_week"].tolist() == [1, 0]


def test_get_time_info_extracts_components_and_removes_duplicates():
    df = pd.DataFrame({
        "city": ["Fremont", "Fremont", "Fremont"],
        "timestamp": [
            "2026-01-01 09:30:00",
            "2026-01-01 10:30:00",
            "2026-01-01 10:30:00",
        ],
    })

    result = get_time_info(df)

    assert result.shape[0] == 2
    assert result["hour"].tolist() == [9, 10]
    assert result["day"].tolist() == [1, 1]
    assert result["month"].tolist() == [1, 1]
    assert "timestamp" in result


def test_get_time_info_returns_copy_when_already_processed():
    df = pd.DataFrame({"city": ["Fremont"], "hour": [9]})

    result = get_time_info(df)

    assert result is not df
    assert result.equals(df)


def test_add_periodicity_adds_sine_and_cosine_columns():
    df = pd.DataFrame({
        "time_of_day": [0],
        "day_of_week": [0],
        "hour": [0],
        "day": [1],
        "month": [1],
    })

    result = add_periodicity(df)

    for column in (
        "time_of_day_sin", "time_of_day_cos",
        "day_of_week_sin", "day_of_week_cos",
        "hour_sin", "hour_cos", "day_sin", "day_cos",
        "month_sin", "month_cos",
    ):
        assert column in result
    assert result["time_of_day_sin"].iloc[0] == pytest.approx(0.0)
    assert result["time_of_day_cos"].iloc[0] == pytest.approx(1.0)


def test_add_lagged_data_creates_lags_rolling_stats_and_targets():
    timestamps = pd.date_range("2026-01-01", periods=30, freq="h", tz="UTC")
    df = pd.DataFrame({
        "city": ["Fremont"] * len(timestamps),
        "latitude": [37.5] * len(timestamps),
        "longitude": [-122.0] * len(timestamps),
        "timestamp": timestamps,
        "co": np.arange(len(timestamps), dtype=float),
    })
    for pollutant in ("no", "no2", "o3", "so2", "pm2_5", "pm10", "nh3"):
        df[pollutant] = np.arange(len(timestamps), dtype=float)

    result = add_lagged_data(df)

    assert "co_lag1" in result
    assert "co_lag24" in result
    assert "co_mean24" in result
    assert "co_max24" in result
    assert "co_min24" in result
    assert "co_target" in result
    assert result["co_lag1"].iloc[-1] == 28
    assert result["co_target"].iloc[0] == 24


class FakeGoldTable:
    def __init__(self, batches):
        self.batches = iter(batches)

    def select(self, *_args):
        return self

    def gte(self, *_args):
        return self

    def lte(self, *_args):
        return self

    def eq(self, *_args):
        return self

    def range(self, *_args):
        return self

    def execute(self):
        response = Mock()
        response.data = next(self.batches)
        return response


class FakeGoldClient:
    def __init__(self, batches):
        self.table_instance = FakeGoldTable(batches)

    def table(self, _name):
        return self.table_instance


def test_load_all_gold_builds_dataframe(monkeypatch):
    rows = [{"city": "Fremont", "co": 1.0}]
    monkeypatch.setattr("model.src.io.fetch_gold_records", lambda _client: rows)

    result = load_all_gold(Mock())

    assert isinstance(result, pd.DataFrame)
    assert result.loc[0, "city"] == "Fremont"


def test_load_some_gold_paginates_until_partial_batch():
    first_batch = [{"city": "Fremont"}] * 2
    second_batch = [{"city": "Fremont"}]
    client = FakeGoldClient([first_batch, second_batch])

    result = load_some_gold(
        client,
        "Fremont",
        datetime(2026, 1, 1, tzinfo=timezone.utc),
        datetime(2026, 1, 2, tzinfo=timezone.utc),
        page_size=2,
    )

    assert isinstance(result, pd.DataFrame)
    assert len(result) == 3


def test_load_model_with_metadata_returns_none_when_missing(monkeypatch, tmp_path):
    monkeypatch.setattr("model.src.io.MODELS_DIR", tmp_path)

    model, metadata = load_model_with_metadata("o3")

    assert model is None
    assert metadata is None


def test_load_model_with_metadata_loads_model_and_json(monkeypatch, tmp_path):
    models_dir = tmp_path / "models"
    models_dir.mkdir()
    (models_dir / "o3.txt").write_text("model")
    (models_dir / "o3_meta.json").write_text(json.dumps({"pollutant": "o3", "features": ["co"]}))
    monkeypatch.setattr("model.src.io.MODELS_DIR", tmp_path)

    fake_booster = object()
    monkeypatch.setattr("model.src.io.lgb.Booster", lambda model_file: fake_booster)

    model, metadata = load_model_with_metadata("o3")

    assert model is fake_booster
    assert metadata["pollutant"] == "o3"
    assert metadata["features"] == ["co"]


def test_baseline_model_returns_target_source_column():
    df = pd.DataFrame({"co": [1.0, 2.0], "co_target": [1.5, 2.5]})

    result = baseline_model(df, "co_target")

    assert result.tolist() == [1.0, 2.0]


def test_save_model_with_metadata_writes_artifacts(monkeypatch, tmp_path):
    monkeypatch.setattr("model.src.train.MODELS_DIR", tmp_path)

    class FakeBooster:
        def save_model(self, path):
            with open(path, "w") as output:
                output.write("saved")

    df = pd.DataFrame({"co": [1.0], "co_target": [1.5], "timestamp": [pd.Timestamp("2026-01-01")]})

    model_path, meta_path = save_model_with_metadata(
        FakeBooster(),
        df,
        {"n_estimators": 100},
        "co",
    )

    assert model_path.exists()
    assert meta_path.exists()
    metadata = json.loads(meta_path.read_text())
    assert metadata["pollutant"] == "co"
    assert metadata["n_train_rows"] == 1
    assert "timestamp" in metadata["features"]
    assert "co_target" not in metadata["features"]


def test_prediction_timeframe_helpers():
    current = datetime(2026, 1, 2, 12, 34, 56, tzinfo=timezone.utc)

    start, end = _get_timeframes(current)

    assert start == pd.Timestamp("2026-01-01 13:00:00", tz="UTC")
    assert end == pd.Timestamp("2026-01-02 12:00:00", tz="UTC")
    assert _next_hour(datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc)) == datetime(
        2026, 1, 1, 12, 0, tzinfo=timezone.utc
    )
    assert _next_hour(datetime(2026, 1, 1, 12, 15, tzinfo=timezone.utc)) == datetime(
        2026, 1, 1, 13, 0, tzinfo=timezone.utc
    )


@pytest.mark.parametrize(
    ("model_output", "expected_prediction"),
    [(7.5, 7.5), (-7.5, 0.0)],
)
def test_predict_generates_prediction_and_saves_to_supabase(
    monkeypatch, model_output, expected_prediction
):
    current_time = datetime(2026, 1, 2, 12, 34, tzinfo=timezone.utc)
    start_time, end_time = _get_timeframes(current_time)
    timestamps = pd.date_range(start=start_time, end=end_time, freq="h")
    gold_df = pd.DataFrame({
        "city": ["Fremont"] * len(timestamps),
        "timestamp": timestamps,
        "co": np.arange(len(timestamps), dtype=float),
    })
    model = Mock()
    model.predict.return_value = np.full(len(timestamps), model_output)
    client = Mock()

    monkeypatch.setattr(
        "model.src.predict.load_model_with_metadata",
        lambda _pollutant: (model, {"features": ["co", "city", "timestamp"]}),
    )
    monkeypatch.setattr("model.src.predict.create_supabase_client", lambda: client)
    monkeypatch.setattr(
        "model.src.predict.fetch_locations",
        lambda _client: [{"city": "Fremont", "latitude": 37.5, "longitude": -122.0}],
    )
    monkeypatch.setattr(
        "model.src.predict.load_some_gold",
        lambda *_args: gold_df,
    )
    monkeypatch.setattr("model.src.predict.preprocess_pipeline", lambda df: df.copy())

    result = predict("Fremont", "co", current_time)

    assert result == expected_prediction
    prediction_features = model.predict.call_args.args[0]
    assert prediction_features.columns.tolist() == ["co"]
    client.table.return_value.upsert.assert_called_once_with(
        {
            "city": "Fremont",
            "latitude": 37.5,
            "longitude": -122.0,
            "timestamp": end_time.isoformat(),
            "predicted_co": expected_prediction,
        },
        on_conflict="latitude,longitude,timestamp",
    )


def test_predict_raises_when_model_is_missing(monkeypatch):
    monkeypatch.setattr(
        "model.src.predict.load_model_with_metadata",
        lambda _pollutant: (None, None),
    )

    with pytest.raises(FileNotFoundError, match="Model for co not found"):
        predict("Fremont", "co", datetime(2026, 1, 2, tzinfo=timezone.utc))


@pytest.mark.parametrize("cached_value", [4.5, 0.0])
def test_fetch_or_predict_returns_cached_prediction(monkeypatch, cached_value):
    client = Mock()
    table = client.table.return_value
    table.select.return_value = table
    table.eq.return_value = table
    table.execute.return_value.data = [{"predicted_o3": cached_value}]
    predict_mock = Mock()

    monkeypatch.setattr("model.src.predict.create_supabase_client", lambda: client)
    monkeypatch.setattr("model.src.predict.predict", predict_mock)

    result = fetch_or_predict(
        "Fremont",
        "o3",
        datetime(2026, 1, 2, tzinfo=timezone.utc),
    )

    assert result == cached_value
    table.select.assert_called_once_with("predicted_o3")
    table.eq.assert_called_once_with("city", "Fremont")
    predict_mock.assert_not_called()


def test_fetch_or_predict_generates_prediction_when_cache_is_empty(monkeypatch):
    client = Mock()
    table = client.table.return_value
    table.select.return_value = table
    table.eq.return_value = table
    table.execute.return_value.data = []
    predict_mock = Mock(return_value=np.array(6.25))
    current_time = datetime(2026, 1, 2, tzinfo=timezone.utc)

    monkeypatch.setattr("model.src.predict.create_supabase_client", lambda: client)
    monkeypatch.setattr("model.src.predict.predict", predict_mock)

    result = fetch_or_predict("Fremont", "o3", current_time)

    assert result == 6.25
    predict_mock.assert_called_once_with("Fremont", "o3", current_time)
