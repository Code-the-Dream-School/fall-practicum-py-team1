import pandas as pd
from datetime import datetime, timedelta
from model.src.io import load_model_with_metadata, load_all_gold
from model.src.preprocess import preprocess_pipeline, USEFUL_FEATURES

def get_timeframes(df: pd.DataFrame) -> list[tuple[datetime, datetime]]:
    timestamps = df["timestamp"].sort_values().tolist()
    if not timestamps:
        return []
    timeframes = []
    start = timestamps[0] - timedelta(hours=24)
    end = timestamps[0]
    for i in range(1, len(timestamps)):
        if timestamps[i] - timedelta(hours=24) <= end:
            end = timestamps[i]
        else:
            timeframes.append((start, end))
            start = timestamps[i] - timedelta(hours=24)
            end = timestamps[i]
    timeframes.append((start, end))
    return timeframes

def predict(df: pd.DataFrame, pollutant: str) -> pd.Series:
    """Predict the given pollutant level in 24 hours
    Args:
        df: DataFrame of the records to be predicted, must contain the past 24 hours of records
        pollutant: pollutant level to predict

    Returns:
        Prediction of the record in pd.Series
    """
    df = df[USEFUL_FEATURES].copy()
    model, metadata = load_model_with_metadata(pollutant)
    if not model:
        raise FileNotFoundError(f"Model for {pollutant} not found, run the training module first.")

    timeframes = get_timeframes(df)
    for tf in timeframes:
        pd.concat(df, load_all_gold())
    
    features = metadata["features"]
    df = preprocess_pipeline(df)[features]
    df = df.drop([t for t in df.columns if ("target" in t)], axis=1)
    df.drop(["city", "timestamp"], axis=1, inplace=True)
    return model.predict(df).clip(0)




# if __name__ == "__main__":
    # from model.testing.create_test import TESTING_DIR
    # df = pd.read_parquet(TESTING_DIR / "testing.parquet")
    # print(predict(df, "no")[:5])