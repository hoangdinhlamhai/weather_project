# System Architecture

## Overview

Da Nang Weather Analytics is a local Docker Compose application for ingesting weather observations, aggregating complete periods, running prediction and clustering jobs, and viewing results in a small browser dashboard.

## Components and data flow

| Component | Responsibility | Boundary |
|---|---|---|
| PostgreSQL | Stores raw, aggregate, prediction, and cluster records in schema `weather` | Named volume `weather-postgres-data-v2`; initialized by root `schema.sql` |
| Ingestion service | Loads synthetic demo readings (`DATA_MODE=sample`) or Open-Meteo readings (`live`) | `weather.weather_raw`; duplicate timestamps are ignored |
| Analysis service | Aggregates complete day/week/month/year periods | Rejects periods unless all expected, hour-aligned timestamps exist; removes stale incomplete aggregates and fills missing complete periods |
| Prediction service | Runs temperature and weather-type models over validated consecutive daily windows | One upserted result per target date and model version |
| Clustering service | Clusters historical daily analysis rows with complete model features | Does not cluster forecast rows because their complete feature vector is unavailable |
| FastAPI | Exposes health, readiness, history, predictions, and clusters | Port 8000; Nginx forwards same-origin `/api/` requests |
| Static dashboard | Displays current history, chart, forecast, recent readings, and clusters | Nginx port 3000; no frontend build framework |

Compose waits for the PostgreSQL health check before starting backend services. Database connections use environment configuration and bounded retries.

## Database contract

- `weather_raw`: hourly observations keyed by `time_utc`, tagged by source.
- `weather_analysis`: complete period aggregates keyed by `(period_type, period_start)`.
- `weather_prediction`: model output unique by `(predict_for_datetime, model_version)`.
- `weather_cluster`: historical cluster assignment keyed by date, with an `is_forecast` marker.

The older `docker/postgres-data` directory is kept separate from the current named volume. Normal startup does not remove either data path. See the root README before resetting the new volume.

## API contract

- `GET /health`: process liveness.
- `GET /ready`: database-backed readiness.
- `GET /weather?groupby=day|week|month|year&limit=...`: bounded period history.
- `GET /predictions` and `/predictions/latest`: saved model output.
- `GET /clusters`: historical cluster output; forecast rows are optional.

The weather response uses `rain_sum` for total precipitation in millimeters over the selected period. It intentionally replaces the earlier ambiguous `rain` field, which represented the hourly median. In-repository dashboard callers use `rain_sum`.

## Model evidence and limits

Training provenance, dataset fingerprint, features, chronological split, and metrics are recorded in `backend/ml/model_metrics.json` and model metadata files. Current checked-in evaluation uses 1,795 complete daily rows from 2021-01-01 through 2025-11-30.

- Temperature test MAE: about 0.70 °C; R²: about 0.92.
- Weather-type test accuracy: about 0.85, with macro F1 across all four labels about 0.31. The test set contains 298 rainy and 59 cloudy days and no clear or thunderstorm examples, so accuracy is not a general reliability claim.
- Clustering silhouette score: about 0.18, indicating weak separation.

The default dashboard uses synthetic readings for local demonstration. Predictions based on those readings are not real forecasts. Open-Meteo historical data attribution is documented in the README.
