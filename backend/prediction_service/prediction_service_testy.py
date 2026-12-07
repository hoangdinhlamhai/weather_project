"""Run daily temperature and weather-type forecasts from daily analysis rows."""

import json
import os
import pickle
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import schedule

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from common.weather_db import get_conn


BASE_DIR = Path(__file__).resolve().parent
MODEL_DIR = BASE_DIR / "models"
TEMP_MODEL_PATH = MODEL_DIR / "model_test_temperature.pkl"
WEATHER_MODEL_PATH = MODEL_DIR / "model_weather_type.pkl"
METADATA_PATH = MODEL_DIR / "model_metadata.json"
TEMP_WINDOW = 7
WEATHER_WINDOW = 10
INTERVAL_SECONDS = int(os.getenv("PREDICTION_INTERVAL_SECONDS", "30"))
TEMP_FEATURES = [
    "temperature_2m_median", "humidity_2m_median", "dew_point_2m_median",
    "soil_moisture_median", "soil_temperature_median", "surface_pressure_median",
    "sunshine_duration_median",
]
WEATHER_FEATURES = [
    "rain_sum", "cloud_cover_mean", "humidity_2m_mean", "humidity_2m_min",
    "humidity_2m_max", "sunshine_duration_sum", "temperature_2m_mean",
    "temperature_2m_min", "temperature_2m_max", "surface_pressure_median",
    "soil_moisture_mean", "soil_temperature_mean",
]

with TEMP_MODEL_PATH.open("rb") as model_file:
    model_temp = pickle.load(model_file)
with WEATHER_MODEL_PATH.open("rb") as model_file:
    model_weather = pickle.load(model_file)
model_metadata = json.loads(METADATA_PATH.read_text(encoding="utf-8")) if METADATA_PATH.exists() else {}
MODEL_VERSION = model_metadata.get("version", "legacy-v1")
WEATHER_LABELS = {
    int(key): value
    for key, value in model_metadata.get("weather_type", {}).get("labels", {}).items()
}
if not WEATHER_LABELS:
    WEATHER_LABELS = {0: "clear", 1: "cloudy", 2: "rain", 3: "thunderstorm"}


def load_data(limit: int = 30) -> pd.DataFrame:
    query = """
        SELECT period_start, temperature_2m_median, humidity_2m_median,
               dew_point_2m_median, soil_moisture_median,
               soil_temperature_median, surface_pressure_median,
               sunshine_duration_median, rain_sum, cloud_cover_mean,
               humidity_2m_mean, humidity_2m_min, humidity_2m_max,
               sunshine_duration_sum, temperature_2m_mean,
               temperature_2m_min, temperature_2m_max, soil_moisture_mean,
               soil_temperature_mean
        FROM weather.weather_analysis
        WHERE period_type = 'day'
        ORDER BY period_start DESC
        LIMIT %s
    """
    connection = get_conn()
    try:
        with connection.cursor() as cursor:
            cursor.execute(query, (limit,))
            rows = cursor.fetchall()
            columns = [column.name for column in cursor.description]
        return pd.DataFrame(rows, columns=columns).sort_values("period_start").set_index("period_start")
    finally:
        connection.close()


def _validate_window(frame: pd.DataFrame, columns: list[str], window: int) -> np.ndarray:
    if len(frame) < window:
        raise ValueError(f"Need {window} complete analysis days; found {len(frame)}")
    recent = frame.tail(window)
    dates = pd.DatetimeIndex(recent.index)
    if len(dates) > 1 and not np.all(np.diff(dates.values).astype("timedelta64[D]") == np.timedelta64(1, "D")):
        raise ValueError(f"The latest {window} analysis rows are not consecutive calendar days")
    values = recent[columns].to_numpy(dtype=float)
    if not np.isfinite(values).all():
        raise ValueError("The latest analysis window contains missing or non-finite model features")
    return values.reshape(1, -1)


def predict_temperature(frame: pd.DataFrame) -> float:
    return float(model_temp.predict(_validate_window(frame, TEMP_FEATURES, TEMP_WINDOW))[0])


def predict_weather(frame: pd.DataFrame) -> str:
    raw_label = model_weather.predict(_validate_window(frame, WEATHER_FEATURES, WEATHER_WINDOW))[0]
    label = WEATHER_LABELS.get(int(raw_label))
    if label is None:
        raise ValueError(f"Model returned an unmapped weather class: {raw_label}")
    return label


def job() -> dict | None:
    frame = load_data()
    if frame.empty:
        print("Prediction skipped: no daily analysis data yet", flush=True)
        return None
    target_date = pd.Timestamp(frame.index.max()).date() + pd.Timedelta(days=1)
    try:
        temperature = predict_temperature(frame)
        weather_type = predict_weather(frame)
    except ValueError as exc:
        print(f"Prediction skipped: {exc}", flush=True)
        return None

    now = datetime.now(timezone.utc).replace(tzinfo=None)
    connection = get_conn()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO weather.weather_prediction (
                    predict_run_at, predict_for_datetime, temperature_pred,
                    weather_type_pred, model_version
                ) VALUES (%s, %s, %s, %s, %s)
                ON CONFLICT (predict_for_datetime, model_version) DO UPDATE
                SET predict_run_at = EXCLUDED.predict_run_at,
                    temperature_pred = EXCLUDED.temperature_pred,
                    weather_type_pred = EXCLUDED.weather_type_pred,
                    created_at = CURRENT_TIMESTAMP
                """,
                (now, target_date, temperature, weather_type, MODEL_VERSION),
            )
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()

    result = {
        "predict_for_datetime": str(target_date),
        "temperature_pred": round(temperature, 2),
        "weather_type_pred": weather_type,
        "model_version": MODEL_VERSION,
    }
    print(f"Prediction saved: {result}", flush=True)
    return result


def safe_job() -> None:
    try:
        job()
    except Exception as exc:
        print(f"Prediction job failed: {exc}", flush=True)


def main() -> None:
    safe_job()
    schedule.every(INTERVAL_SECONDS).seconds.do(safe_job)
    print(f"Prediction service ready; checking every {INTERVAL_SECONDS}s", flush=True)
    while True:
        schedule.run_pending()
        time.sleep(1)


if __name__ == "__main__":
    main()
