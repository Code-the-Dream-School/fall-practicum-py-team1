import pandas as pd
import numpy as np
from datetime import datetime, timedelta, timezone
from core.config import PREDICTION_TABLE
from core.io import create_supabase_client, Client
from model.src.io import load_model_with_metadata, load_some_gold, load_some_raw
from model.src.preprocess import preprocess_pipeline

from pipeline.extract.extract import extract
from pipeline.load.raw import load_raw
from pipeline.transform.raw_to_gold import fetch_locations, transform, load_gold

import logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logging.getLogger("httpx").setLevel(logging.WARNING)
logger = logging.getLogger(__name__)

def _next_hour(ts: datetime) -> datetime:
    if ts.minute or ts.second or ts.microsecond:
        return ts.replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)
    return ts

def _get_timeframes(current_time: datetime) -> list[tuple[datetime, datetime]]:
    start_time = current_time - timedelta(hours=24)
    start_time = _next_hour(start_time)
    start_time = pd.Timestamp(start_time)
    end_time = _next_hour(current_time) - timedelta(hours=1)
    return start_time, end_time

def _update_prediction_table(client: Client, city: str, lat: float, lon: float, ts: datetime, pollutant: str, prediction: float):
    (
        client.table(PREDICTION_TABLE)
        .upsert(
            {
                "city": city,
                "latitude": lat,
                "longitude": lon,
                "timestamp": ts.isoformat(),
                f"predicted_{pollutant}": prediction
            },
            on_conflict="latitude,longitude,timestamp",
        )
        .execute()
    )

def predict(city: str, pollutant: str, current_time: datetime) -> np.ndarray:
    """Predict the given pollutant level in 24 hours
    Args:
        df: DataFrame of the records to be predicted, must contain the past 24 hours of records
        pollutant: pollutant level to predict

    Returns:
        Prediction of the record in np.ndarray
    """
    model, metadata = load_model_with_metadata(pollutant)
    if not model:
        raise FileNotFoundError(f"Model for {pollutant} not found, run the training module first.")

    start_time, end_time = _get_timeframes(current_time)
    client = create_supabase_client()
    locations = fetch_locations(client)
    lat, lon = next((l.get("latitude"), l.get("longitude")) for l in locations if l.get("city") == city)
    df = load_some_gold(client, city, start_time, end_time)
    df = df.sort_values(by="timestamp")
    ts = pd.to_datetime(df["timestamp"], utc=True)
    if ts.empty:
        first_missing = start_time
    else:
        expected = pd.date_range(start=start_time, end=end_time, freq="h")
        missing = expected.difference(ts)

        if not missing.empty:
            first_missing = missing.min()
        else:
            first_missing = end_time + timedelta(hours=1)
    if first_missing <= end_time:
        logger.info(f"First missing time at {first_missing}, extracting data from API...")
        raw_records = extract("history", first_missing, end_time)
        logger.info(f"Extract completed")

        logger.info(f"Loading data to raw table...")
        loaded_raw_count = load_raw(raw_records)
        logger.info(f"Loaded {loaded_raw_count} rows to raw table")

        raw_records = load_some_raw(client, lat, lon, start_time, end_time)        
        gold_records = transform(raw_records, locations)
        load_gold(client, gold_records)
        logger.info(f"Updated gold table with {len(gold_records)} records")

        df = load_some_gold(client, city, start_time, end_time)
    
    features = metadata["features"]
    df = preprocess_pipeline(df)[features]
    df = df.drop([t for t in df.columns if ("target" in t)], axis=1)
    df.drop(["city", "timestamp"], axis=1, inplace=True)
    prediction = model.predict(df).clip(0)[-1]
    _update_prediction_table(client, city, lat, lon, end_time, pollutant, prediction)
    return prediction

def fetch_or_predict(city: str, pollutant: str, current_time: datetime) -> np.ndarray:
    client = create_supabase_client()
    result = client.table(PREDICTION_TABLE).select(f"predicted_{pollutant}").eq("city", city).execute().data[0].get(f"predicted_{pollutant}")
    return result if result else predict(city, pollutant, current_time)


if __name__ == "__main__":
    from core.settings import load_configuration
    load_configuration()
    # print(predict("Los Angeles", "no2", datetime.now(tz=timezone.utc)))  
    print(fetch_or_predict("Los Angeles", "no2", datetime.now(tz=timezone.utc)))