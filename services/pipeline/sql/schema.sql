CREATE TABLE IF NOT EXISTS public.air_pollution_raw (
    dt BIGINT NOT NULL,
    latitude DOUBLE PRECISION NOT NULL,
    longitude DOUBLE PRECISION NOT NULL,
    aqi DOUBLE PRECISION,
    co NUMERIC,
    no NUMERIC,
    no2 NUMERIC,
    o3 NUMERIC,
    so2 NUMERIC,
    pm2_5 NUMERIC,
    pm10 NUMERIC,
    nh3 NUMERIC,
    PRIMARY KEY (dt, latitude, longitude)
);
CREATE TABLE IF NOT EXISTS public.locations (
    city TEXT NOT NULL,
    state TEXT,
    latitude DOUBLE PRECISION NOT NULL,
    longitude DOUBLE PRECISION NOT NULL,
    timezone TEXT NOT NULL,
    country TEXT NOT NULL,
    CONSTRAINT locations_pkey PRIMARY KEY (city, latitude, longitude)
);

CREATE TABLE IF NOT EXISTS public.air_pollution_gold (
    city TEXT NOT NULL,
    latitude DOUBLE PRECISION NOT NULL,
    longitude DOUBLE PRECISION NOT NULL,
    "timestamp" TIMESTAMPTZ NOT NULL,
    transformed_at TIMESTAMPTZ NOT NULL,
    aqi INTEGER NOT NULL,
    co DOUBLE PRECISION,
    no DOUBLE PRECISION,
    no2 DOUBLE PRECISION,
    o3 DOUBLE PRECISION,
    so2 DOUBLE PRECISION,
    pm2_5 DOUBLE PRECISION,
    pm10 DOUBLE PRECISION,
    nh3 DOUBLE PRECISION,
    category TEXT,
    time_of_day TEXT,
    day_of_week TEXT,
    month TEXT,
    year INTEGER,
    aqi_rolling_avg DOUBLE PRECISION,
    daily_max INTEGER,
    daily_min INTEGER,
    daily_range INTEGER,
    pollution_score NUMERIC
);

CREATE UNIQUE INDEX IF NOT EXISTS uq_air_pollution_gold_location_timestamp
    ON public.air_pollution_gold (latitude, longitude, "timestamp");


-- Pipeline run tracking and operational logs
CREATE TABLE IF NOT EXISTS public.pipeline_runs (
    run_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    started_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    finished_at TIMESTAMPTZ,
    status TEXT NOT NULL DEFAULT 'running',
    records_extracted INTEGER NOT NULL DEFAULT 0,
    records_loaded INTEGER NOT NULL DEFAULT 0,
    records_transformed INTEGER NOT NULL DEFAULT 0,
    error_message TEXT,

    CONSTRAINT pipeline_runs_status_check
        CHECK (
            status IN ('running', 'success', 'failure', 'partial_success')
        ),

    CONSTRAINT pipeline_runs_counts_nonnegative
        CHECK (
            records_extracted >= 0
            AND records_loaded >= 0
            AND records_transformed >= 0
        ),

    CONSTRAINT pipeline_runs_finish_after_start
        CHECK (
            finished_at IS NULL OR finished_at >= started_at
        )
);

--  LLM enrichment results

CREATE TABLE IF NOT EXISTS public.air_pollution_enrichment (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    latitude DOUBLE PRECISION NOT NULL,
    longitude DOUBLE PRECISION NOT NULL,
    "timestamp" TIMESTAMPTZ NOT NULL,

    model TEXT NOT NULL,
    prompt_version TEXT NOT NULL,

    result JSONB,

    status TEXT NOT NULL DEFAULT 'pending',
    error_message TEXT,

    attempt_count INTEGER NOT NULL DEFAULT 0,

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    CONSTRAINT air_pollution_enrichment_status_check
        CHECK (status IN ('pending', 'success', 'failed')),

    CONSTRAINT air_pollution_enrichment_attempt_count_check
        CHECK (attempt_count >= 0),

    CONSTRAINT air_pollution_enrichment_unique_record
        UNIQUE (latitude, longitude, "timestamp", prompt_version)
);

CREATE TABLE IF NOT EXISTS public.air_pollution_prediction (
    city TEXT NOT NULL,
    latitude DOUBLE PRECISION NOT NULL,
    longitude DOUBLE PRECISION NOT NULL,
    "timestamp" TIMESTAMPTZ NOT NULL,
    predicted_at TIMESTAMPTZ NOT NULL,
    predicted_co DOUBLE PRECISION,
    predicted_no DOUBLE PRECISION,
    predicted_no2 DOUBLE PRECISION,
    predicted_o3 DOUBLE PRECISION,
    predicted_so2 DOUBLE PRECISION,
    predicted_pm2_5 DOUBLE PRECISION,
    predicted_pm10 DOUBLE PRECISION,
    predicted_nh3 DOUBLE PRECISION,
    CONSTRAINT air_pollution_prediction_unique_record
        UNIQUE (latitude, longitude, "timestamp")
    FOREIGN KEY (latitude, longitude, "timestamp")
    REFERENCES public.air_pollution_gold(latitude, longitude, "timestamp")
);

CREATE UNIQUE INDEX IF NOT EXISTS uq_air_pollution_prediction_location_timestamp
    ON public.air_pollution_gold (latitude, longitude, "timestamp");