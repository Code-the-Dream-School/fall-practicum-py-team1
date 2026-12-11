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
    """Predict a pollutant level for the latest hourly time window.

    Args:
        city: City for which to generate the prediction.
        pollutant: Pollutant identifier, such as ``"o3"`` or ``"pm2_5"``.
        current_time: Reference time used to determine the prediction window.

    Returns:
        The next-hour model prediction, clipped to a minimum of zero.

    Raises:
        FileNotFoundError: If no trained model exists for the requested pollutant.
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
    """Fetch a cached prediction or generate one when none is available.

    Args:
        city: City associated with the prediction.
        pollutant: Pollutant identifier, such as ``"o3"`` or ``"pm2_5"``.
        current_time: Reference time passed to :func:`predict` if generation is needed.

    Returns:
        The cached or newly generated pollutant prediction.
    """
    client = create_supabase_client()
    prediction_column = f"predicted_{pollutant}"
    rows = (
        client.table(PREDICTION_TABLE)
        .select(prediction_column)
        .eq("city", city)
        .execute()
        .data
    )
    result = rows[0].get(prediction_column) if rows else None
    return result if result is not None else predict(city, pollutant, current_time)


if __name__ == "__main__":
    from core.settings import load_configuration
    load_configuration()
    # print(predict("Los Angeles", "no2", datetime.now(tz=timezone.utc)))  
    print(fetch_or_predict("Los Angeles", "no2", datetime.now(tz=timezone.utc)))