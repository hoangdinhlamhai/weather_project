# Code and Data Contracts

## Service conventions

- Keep the Python services independently runnable through Docker Compose and read PostgreSQL configuration from environment variables.
- Use parameterized SQL for values; SQL identifiers in dynamic queries must come from fixed allowlists.
- Ingestion is idempotent on `time_utc`; source rows are tagged as `synthetic-demo`, `open-meteo-archive`, or `open-meteo-forecast`.
- Scheduled jobs must be safe to rerun and log failures without terminating their service loop.

## Weather data rules

- Raw observation timestamps are UTC and hourly. A daily period is valid only with all 24 aligned hourly timestamps.
- Weekly, monthly, and yearly periods are emitted only when all expected hourly timestamps for the calendar period are present. Incomplete stored aggregates are removed and missing complete periods are recomputed.
- Model windows must use consecutive daily rows. Missing features or dates must not be replaced or bridged silently.
- `rain_sum` means total precipitation for the selected aggregation period, in millimeters. `rain_median` remains an internal aggregate and must not be presented as total rainfall.

## API response contracts

- `GET /weather` returns a list ordered oldest to newest with ISO date in `time`, numeric weather fields, and `rain_sum` as period precipitation total.
- Supported `groupby` values are `day`, `week`, `month`, and `year`; `limit` is bounded from 1 to 1,000. Invalid values return HTTP 422.
- `GET /predictions/latest` returns the latest stored prediction or JSON `null` when none exists.
- `GET /clusters` returns stored historical clusters; forecast rows are excluded unless requested.
- `/health` reports process liveness. `/ready` checks database connectivity.
- The `rain_sum` field intentionally supersedes the earlier `rain` response field. Clients must update if they consumed the old name.

## Local configuration

- Keep developer overrides in `.env`; commit only `.env.example` with non-secret defaults.
- The new database volume is `weather-postgres-data-v2`. Do not remove `docker/postgres-data` as part of normal development or startup.
- Build and run the stack with `docker compose up --build -d`; stop without deleting data using `docker compose down`.
