from datetime import date, datetime
from typing import Literal

import psycopg2
from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel

from backend.common.weather_db import get_conn


app = FastAPI(
    title="Da Nang Weather Analytics API",
    description="Historical weather analysis, model predictions, and clustering results.",
    version="1.0.0",
)


class WeatherEntry(BaseModel):
    time: date
    temperature_2m: float | None
    humidity_2m: float | None
    dew_point_2m: float | None
    rain_sum: float | None
    soil_moisture_0_to_7cm: float | None
    soil_temperature_0_to_7cm: float | None
    cloud_cover: float | None
    wind_speed_10m: float | None
    surface_pressure: float | None


class PredictionEntry(BaseModel):
    predict_for_datetime: date
    temperature_pred: float
    weather_type_pred: str
    model_version: str
    predict_run_at: datetime


class ClusterEntry(BaseModel):
    date: date
    cluster_id: int
    cluster_label: str
    is_forecast: bool


class HealthEntry(BaseModel):
    status: str
    database: str | None = None


def _fetch_all(query: str, params: tuple = ()) -> list[tuple]:
    try:
        connection = get_conn()
        try:
            with connection.cursor() as cursor:
                cursor.execute(query, params)
                return cursor.fetchall()
        finally:
            connection.close()
    except psycopg2.Error as exc:
        raise HTTPException(status_code=503, detail="Database is unavailable") from exc


@app.get("/", response_model=HealthEntry)
def read_root():
    return {"status": "ok"}


@app.get("/health", response_model=HealthEntry)
def health():
    return {"status": "ok"}


@app.get("/ready", response_model=HealthEntry)
def readiness():
    _fetch_all("SELECT 1")
    return {"status": "ready", "database": "ok"}


@app.get("/weather", response_model=list[WeatherEntry])
def get_weather(
    groupby: Literal["day", "week", "month", "year"] = "day",
    limit: int = Query(default=180, ge=1, le=1000),
    start_date: date | None = None,
    end_date: date | None = None,
):
    if start_date and end_date and start_date > end_date:
        raise HTTPException(status_code=422, detail="start_date must be on or before end_date")
    rows = _fetch_all(
        """
        SELECT period_start, temperature_2m_median, humidity_2m_median,
               dew_point_2m_median, rain_sum, soil_moisture_median,
               soil_temperature_median, cloud_cover_median,
               wind_speed_10m_median, surface_pressure_median
        FROM weather.weather_analysis
        WHERE period_type = %s
          AND (%s::date IS NULL OR period_start >= %s)
          AND (%s::date IS NULL OR period_start <= %s)
        ORDER BY period_start DESC
        LIMIT %s
        """,
        (groupby, start_date, start_date, end_date, end_date, limit),
    )
    return [
        {
            "time": row[0],
            "temperature_2m": row[1],
            "humidity_2m": row[2],
            "dew_point_2m": row[3],
            "rain_sum": row[4],
            "soil_moisture_0_to_7cm": row[5],
            "soil_temperature_0_to_7cm": row[6],
            "cloud_cover": row[7],
            "wind_speed_10m": row[8],
            "surface_pressure": row[9],
        }
        for row in reversed(rows)
    ]


@app.get("/predictions", response_model=list[PredictionEntry])
def get_predictions(limit: int = Query(default=10, ge=1, le=100)):
    rows = _fetch_all(
        """
        SELECT predict_for_datetime, temperature_pred, weather_type_pred,
               model_version, predict_run_at
        FROM weather.weather_prediction
        ORDER BY predict_for_datetime DESC, predict_run_at DESC
        LIMIT %s
        """,
        (limit,),
    )
    return [
        {
            "predict_for_datetime": row[0],
            "temperature_pred": row[1],
            "weather_type_pred": row[2],
            "model_version": row[3],
            "predict_run_at": row[4],
        }
        for row in rows
    ]


@app.get("/predictions/latest", response_model=PredictionEntry | None)
def get_latest_prediction():
    rows = get_predictions(limit=1)
    return rows[0] if rows else None


@app.get("/clusters", response_model=list[ClusterEntry])
def get_clusters(
    limit: int = Query(default=90, ge=1, le=1000),
    include_forecast: bool = False,
):
    rows = _fetch_all(
        """
        SELECT date, cluster_id, cluster_label, is_forecast
        FROM weather.weather_cluster
        WHERE (%s OR is_forecast = FALSE)
        ORDER BY date DESC
        LIMIT %s
        """,
        (include_forecast, limit),
    )
    return [
        {"date": row[0], "cluster_id": row[1], "cluster_label": row[2], "is_forecast": row[3]}
        for row in rows
    ]
