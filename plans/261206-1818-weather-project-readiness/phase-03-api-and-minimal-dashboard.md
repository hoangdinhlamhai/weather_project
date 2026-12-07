---
phase: 3
title: "API and Minimal Dashboard"
status: completed
priority: P2
dependencies: [1, 2]
---

# Phase 3: API and Minimal Dashboard

## Overview

Expose validated pipeline outputs through stable endpoints and add a one-page portfolio dashboard. Keep the UI small and serve it from a static Nginx container with same-origin API proxying.

## Requirements

- Functional: API returns history by period, latest prediction, clustering results, and health/readiness state.
- Functional: dashboard displays observed weather and the latest valid prediction using API data.
- Functional: loading, empty database, unavailable prediction, and API error states are visible and understandable.
- Non-functional: response fields and date formats are documented and stable; API calls remain same-origin through the Nginx proxy.

## Architecture

Extend FastAPI with explicit response models and bounded queries. Add database-backed readiness separate from process liveness. Serve static HTML/CSS/JavaScript from Nginx; explicitly rewrite `/api/weather`, `/api/predictions`, `/api/clusters`, and `/api/health` to the corresponding FastAPI routes so browser CORS configuration is not the integration boundary. Use inline SVG for a small history chart if useful; avoid a frontend framework/build tool unless the existing project adds a clear need.

## Related Code Files

- Modify: `backend/database_api_service/api_service.py` — health, history, predictions, clustering, and response validation.
- Modify: `backend/database_api_service/requirements.txt` — only if response/schema dependencies are added.
- Create: `frontend/index.html` — dashboard layout and accessible content.
- Create: `frontend/styles.css` — responsive one-page presentation.
- Create: `frontend/app.js` — API fetch, chart rendering, and loading/empty/error states.
- Create: `frontend/nginx.conf` — static hosting and `/api/` reverse proxy.
- Modify: `frontend/DockerFile` — use a static Nginx image/build context; remove Node build assumptions.
- Modify: `docker-compose.yml` — enable frontend service and expose the documented local port.

## Implementation Steps

1. Define API response models and stable contracts for history, predictions, clusters, and health.
2. Add bounded pagination/range parameters where needed; validate `groupby` and return consistent error responses.
3. Ensure date/time serialization and empty results work with the fresh schema.
4. Add API health/readiness routes that distinguish app liveness from database availability.
5. Build a one-page dashboard with current/latest result, historical chart, period selector, and clear data freshness.
6. Add Nginx static serving and API reverse proxy; enable the frontend in Compose.
7. Verify all dashboard views against the deterministic sample dataset and API states.

## Success Criteria

- [x] API endpoints return documented JSON for history, predictions, clusters, and readiness.
- [x] Requests with invalid period/filter values return clear client errors rather than database errors.
- [x] Empty tables and no-yet-valid-prediction states are represented without server failures.
- [x] The dashboard shows API-backed historical and prediction data from a browser on the documented local port.
- [x] Dashboard loading, empty, error, and narrow-screen states are usable.
- [x] Frontend and API work through same-origin proxying in the Compose demo.

## Risk Assessment

The dashboard can mask missing backend data unless freshness and empty states are explicit. API payload changes can break chart rendering; define response shapes before UI work. Keep endpoints bounded so a long raw history cannot create unbounded responses.
