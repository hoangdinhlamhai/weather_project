CREATE SCHEMA IF NOT EXISTS weather;

CREATE TABLE IF NOT EXISTS weather.weather_raw (
    time_utc TIMESTAMP WITHOUT TIME ZONE PRIMARY KEY,
    temperature_2m DOUBLE PRECISION,
    humidity_2m DOUBLE PRECISION,
    dew_point_2m DOUBLE PRECISION,
    rain DOUBLE PRECISION,
    weather_code INTEGER,
    surface_pressure DOUBLE PRECISION,
    cloud_cover DOUBLE PRECISION,
    wind_speed_10m DOUBLE PRECISION,
    wind_dir_10m DOUBLE PRECISION,
    wind_gusts_10m DOUBLE PRECISION,
    sunshine_duration DOUBLE PRECISION,
    soil_moisture DOUBLE PRECISION,
    soil_temperature DOUBLE PRECISION,
    source TEXT NOT NULL DEFAULT 'unknown',
    created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
);

ALTER TABLE weather.weather_raw
    ADD COLUMN IF NOT EXISTS source TEXT NOT NULL DEFAULT 'unknown';

CREATE INDEX IF NOT EXISTS weather_raw_time_utc_idx
    ON weather.weather_raw (time_utc DESC);

CREATE TABLE IF NOT EXISTS weather.weather_analysis (
    period_start DATE NOT NULL,
    period_type TEXT NOT NULL CHECK (period_type IN ('day', 'week', 'month', 'year')),
    temperature_2m_min DOUBLE PRECISION,
    temperature_2m_mean DOUBLE PRECISION,
    temperature_2m_max DOUBLE PRECISION,
    temperature_2m_std DOUBLE PRECISION,
    temperature_2m_median DOUBLE PRECISION,
    humidity_2m_min DOUBLE PRECISION,
    humidity_2m_mean DOUBLE PRECISION,
    humidity_2m_max DOUBLE PRECISION,
    humidity_2m_std DOUBLE PRECISION,
    humidity_2m_median DOUBLE PRECISION,
    cloud_cover_min DOUBLE PRECISION,
    cloud_cover_mean DOUBLE PRECISION,
    cloud_cover_max DOUBLE PRECISION,
    cloud_cover_std DOUBLE PRECISION,
    cloud_cover_median DOUBLE PRECISION,
    dew_point_2m_mean DOUBLE PRECISION,
    dew_point_2m_median DOUBLE PRECISION,
    wind_speed_10m_mean DOUBLE PRECISION,
    wind_speed_10m_max DOUBLE PRECISION,
    wind_speed_10m_median DOUBLE PRECISION,
    wind_gusts_10m_mean DOUBLE PRECISION,
    wind_gusts_10m_max DOUBLE PRECISION,
    wind_gusts_10m_median DOUBLE PRECISION,
    surface_pressure_mean DOUBLE PRECISION,
    surface_pressure_std DOUBLE PRECISION,
    surface_pressure_median DOUBLE PRECISION,
    sunshine_duration_sum DOUBLE PRECISION,
    sunshine_duration_median DOUBLE PRECISION,
    rain_sum DOUBLE PRECISION,
    rain_median DOUBLE PRECISION,
    soil_moisture_mean DOUBLE PRECISION,
    soil_moisture_median DOUBLE PRECISION,
    soil_temperature_mean DOUBLE PRECISION,
    soil_temperature_median DOUBLE PRECISION,
    weather_type TEXT,
    created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (period_type, period_start)
);

CREATE INDEX IF NOT EXISTS weather_analysis_period_start_idx
    ON weather.weather_analysis (period_type, period_start DESC);

CREATE TABLE IF NOT EXISTS weather.weather_prediction (
    predict_run_at TIMESTAMP WITHOUT TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    predict_for_datetime DATE NOT NULL,
    temperature_pred DOUBLE PRECISION NOT NULL,
    weather_type_pred TEXT NOT NULL,
    model_version TEXT NOT NULL DEFAULT 'legacy-v1',
    created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (predict_for_datetime, model_version)
);

CREATE INDEX IF NOT EXISTS weather_prediction_latest_idx
    ON weather.weather_prediction (predict_for_datetime DESC, predict_run_at DESC);

CREATE TABLE IF NOT EXISTS weather.weather_cluster (
    date DATE PRIMARY KEY,
    cluster_id INTEGER NOT NULL,
    cluster_label TEXT NOT NULL,
    is_forecast BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS weather_cluster_forecast_date_idx
    ON weather.weather_cluster (is_forecast, date DESC);
