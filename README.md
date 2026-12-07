# Da Nang Weather Analytics

A local weather data pipeline and dashboard for Da Nang. It includes PostgreSQL, ingestion, period aggregation, temperature and weather-type prediction, historical clustering, a FastAPI API, and a small browser dashboard.

## Run locally

Requirements: Docker Desktop with Docker Compose.

```powershell
Copy-Item .env.example .env
docker compose up --build -d
```

Open the dashboard at <http://localhost:3000>. The API is at <http://localhost:8000>; interactive API docs are at <http://localhost:8000/docs>. PostgreSQL is exposed on port `5433` for local tools.

The default `DATA_MODE=sample` creates 75 days of clearly tagged synthetic hourly readings and needs no weather API key or internet access at runtime. These rows are for demonstrating the pipeline; predictions based on them are not real forecasts. To use live weather data, set `DATA_MODE=live` in `.env` and restart with `docker compose up -d --build ingestion_service`.

## Services and data flow

1. `ingestion_service` writes hourly observations to `weather.weather_raw`.
2. `analysis_service` rolls complete periods into daily, weekly, monthly, and yearly records in `weather.weather_analysis`.
3. `prediction_service` uses the checked-in temperature and weather-type models to predict the next day.
4. `clustering_service` groups historical daily records. Forecast rows are not clustered because the prediction model does not produce all clustering inputs.
5. `api_service` exposes history, predictions, clusters, and health routes. The Nginx frontend serves the dashboard and proxies `/api/` to the API.

## Database and configuration

`schema.sql` initializes the `weather` schema and tables on a fresh database. Compose uses the named volume `weather-postgres-data-v2`; the previous `docker/postgres-data` directory is left untouched. Connection settings can be overridden in `.env` (see `.env.example`). Do not commit `.env`.

The old data path and new named volume are separate. If you intentionally want to reset the new database, first back up any data you need, then run:

```powershell
# Plain SQL backup; adjust credentials if you changed them in .env.
docker compose exec -T postgres pg_dump -U weather -d weather_db > .\weather-db-backup.sql
docker compose down
# Destructive: removes the new named database volume and its contents.
docker volume rm weather-postgres-data-v2
docker compose up --build -d
```

This reset command targets `weather-postgres-data-v2`; it does not remove `docker/postgres-data`.

To stop the stack without deleting the database volume, run `docker compose down`.

## Model provenance and limits

Training can be reproduced with Docker and the checked-in daily dataset:

```powershell
docker compose run --rm --no-deps -v "${PWD}:/workspace" --workdir /workspace prediction_service python backend/ml/train_models.py --output-root /workspace
```

To download the archive again, add `--refresh-data`. Training uses Open-Meteo historical ERA5 archive data for coordinates 16.0678, 108.2208, derives complete daily rows, and uses a chronological 80/20 train/test split. See the [Historical Weather API](https://open-meteo.com/en/docs/historical-weather-api) and [Open-Meteo attribution and license](https://open-meteo.com/en/license); attribution is required under CC BY 4.0.

Metrics are in [`backend/ml/model_metrics.json`](backend/ml/model_metrics.json). On the checked-in dataset (2021-01-01 to 2025-11-30; 1,795 complete daily rows), the temperature model has test MAE about 0.70 °C and R² about 0.92. The weather-type test accuracy is about 0.85, but the test labels contain 298 rainy days and 59 cloudy days, with no clear or thunderstorm examples; macro F1 across all four labels is about 0.31. Treat that classifier as a demonstration, not a reliable general weather classifier. Clustering silhouette score is about 0.18, indicating weak separation in this evaluation. Synthetic demo predictions are especially not real-world forecasts.

## Inspect and troubleshoot

```powershell
docker compose ps
docker compose logs -f ingestion_service analysis_service prediction_service clustering_service api_service
docker compose logs -f frontend
```

Useful checks: `http://localhost:8000/ready`, `http://localhost:8000/weather?groupby=day&limit=5`, `http://localhost:8000/predictions/latest`, and `http://localhost:8000/clusters?limit=5`. The browser dashboard has its own loading, empty, and connection error states.

The `/weather` response uses `rain_sum` for total precipitation over the selected period (millimeters); it is not the median hourly rainfall value.
