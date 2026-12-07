---
phase: 1
title: Database and Runtime Foundation
status: completed
priority: P1
dependencies: []
---

# Phase 1: Database and Runtime Foundation

## Overview

Define a fresh database contract from the SQL used by all current services and make a clean local Compose startup reliable. Preserve the old bind-mounted data directory while the new schema and named volume are brought up.

## Requirements

- Functional: create the `weather` schema and raw, analysis, prediction, and cluster tables with keys, constraints, and indexes required by current reads and writes.
- Functional: initialize a fresh named PostgreSQL volume automatically and provide an explicit backup-first reset procedure.
- Non-functional: configuration is environment-based; credentials are not hardcoded in Python or committed as real secrets.
- Non-functional: application containers wait for PostgreSQL readiness and can recover from a transient startup delay.

## Architecture

PostgreSQL runs the initialization SQL on a new named volume. The schema is based on the service SQL: hourly raw observations keyed by timestamp; aggregated analysis keyed by period type and start; predictions keyed by target date/model run policy; and clusters keyed by date with `is_forecast` as a lifecycle marker, matching existing `ON CONFLICT (date)` writes. `weather_db.py` reads host, port, database, user, and password from environment. Compose uses a `pg_isready` healthcheck plus bounded connection retry. Existing `./docker/postgres-data` remains separate until the new volume is verified.

The current `schema.sql/` path is a directory with no schema file. Replace that empty directory with a root-level `schema.sql` file so the Compose initialization mount points to a file.

## Related Code Files

- Create: `schema.sql` — schema/table/index bootstrap, idempotent for a new database.
- Create: `.env.example` — safe local configuration template.
- Modify: `.gitignore` — ignore local secrets and generated database artifacts.
- Modify: `docker-compose.yml` — new named volume, schema mount, healthcheck, dependency readiness, and explicit service configuration.
- Modify: `backend/common/weather_db.py` — environment-based connection settings and bounded connection behavior.
- Modify: `backend/config.env` — remove or replace committed connection secrets with safe documented local config, as appropriate.
- Delete: empty `schema.sql/` directory — required to create the SQL file at that path.

## Implementation Steps

1. Inventory every SQL column, type, key, conflict clause, and query in ingestion, analysis, prediction, clustering, and API services.
2. Define schema tables and constraints. Include date/period uniqueness, raw timestamp uniqueness, and indexes supporting range reads and latest forecasts.
3. Replace the empty `schema.sql/` directory with the schema bootstrap file and confirm the Compose mount resolves to a file.
4. Add a new named volume and DB readiness check. Do not remove or overwrite `docker/postgres-data` during normal startup.
5. Move DB settings to environment variables and add an example file with no active secret values.
6. Add an explicit reset/backup procedure for demo data; require a visible confirmation for destructive volume removal.
7. Build and start PostgreSQL/API against the fresh database, then inspect schema objects and connection logs.

## Success Criteria

- [x] A clean named volume creates all required tables and indexes from `schema.sql`.
- [x] Every existing service SQL statement references a defined column and compatible type.
- [x] PostgreSQL health is required before dependent services start; transient connection retry is bounded.
- [x] The old `docker/postgres-data` directory remains untouched until user-reviewed migration/reset.
- [x] No real DB password is required in committed files.
- [x] The documented reset path is explicit and includes backup guidance.

## Risk Assessment

The schema is inferred from code, so incomplete column inventory can cause runtime failures. Cross-check every insert/select and conflict target before starting workers. Volume changes can hide existing data; use a new volume name and verify the old directory remains intact. Do not auto-delete data as part of `docker compose up`.
