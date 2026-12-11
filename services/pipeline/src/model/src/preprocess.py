import pandas as pd
import numpy as np
import logging
from core.config import POLLUTANT_COLUMNS

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logging.getLogger("httpx").setLevel(logging.WARNING)
logger = logging.getLogger(__name__)

TIME_OF_DAY = {
    k: v for v, k in enumerate(["Morning", "Afternoon", "Evening", "Night"])
}
DAY_OF_WEEK = {
    k: v for v, k in enumerate(["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"])
}

USEFUL_FEATURES = [
    'city', 'latitude', 'longitude', 'timestamp', 'aqi', 
    'co', 'no', 'no2', 'o3', 'so2', 'pm2_5', 'pm10', 'nh3',  
    'time_of_day', 'day_of_week', 'year',
]

def basic_encoding(df: pd.DataFrame) -> pd.DataFrame:
    df["time_of_day"] = df["time_of_day"].replace(TIME_OF_DAY).astype(int)
    df["day_of_week"] = df["day_of_week"].replace(DAY_OF_WEEK).astype(int)
    return df

def get_time_info(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    if "timestamp" not in df:
        print("Already processed.")
        return df
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    df["hour"] = df["timestamp"].dt.hour
    df["day"] = df["timestamp"].dt.day
    df["month"] = df["timestamp"].dt.month
    df = df.drop_duplicates(subset=["city", "timestamp"])
    return df

def add_periodicity(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["time_of_day_sin"] = np.sin(df["time_of_day"] * np.pi/ 2)
    df["time_of_day_cos"] = np.cos(df["time_of_day"] * np.pi/ 2)
    df["day_of_week_sin"] = np.sin(2 * df["day_of_week"] * np.pi/ 7)
    df["day_of_week_cos"] = np.cos(2 * df["day_of_week"] * np.pi/ 7)
    df["hour_sin"] = np.sin(df["hour"] * np.pi/ 12)
    df["hour_cos"] = np.cos(df["hour"] * np.pi/ 12)
    df["day_sin"] = np.sin(df["day"] * np.pi/ 15)
    df["day_cos"] = np.cos(df["day"] * np.pi/ 15)
    df["month_sin"] = np.sin(df["month"] * np.pi/ 6)
    df["month_cos"] = np.cos(df["month"] * np.pi/ 6)
    return df

def add_lagged_data(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    lags = [1, 3, 8, 24]
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    df = df.sort_values(["city", "timestamp"]).reset_index(drop=True)

    duplicates = df[df[["city", "timestamp"]].duplicated(keep=False)]
    if not duplicates.empty:
        logger.error(f"Same timestamp appears more than once on a city, double check the data.")
        logger.error(f"Duplicated rows: {duplicates}")
        raise ValueError("Same timestamp appears more than once on a city")

    resampled_frames = []
    for city, city_df in df.groupby("city", sort=False):
        city_df = (
            city_df.set_index("timestamp")
            .drop(columns=["city"])
            .copy()
        )
        hourly_index = pd.date_range(
            start=city_df.index.min(),
            end=city_df.index.max(),
            freq="1h",
        )
        city_df = city_df.reindex(hourly_index)
        city_df["city"] = city
        city_df["timestamp"] = city_df.index
        resampled_frames.append(city_df.reset_index(drop=True))

    df = pd.concat(resampled_frames, ignore_index=True)

    g = df.groupby("city")

    # Lagged values of every pollutant
    for col in POLLUTANT_COLUMNS:
        for lag in lags:
            df[f"{col}_lag{lag}"] = g[col].shift(lag)

    # Rolling mean and min/max
    for col in POLLUTANT_COLUMNS:
        df[f"{col}_mean24"] = g[col].transform(lambda s: s.shift(1).rolling(24, min_periods=12).mean())
        df[f"{col}_max24"] = g[col].transform(lambda s: s.shift(1).rolling(24, min_periods=12).max())
        df[f"{col}_min24"] = g[col].transform(lambda s: s.shift(1).rolling(24, min_periods=12).min())

    # Create target values: 24 hours into the future
    for col in POLLUTANT_COLUMNS:
        df[f"{col}_target"] = g[col].shift(-24)

    out = df.dropna(subset=["latitude", "longitude"]) # drops the inserted gap rows

    if out.empty:
        logger.exception("No rows left after removing gap rows in `add_lagged_data`; check timestamps and city values.")
        raise ValueError("No rows left after removing gap rows in `add_lagged_data`; check timestamps and city values.")

    return out

def preprocess_pipeline(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df = basic_encoding(df)         # Encoding the time and day of week
    logger.info(f"Basic encoding completed, data shape: {df.shape}")
    df = get_time_info(df)          # Getting the hour, day and month from timestamp
    logger.info(f"Time info added, data shape: {df.shape}")
    df = add_periodicity(df)        # Add periodicity to time-related features
    logger.info(f"Time periodicity added, data shape: {df.shape}")
    df = add_lagged_data(df)        # Add lagged data from 1, 3, 8 and 24 hours ago, and adding the target value (24-hours in the future)
    logger.info(f"Lagged data and target added, data shape: {df.shape}")

    return df