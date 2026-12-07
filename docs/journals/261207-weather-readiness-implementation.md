---
title: Weather project readiness implementation
date: 2026-12-07
tags: [weather, database, ml, api, frontend]
---

# Weather Project Readiness Implementation

## Context

The project needed a reproducible local run, a rebuilt database schema, validated data and ML flows, and a small frontend dashboard. The existing `docker/postgres-data` directory had to remain intact during the transition.

## What changed

- Added a PostgreSQL bootstrap schema and moved Compose to the separate named volume `weather-postgres-data-v2`.
- Added environment-based database settings and bounded connection retries.
- Made deterministic synthetic sample ingestion the local default; live Open-Meteo ingestion remains a separate mode.
- Tightened daily, weekly, monthly, and yearly aggregation so a period is stored only when all expected hourly timestamps are present and aligned. Existing incomplete aggregates are removed and missing complete periods are backfilled.
- Added repeatable training and evaluation for the model artifacts, including provenance, a chronological holdout, and recorded metrics.
- Added FastAPI history, prediction, clustering, and readiness endpoints, plus a static Nginx dashboard using a same-origin API proxy.
- Changed the weather response and dashboard to use `rain_sum` for total precipitation over the selected period.

## Decisions

The database rebuild uses a new named volume rather than reusing or deleting the old data directory. Synthetic data keeps the local demo independent from upstream availability and is labeled as demo data in the README. The dashboard stays small and consumes the API directly. Forecast clustering is skipped because the prediction pipeline does not produce the full feature vector that clustering needs.

## Verification

Docker Compose built and started all seven services. PostgreSQL, API, and frontend reported healthy. API readiness, history, prediction and cluster routes, frontend static serving, and same-origin proxy checks passed; invalid query values returned HTTP 422. The completeness audit found 76 full daily periods, 10 full weeks, and 2 full months, with no incomplete analysis records. JavaScript syntax and gap-safe training-window checks passed. Independent tester and code review found no blocker after the completeness and rainfall fixes.

## Model limits

Evaluation uses 1,795 complete daily rows from the Open-Meteo historical archive (2021-01-01 through 2025-11-30). The temperature holdout MAE is about 0.70 °C (R² about 0.92). Weather classification accuracy is about 0.85, but the holdout is heavily weighted toward rainy days, contains no clear or thunderstorm examples, and has macro F1 about 0.31 across all four labels. The clustering silhouette score is about 0.18, so cluster separation is weak. Predictions produced from the synthetic local demo are not real forecasts.

## Next

For a real-data run, select `DATA_MODE=live` and account for the Open-Meteo attribution terms. Any reset should target `weather-postgres-data-v2` only after backing up data that must be retained; `docker/postgres-data` remains untouched.
