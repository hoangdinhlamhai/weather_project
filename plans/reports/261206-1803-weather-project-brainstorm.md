---
title: Weather Project Readiness Brainstorm
date: 2026-12-06
status: design-approved
scope: backend-data-ml-first-with-minimal-frontend
---

# Weather Project Readiness Brainstorm

## Summary

The repository contains a useful weather data and ML service skeleton, but it is not currently a reproducible, end-to-end portfolio demo. The approved direction is to preserve the existing Python, PostgreSQL, FastAPI, and Docker Compose architecture; make the data and prediction pipeline dependable; and add only a small dashboard for demonstration. Implementation has not started.

## Problem-first analysis

### 1. Solution-jumping diagnosis

The request to make the backend/data/ML robust and keep the frontend minimal signals a need to present a working project in a CV. The repository currently has separate services and model artifacts, but no database schema file, no frontend application, no run guide, and no running containers. The risk is polishing visible UI before the underlying pipeline can produce trustworthy results.

### 2. Underlying problem

A reviewer cannot clone the project, start it from a clean environment, follow its data flow, and verify that the reported ML results are generated from valid inputs.

### 3. Assumptions to validate

| Assumption | Risk if wrong | Validation |
|---|---|---|
| The existing service split is worth preserving | More operational complexity than portfolio value | Build and run all services from a fresh Compose environment |
| The checked-in model artifacts match the code and available features | Inference may fail or silently produce meaningless output | Inspect artifact metadata, compare feature contracts, and run reproducible evaluation |
| Open-Meteo can be used during the demo | Network/API limits can make a live demo unreliable | Support a documented sample-data path and separately verify live ingestion |
| A minimal dashboard is enough to communicate the project | Reviewers may still be unable to understand the output | Show historical summaries, predictions, and data freshness in one screen |

### 4. Problem statement

- **Users/context:** The project author and a CV reviewer evaluating a local portfolio project.
- **Struggle:** The reviewer cannot start or verify the application and cannot see the intended weather analytics.
- **Cause:** Missing schema and frontend, incomplete startup readiness/configuration, unverified data/model contracts, and missing setup documentation.
- **Consequence:** Existing backend and ML work is difficult to demonstrate and may appear unfinished.
- **Success:** A clean local setup produces documented API and dashboard outputs from a traceable data pipeline, with ML results and metrics that can be reproduced.

### 5. Alternative problem framings

1. **Reproducibility problem:** prioritize a fresh-install Compose run, schema initialization, deterministic sample data, and a clear README.
2. **Trustworthy ML problem:** prioritize feature contracts, artifact/library compatibility, evaluation metrics, and valid forecast clustering; use API docs as the initial UI.
3. **Demonstration problem:** prioritize a concise dashboard and project narrative, with a smaller reliable data path behind it.

The approved design combines the first two and adds a minimal dashboard after the pipeline is reliable. Follow-up requirement: rebuild the schema from scratch on a separate named database volume, leaving existing persisted data untouched until the new setup is verified.

### 6. Evidence status

**Medium for implementation gaps, weak for model quality.** Repository inspection directly shows the empty `frontend` directory, missing frontend package manifest, empty `schema.sql` directory, disabled frontend Compose service, hardcoded DB connection, and absent README. Model performance and complete runtime behavior have not been validated.

### 7. Validation plan

- Inspect and define database tables from the SQL used by each service.
- Build the entire Compose stack from a clean database volume and document expected startup behavior.
- Exercise ingestion, aggregation, prediction, clustering, and API using sample data; verify row counts and feature completeness at each stage.
- Evaluate model artifacts on a documented holdout dataset and record appropriate metrics and limitations.
- Check the minimal dashboard against API responses, including empty/loading/error states.
- The direction should be reconsidered if the service split cannot be made reliable without a large rewrite, or if the supplied models cannot be validated or tied to their feature-generation process.

### 8. Stakeholder message

“The repo already has the main data and ML service pieces. I’m going to make the pipeline reproducible and verify the model inputs and outputs first, then add a small dashboard so a reviewer can see the result without hiding the engineering work.”

## Requirements and scope

### Expected output

