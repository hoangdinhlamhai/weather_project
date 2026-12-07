import calendar
import os
import sys
import time
from datetime import date, datetime, timedelta, timezone

import requests
from psycopg2.extras import execute_values

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from common.weather_db import get_conn
from data_ingestion_service.sample_data import build_sample_hourly


LAT = float(os.getenv("WEATHER_LATITUDE", "16.0678"))
LON = float(os.getenv("WEATHER_LONGITUDE", "108.2208"))
START_YEAR = int(os.getenv("HISTORY_START_YEAR", "2019"))
REALTIME_INTERVAL = int(os.getenv("REALTIME_INTERVAL_SECONDS", "300"))
ARCHIVE_BASE = "https://archive-api.open-meteo.com/v1/archive"
FORECAST_BASE = "https://api.open-meteo.com/v1/forecast"
HOURLY_PARAMS = ",".join(
    [
        "temperature_2m",
        "relative_humidity_2m",
        "dew_point_2m",
        "rain",
        "weather_code",
        "surface_pressure",
        "cloud_cover",
        "wind_speed_10m",
        "wind_direction_10m",
        "sunshine_duration",
        "wind_gusts_10m",
        "soil_moisture_0_to_7cm",
        "soil_temperature_0_to_7cm",
    ]
)


def http_get(url: str, timeout: int = 30, retries: int = 3) -> requests.Response:
    for attempt in range(1, retries + 1):
        try:
            response = requests.get(url, timeout=timeout)
            response.raise_for_status()
            return response
        except requests.RequestException as exc:
            print(f"Request failed ({attempt}/{retries}): {exc}", flush=True)
            if attempt == retries:
                raise
            time.sleep(2**attempt)
    raise RuntimeError("Request retry loop ended unexpectedly")


def insert_rows(hourly: dict, source: str) -> int:
    times = hourly.get("time", [])
    if not times:
        return 0

    columns = [
        "temperature_2m",
        "relative_humidity_2m",
        "dew_point_2m",
        "rain",
        "weather_code",
        "surface_pressure",
        "cloud_cover",
        "wind_speed_10m",
        "wind_direction_10m",
        "wind_gusts_10m",
        "sunshine_duration",
        "soil_moisture_0_to_7cm",
        "soil_temperature_0_to_7cm",
    ]
    rows = []
    for index, timestamp in enumerate(times):
        values = []
        for key in columns:
            source_values = hourly.get(key)
            values.append(source_values[index] if source_values and index < len(source_values) else None)
        rows.append((timestamp, *values[:4], values[4], *values[5:], source))

    sql = """
        INSERT INTO weather.weather_raw (
            time_utc, temperature_2m, humidity_2m, dew_point_2m, rain,
            weather_code, surface_pressure, cloud_cover, wind_speed_10m,
            wind_dir_10m, wind_gusts_10m, sunshine_duration, soil_moisture,
            soil_temperature, source
        ) VALUES %s
        ON CONFLICT (time_utc) DO NOTHING
    """
    connection = get_conn()
    try:
        with connection.cursor() as cursor:
            execute_values(cursor, sql, rows, page_size=len(rows))
            inserted = cursor.rowcount
        connection.commit()
        print(f"Inserted {inserted} new rows from {source} ({len(rows)} received)", flush=True)
        return inserted
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def fetch_archive(start_date: date, end_date: date) -> int:
    params = {
        "latitude": LAT,
        "longitude": LON,
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
        "hourly": HOURLY_PARAMS,
        "timezone": "UTC",
    }
    response = http_get(requests.Request("GET", ARCHIVE_BASE, params=params).prepare().url, timeout=40)
    data = response.json()
    if "hourly" not in data:
        print(f"No hourly archive rows for {start_date} through {end_date}", flush=True)
        return 0
    return insert_rows(data["hourly"], "open-meteo-archive")


def run_backfill() -> int:
    total = 0
    today = date.today()
    last_archive = today - timedelta(days=1)
    for year in range(START_YEAR, today.year + 1):
        for month in range(1, 13):
            start = date(year, month, 1)
            end = date(year, month, calendar.monthrange(year, month)[1])
            if end > last_archive:
                end = last_archive
            if start > end:
                break
            total += fetch_archive(start, end)
            if end == last_archive:
                break
    print(f"Archive backfill complete; inserted {total} rows", flush=True)
    return total


def fetch_realtime() -> int:
    params = {
        "latitude": LAT,
        "longitude": LON,
        "hourly": HOURLY_PARAMS,
        "timezone": "UTC",
        "past_days": 2,
        "forecast_days": 1,
    }
    url = requests.Request("GET", FORECAST_BASE, params=params).prepare().url
    data = http_get(url, timeout=20).json()
    hourly = data.get("hourly", {})
    now = datetime.now(timezone.utc)
    filtered = {key: [] for key in hourly}
    for index, value in enumerate(hourly.get("time", [])):
        timestamp = datetime.fromisoformat(value)
        if timestamp.tzinfo is None:
            timestamp = timestamp.replace(tzinfo=timezone.utc)
        if timestamp <= now:
            for key in filtered:
                filtered[key].append(hourly[key][index])
    return insert_rows(filtered, "open-meteo-forecast")


def run_live_loop() -> None:
    try:
        run_backfill()
    except Exception as exc:
        print(f"Archive backfill failed; realtime ingestion will continue: {exc}", flush=True)

    while True:
        try:
            fetch_realtime()
        except Exception as exc:
            print(f"Realtime ingestion failed: {exc}", flush=True)
        time.sleep(REALTIME_INTERVAL)


def main() -> None:
    mode = os.getenv("DATA_MODE", "sample").strip().lower()
    if mode == "sample":
        insert_rows(build_sample_hourly(), "synthetic-demo")
        print("Sample mode ready; no external API calls will be made", flush=True)
        while True:
            time.sleep(3600)
    elif mode == "live":
        run_live_loop()
    else:
        raise ValueError("DATA_MODE must be either 'sample' or 'live'")


if __name__ == "__main__":
    main()
