from datetime import datetime, timezone
from pipeline.extract.config import get_api_key, build_time_window
from typing import Literal, Callable
from pipeline.extract.locations import load_locations
from pipeline.extract.fetch import fetch_air_pollution, validate_payload
from dataclasses import dataclass

import logging
from pipeline.log_run import save_run_record

import os
from supabase import create_client, Client

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s"
)

@dataclass
class RawRecord:
    city: str
    lat: float
    lon: float
    dt: int
    aqi: int | None = None
    co: float | None = None
    no: float | None = None
    no2: float | None = None
    o3: float | None = None
    so2: float | None = None
    pm2_5: float | None = None
    pm10: float | None = None
    nh3: float | None = None

def load_raw(
    city: str,
    payload: dict,
    lat: float,
    lon: float
) -> list[RawRecord]:
    """
    Load the given payload from a single city into RawRecord lists ready for upserting to database.

    Args:
        city: Name of the city, not a primary key.
        payload: The parsed JSON response from `fetch_air_pollution()`.
        lat and lon are the configured city coordinates.
        warnings: List of warnings from `fetch_air_pollution()`, will depreciate in the next iteration.

    Returns:
        A list RawRecord dataclass ready for upserting into database.
    """
    raw_records = []
    ls = payload.get('list', {})
    for entry in ls:
        main = entry.get('main', {})
        comp = entry.get('components', {})
        dt = entry.get('dt')
        raw_records.append(
            RawRecord(
                city=city,
                lat=lat,
                lon=lon,
                dt=dt,
                aqi=main.get('aqi'),
                co=comp.get('co'),
                no=comp.get('no'),
                no2=comp.get('no2'),
                o3=comp.get('o3'),
                so2=comp.get('so2'),
                pm2_5=comp.get('pm2_5'),
                pm10=comp.get('pm10'),
                nh3=comp.get('nh3')
            )
        )
    return raw_records