A locally runnable portfolio project that preserves the existing service architecture, exposes weather data through the API, demonstrates predictions and clustering, includes a minimal dashboard, and explains setup and model evaluation in project documentation.

### Acceptance criteria

1. A documented Docker Compose command builds and starts the project from a clean database volume.
2. PostgreSQL initializes the required schema and dependent services wait for database readiness.
3. A deterministic sample-data path allows a demo without relying on a live external API; live Open-Meteo ingestion is also documented.
4. Data can be followed through ingestion, analysis, prediction, clustering, and API without missing required model features being silently replaced with zero.
5. Model artifacts load with pinned compatible dependencies; evaluation data, metrics, and limitations are documented.
6. A one-page dashboard fetches and displays historical weather and prediction outputs from the API.
7. README instructions describe prerequisites, startup, endpoints, architecture, data source, model evaluation, and troubleshooting.

### Scope boundaries

In scope: local Docker Compose, PostgreSQL schema and startup, backend configuration/API, data pipeline, ML input/output validation and evaluation documentation, one-page frontend, README.

Out of scope: cloud deployment, user accounts/authentication, multi-page product UI, production-scale observability, and retraining new models unless the current artifacts cannot be validated.

### Constraints and touchpoints

Preserve the current Python/PostgreSQL/FastAPI/Docker Compose stack and service layout unless feasibility work shows a blocker. Main touchpoints: `docker-compose.yml`, `schema.sql`, `backend/common/weather_db.py`, `backend/data_ingestion_service/`, `backend/data_analysis_service/`, `backend/prediction_service/`, `backend/clustering_service/`, `backend/database_api_service/`, and `frontend/`.

## Evaluated approaches

| Approach | Advantages | Costs and risks | Decision |
|---|---|---|---|
| Keep the existing service architecture and repair the full local pipeline | Reuses existing work; demonstrates data engineering, service boundaries, API, and ML | Requires careful schema, dependency, startup, and data-contract integration | **Approved** |
| Consolidate backend into fewer services | Fewer containers and simpler local operation | Requires restructuring and removes some of the architecture already present | Not selected |
| Backend/ML only, using API docs as the demo UI | Smallest scope and fastest route to a verifiable API | Less visual explanation of the results | Not selected as final target; useful interim milestone |

## Recommended design

Keep the current service boundaries and make local execution the quality bar. Define and initialize the database schema; move database settings to environment-based configuration; add readiness checks; make a deterministic sample-data run possible; align prediction and clustering feature contracts; pin compatible model dependencies; expose the necessary API responses; and add a single dashboard view for historical and predicted weather. Document the entire path and evaluation evidence so the project can be independently reproduced.

## Implementation considerations and risks

- **Schema recovery:** SQL statements imply a data model, but table definitions must be reconstructed and checked against every service query.
- **Model provenance:** Pickle artifacts alone do not establish training data, feature order, model quality, or compatibility. Preserve metadata and avoid presenting unsupported accuracy claims.
- **Forecast clustering:** Existing future clustering appears to fill unavailable features with zero; it needs a valid feature-generation path or should be excluded from displayed forecast claims.
- **External data:** Live ingestion depends on a network service; sample data is needed for reliable local demonstration.
- **Operational behavior:** Compose currently has no database health gate, and service startup may race database initialization.
- **Secrets/config:** Current database credentials are hardcoded; local configuration should be explicit and safe to publish.

## Success metrics and validation

- Fresh clone reaches healthy database, API, workers, and frontend using documented commands.
- Sample-data run returns non-empty historical API results and predictions without manual database edits.
- Every inference call uses the documented feature names, order, and completeness rules.
- Model metrics can be regenerated from documented data and evaluation steps.
- Dashboard visibly presents API-backed history and forecast information and explains an empty or unavailable result.
- A reviewer can follow README instructions without private files or undocumented setup.

## Next steps

1. Create a phased implementation plan, beginning with schema and startup feasibility.
2. Define a sample-data and database-reset workflow.
3. Validate model feature contracts and artifact provenance before presenting ML claims.
4. Implement and verify the backend pipeline, then add the minimal dashboard and portfolio documentation.
