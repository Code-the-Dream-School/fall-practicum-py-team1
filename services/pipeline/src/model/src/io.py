import pandas as pd
import logging
import json
import lightgbm as lgb

from datetime import datetime
from supabase import Client
from core.config import GOLD_COLUMNS, GOLD_TABLE, RAW_TABLE, RAW_COLUMNS
from core.io import fetch_gold_records

from model.config import MODELS_DIR
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)

def load_all_gold(client: Client) -> pd.DataFrame:
    rows = fetch_gold_records(client)
    logger.info(f"{len(rows)} rows fetched from gold table")
    return pd.DataFrame(
        rows,
        columns=GOLD_COLUMNS
    )


def load_some_gold(client: Client, city: str, start_time: datetime, end_time: datetime, page_size: int=1000) -> list[dict]:
    rows = []
    start = 0

    while True:
        response = (
            client.table(GOLD_TABLE)
            .select("*")
            .gte("timestamp", start_time)
            .lte("timestamp", end_time)
            .eq("city", city)
            .range(start, start + page_size - 1)
            .execute()
        )

        batch = response.data
        rows.extend(batch)

        if len(batch) < page_size:
            break

        start += page_size

    if len(rows) == 0:
        logger.warning(f"No gold record in city {city} between {start_time} end {end_time}")
    df = pd.DataFrame(rows, columns=GOLD_COLUMNS)
    return df

def load_some_raw(client: Client, lat: float, lon: float, start_time: datetime, end_time: datetime, page_size: int=1000) -> list[tuple]:
    rows = []
    start = 0
    start_dt = int(start_time.timestamp())
    end_dt = int(end_time.timestamp())

    while True:
        response = (
            client.table(RAW_TABLE)
            .select("*")
            .gte("dt", start_dt)
            .lte("dt", end_dt)
            .eq("latitude", lat)
            .eq("longitude", lon)
            .range(start, start + page_size - 1)
            .execute()
        )

        batch = response.data
        rows.extend(batch)

        if len(batch) < page_size:
            break

        start += page_size

    if len(rows) == 0:
        logger.warning(f"No raw record in city at ({lat}, {lon}) between {start_time} end {end_time}")
    return rows

def load_model_with_metadata(pollutant: str):
    booster = None
    meta = None
    model_meta_path = MODELS_DIR / "models" / f"{pollutant}_meta.json"
    model_path = MODELS_DIR / "models" / f"{pollutant}.txt"

    logger.info(f"Loading model: {model_path.resolve()}")
    logger.info(f"File size: {model_path.stat().st_size}")
    logger.info(f"LightGBM version: {lgb.__version__}")

    booster = lgb.Booster(model_file=str(model_path))

    logger.info(f"Loaded trees: {booster.num_trees()}")
    
    if not model_meta_path.exists():
        logger.error(f"{model_meta_path} not exists, training has to be done first")
        return booster, meta
    if not model_path.exists():
        logger.error(f"{model_path} not exists, training has to be done first")
        return booster, meta
    with open(model_meta_path, "r") as f:
        meta = json.load(f)
    booster = lgb.Booster(model_file=str(model_path))
    
    return booster, meta