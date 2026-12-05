RAW_TABLE = "air_pollution_raw"
LOCATIONS_TABLE = "locations"
GOLD_TABLE = "air_pollution_gold"
ENRICHMENT_TABLE = "air_pollution_enrichment"

RAW_COLUMNS = [
    "dt", "latitude", "longitude", "aqi",
    "co", "no", "no2", "o3", "so2",
    "pm2_5", "pm10", "nh3",
]

POLLUTANT_COLUMNS = [
    "co", "no", "no2", "o3", "so2",
    "pm2_5", "pm10", "nh3",
]