def extract(
        kind: Literal['current', 'history'], 
        start_ts: datetime | None = None, 
        end_ts: datetime | None = None, 
        validator: Callable[[dict], list[str]]=validate_payload, 
        **kwarg
        ) -> list[RawRecord]:
    """
    Full extract pipeline to fetch response from API to uploadable RawRecord class.
    Checks the Supabase 'raw_air_quality_cache' to prevent redundant OpenWeather API calls,
    and trims wider cached responses down to the requested [start_ts, end_ts] window.

    Args:
        kind: 'current' or 'history' for different air pollution data.
        start_ts: Beginning date of parsing (datetime with timezone info) if 'history' is selected.
        end_ts: Ending date of parsing (datetime with timezone info) if 'history' is selected.
        **kwarg: Keyword args for `fetch_air_pollution()` function, see docstring for `fetch_air_pollution()` for more details.

    Returns:
        A list RawRecord dataclass ready for upserting into database.
    """
    # Logger setup
    logger = logging.getLogger(__name__)
    run_started = datetime.now(timezone.utc)
    status = "failed"          
    error_message = ""
    rows_processed = 0

    # Main function body
    try:
        raw_records = []
        api_key = get_api_key()
        locations = load_locations()
        warnings = []
        
        # Initialize Supabase client
        url = os.environ.get("SUPABASE_URL")
        key = os.environ.get("SUPABASE_KEY")
        if url and key:
            supabase: Client = create_client(url, key)
        else:
            supabase = None
            logger.info("Supabase credentials not found in environment.")

        if start_ts and end_ts:
            start_ts, end_ts = build_time_window(start_ts, end_ts)
            
        for loc in locations:
            city = loc.get('city')
            lat = loc.get('lat')
            lon = loc.get('lon')
            
            # Format timestamps for cache database
            if isinstance(start_ts, int):
                cache_start = datetime.fromtimestamp(start_ts, tz=timezone.utc).isoformat()
            elif start_ts:
                cache_start = start_ts.isoformat()
            else:
                cache_start = "1970-01-01T00:00:00+00:00"
                
            if isinstance(end_ts, int):
                cache_end = datetime.fromtimestamp(end_ts, tz=timezone.utc).isoformat()
            elif end_ts:
                cache_end = end_ts.isoformat()
            else:
                cache_end = "2099-12-31T23:59:59+00:00"
            
            results = None
            
            # 1. Check the cache first (using lte/gte for timeframe overlap)
            if supabase:
                try:
                    cache_response = supabase.table("raw_air_quality_cache").select("raw_response") \
                        .eq("city", city) \
                        .eq("latitude", lat) \
                        .eq("longitude", lon) \
                        .lte("start_time", cache_start) \
                        .gte("end_time", cache_end) \
                        .execute()
                    
                    if cache_response.data:
                        logger.info(f"CACHE HIT: Returning cached data for {city}")
                        cached_payload = cache_response.data[0]["raw_response"]
                        if start_ts is not None and end_ts is not None and isinstance(cached_payload, dict):
                            start_epoch = int(start_ts) if isinstance(start_ts, (int, float)) else int(start_ts.timestamp())
                            end_epoch = int(end_ts) if isinstance(end_ts, (int, float)) else int(end_ts.timestamp())
                            filtered_list = [
                                entry for entry in (cached_payload.get("list") or [])
                                if entry.get("dt") is not None and start_epoch <= entry["dt"] <= end_epoch
                            ]
                            results = {**cached_payload, "list": filtered_list}
                        else:
                            results = cached_payload
                except Exception as e:
                    logger.warning(f"Cache check failed, proceeding to API call. Error: {e}")
            
            # 2. Cache Miss: Call the OpenWeather API
            if not results:
                logger.info(f"CACHE MISS: Fetching live API data for {city}")
                results = fetch_air_pollution(
                    kind=kind,
                    lat=lat,
                    lon=lon,
                    api_key=api_key,
                    start_ts=start_ts,
                    end_ts=end_ts,
                    **kwarg
                )
                
                # 3. Store the new API response in the cache
                if supabase:
                    try:
                        cache_payload = {
                            "city": city,
                            "latitude": lat,
                            "longitude": lon,
                            "start_time": cache_start,
                            "end_time": cache_end,
                            "raw_response": results
                        }
                        supabase.table("raw_air_quality_cache").insert(cache_payload).execute()
                        logger.info(f"Successfully cached new data for {city}")
                    except Exception as e:
                        logger.warning(f"Failed to save to cache for {city}: {e}")

            warning = validator(results)
            warnings.extend(warning if warning else [])
            raw_records.extend(load_raw(city, results, lat, lon))      
            rows_processed = len(raw_records)
            
        status = "success"
        if warnings:
            logger.warning(warnings)
            error_message = f"Warning captured: {'\n'.join(warnings)}"
        return raw_records
    except BaseException as e:
        error_message = str(e)
        logger.exception("extract() failed")
        raise
    finally:
        try:
            save_run_record(
                started_at=run_started,
                finished_at=datetime.now(timezone.utc),
                status=status,
                records_extracted=rows_processed,
                error_message=error_message,
            )
        except Exception:
            logger.exception("Could not save run record to database")

if __name__ == "__main__":
    from core.settings import load_configuration
    load_configuration()

    print("=" * 25)
    print("Test current call")
    print("=" * 25)
    raw_records = extract('current')
    for rec in raw_records:
        print(vars(rec))

    print("=" * 25)
    print("Test historic call")
    print("=" * 25)
    start_ts, end_ts = datetime.strptime("2026-01-01", "%Y-%m-%d").replace(tzinfo=timezone.utc), datetime.strptime("2026-01-31", "%Y-%m-%d").replace(tzinfo=timezone.utc)
    raw_records = extract('history', start_ts, end_ts)
    print(f"Historic record from {start_ts} to {end_ts}, {len(raw_records)} records extracted.")