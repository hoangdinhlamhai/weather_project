---
title: Weather Project Portfolio Readiness
description: >-
  Make the weather data and ML pipeline reproducible from a fresh database, then
  expose it through the API and a minimal dashboard.
status: completed
priority: P1
branch: feat/pad
tags:
  - backend
  - database
  - api
  - frontend
  - infra
blockedBy: []
blocks: []
created: '2026-12-06'
createdBy: 'ck:plan'
source: skill
---

# Weather Project Portfolio Readiness

## Overview

Rebuild the local database schema from the queries used by the existing services, then make the data and ML pipeline reproducible and demonstrable. Preserve Python, PostgreSQL, FastAPI, and Docker Compose. The frontend is a single-page dashboard with no user accounts or cloud deployment.

The database work creates a new named Docker volume and a fresh schema bootstrap. Existing `docker/postgres-data` is left intact until the new setup is verified. Any later reset of persisted data must use an explicit command and backup guidance.

## Goals and acceptance criteria

- A fresh Compose database initializes all tables, constraints, and indexes required by the services.
- PostgreSQL readiness is checked before dependent services start; database settings come from environment configuration.
- A deterministic sample-data path works without Open-Meteo access; live ingestion remains available as a separate mode.
- Analysis and ML code use explicit, validated feature contracts. Missing features never silently become zeros.
- Model artifacts load with pinned compatible dependencies and have documented provenance, evaluation data, metrics, and limitations. If existing artifacts cannot be validated, the plan gates any replacement on reproducible training/evaluation.
- The API returns historical analysis, prediction, clustering, and health information with stable JSON contracts.
- A single-page dashboard displays API-backed history and prediction results, including loading, empty, and error states.
- README instructions let a reviewer build, start, inspect, reset, and troubleshoot the project without undocumented local files.

## Scope

In scope: fresh PostgreSQL schema/bootstrap, environment config, Compose readiness, sample/live data modes, reliable aggregation and inference, API, minimal dashboard, model evaluation documentation, README, and local smoke validation.

Out of scope: cloud deployment, authentication, multi-page product UI, production observability, and new model training unless the checked-in artifacts fail the provenance/compatibility/evaluation gate.

## Key decisions

- Replace the currently empty `schema.sql/` directory with a real root-level SQL initialization file. Derive its columns from all service queries and writes. The cluster table uses `date` as its unique key, matching current `ON CONFLICT (date)` statements; `is_forecast` records whether the row is forecast or observed.
- Use a new named Compose volume for the fresh schema so the existing `docker/postgres-data` remains available during transition. Document a backup-first, explicit reset path; never make normal startup delete persisted data.
- Keep PostgreSQL access on `psycopg2`, but read connection settings from environment variables.
- Use a small static HTML/CSS/JavaScript dashboard served by Nginx and reverse-proxy API requests to FastAPI. This avoids a missing Node build setup and keeps browser API calls same-origin.
- Treat model feature names/order, model version, input windows, target definition, and evaluation split as explicit contracts.

## Phases

| Phase | Name | Status |
|-------|------|--------|
| 1 | [Database and Runtime Foundation](./phase-01-database-and-runtime-foundation.md) | Completed |
| 2 | [Data and ML Reliability](./phase-02-data-and-ml-reliability.md) | Completed |
| 3 | [API and Minimal Dashboard](./phase-03-api-and-minimal-dashboard.md) | Completed |
| 4 | [Documentation and End-to-End Validation](./phase-04-documentation-and-end-to-end-validation.md) | Completed |

## Dependencies

No other plans block this work. Phases are sequential: phase 1 establishes the database/runtime contract; phase 2 depends on it; phase 3 consumes the stable API; phase 4 validates and documents the assembled project.

## Risks and boundaries

- Schema definitions must be reconstructed from current SQL because the repository's `schema.sql` is an empty directory.
- Existing database state may be useful; keep it untouched until the new volume is validated.
- Pickle files do not prove model quality or training provenance. Do not publish unsupported accuracy claims.
- Open-Meteo availability must not be required for the local demo path.
- Scope stays local and portfolio-focused; do not add authentication, deployment, or unrelated analytics.

## Source context

- Approved design: [Weather Project Readiness Brainstorm](../reports/261206-1803-weather-project-brainstorm.md)
- Main code areas: `docker-compose.yml`, `backend/common/weather_db.py`, `backend/data_ingestion_service/`, `backend/data_analysis_service/`, `backend/prediction_service/`, `backend/clustering_service/`, `backend/database_api_service/`, `frontend/`

## Completion evidence

- `docker compose build` and `docker compose config --quiet` passed; all seven services run, with PostgreSQL, API, and frontend healthy.
- API readiness, history, prediction, clustering, Nginx static serving, and same-origin proxy checks passed. Invalid query values return HTTP 422.
- Completeness audit found zero incomplete analysis rows: 76 days, 10 full weeks, and 2 full months; partial periods were removed.
- Gap-window check, JavaScript syntax check, and independent tester/code review passed.
- Dashboard weather contract uses `rain_sum` (period total in mm). This intentionally replaces the earlier ambiguous `rain` response field.
- Existing `docker/postgres-data` was preserved; the running stack uses `weather-postgres-data-v2`.
