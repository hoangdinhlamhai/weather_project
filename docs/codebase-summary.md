# Codebase Summary

## Purpose

A portfolio-ready local weather pipeline and dashboard for Da Nang, built with Python, PostgreSQL, FastAPI, Docker Compose, and static HTML/CSS/JavaScript.

## Main areas

| Path | Contents |
|---|---|
| `backend/data_ingestion_service/` | Synthetic sample generator and optional Open-Meteo ingestion |
| `backend/data_analysis_service/` | Complete-period aggregation |
| `backend/prediction_service/` | Daily model inference and checked-in model artifacts |
| `backend/clustering_service/` | Historical cluster assignments |
| `backend/database_api_service/` | FastAPI routes and response models |
| `backend/common/weather_db.py` | Environment-based PostgreSQL connection with bounded retry |
| `backend/ml/` | Reproducible model training, evaluation metrics, and training dataset |
| `schema.sql` | Fresh database bootstrap |
| `frontend/` | Single-page dashboard and Nginx proxy configuration |
| `docker-compose.yml` | Local service topology, health checks, ports, and named volume |
| `README.md` | Setup, operations, reset instructions, model provenance, and limitations |

## Local entry points

- Dashboard: `http://localhost:3000`
- API docs: `http://localhost:8000/docs`
- API readiness: `http://localhost:8000/ready`
- PostgreSQL: `localhost:5433`

See the README for startup and troubleshooting commands.
