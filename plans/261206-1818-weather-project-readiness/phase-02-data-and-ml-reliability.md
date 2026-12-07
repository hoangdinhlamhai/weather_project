---
phase: 2
title: "Data and ML Reliability"
status: completed
priority: P1
dependencies: [1]
---

# Phase 2: Data and ML Reliability

## Overview

Make ingestion, aggregation, prediction, and clustering deterministic and safe to rerun. Validate the checked-in models and their feature contracts before using them as portfolio claims.

## Requirements

- Functional: offer a deterministic sample-data path for local demos and retain an explicit live Open-Meteo ingestion mode.
- Functional: aggregation and inference can be rerun without duplicate or inconsistent records.
- Functional: prediction and clustering reject incomplete or misordered input features; no missing feature is silently replaced with zero.
- Non-functional: model dependencies are pinned to versions compatible with the stored artifacts.
- Non-functional: model metrics are computed on a documented, time-aware holdout and reported with limitations.

## Architecture

Keep service boundaries. Ingestion loads either checked-in sample data or live API data into `weather_raw`; analysis computes completed day/week/month/year periods into `weather_analysis`; prediction reads documented windows and stores one result per target/model policy; clustering consumes only rows satisfying its declared model feature contract. Each stage logs row counts, skipped work, and clear errors.

Model audit is a gate: inspect serialized artifact metadata, expected columns and order, training provenance, label/target definitions, and library versions. If provenance or quality cannot be established, create a reproducible training/evaluation path from the available dataset before replacing or re-promoting the artifacts. Do not infer accuracy from the existence of `.pkl` files.

## Related Code Files

- Create: `backend/data_ingestion_service/data/sample_weather.csv` or a similarly small documented fixture.
- Create: `backend/prediction_service/model_metadata.json` — model version, features/order, target, window, training source, and evaluation reference.
- Create: `backend/clustering_service/model_metadata.json` — feature contract, label/profile meaning, and evaluation reference.
- Create: model training/evaluation script only if the current artifact gate fails.
- Modify: `backend/data_ingestion_service/ingestion_service.py` — explicit sample/live mode and idempotent loading.
- Modify: `backend/data_analysis_service/analysis_service.py` — stable period boundaries, complete-period rules, and conflict-safe writes.
- Modify: `backend/prediction_service/prediction_service_testy.py` — explicit model contract, idempotent forecast persistence, and insufficient-data behavior.
- Modify: `backend/clustering_service/clustering_service.py` — validate complete inputs and correct forecast feature generation.
- Modify: service `requirements.txt` files — pin tested compatible dependencies.
- Modify: service Dockerfiles only if needed to include fixtures/metadata and deterministic startup.

## Implementation Steps

1. Audit the model pickle metadata and current prediction/clustering feature lists against the analysis schema.
2. Define a single documented contract for feature names/order, observation windows, labels, target date, and missing-value handling.
3. Check provenance for the temperature, weather-type, and clustering models. If provenance/evaluation cannot be recovered, train/recreate them from a documented dataset and record reproducible metrics.
4. Add a deterministic demo dataset/load mode with at least 14 consecutive complete days so both current 7-day and 10-day input windows can run without external network access. Keep live backfill/realtime ingestion as an explicit alternative.
5. Make ingestion/aggregation idempotent. Prevent predictions from being inserted every schedule tick for the same target/model without a defined replacement policy.
6. Avoid aggregating incomplete current periods as final results, or mark/recompute them according to a clear policy.
7. Remove zero-filling for absent clustering features. Generate only valid features or skip future clustering with a clear status until valid forecast inputs exist.
8. Pin model-serving dependencies to versions confirmed compatible with artifact format.
9. Evaluate each model on a chronological holdout. Record regression metrics for temperature, appropriate classification metrics for weather type, and clustering metrics plus cluster profiles.
10. Run each service on the fresh schema and demo dataset; inspect row counts and logs at every stage.

## Success Criteria

- [x] The sample path populates the raw table without network access and can be repeated safely.
- [x] Analysis outputs are stable for daily/weekly/monthly/yearly periods and have no duplicate keys.
- [x] Prediction refuses insufficient history clearly and produces at most the documented records per target/model policy.
- [x] Model feature names/order and dependency versions are documented and checked at inference.
- [x] Clustering does not score incomplete forecast vectors as if they were real weather features.
- [x] Model metrics can be regenerated from documented inputs and evaluation steps; unsupported performance claims are removed.
- [x] Live ingestion can be enabled separately and logs upstream failures without corrupting prior data.

## Risk Assessment

Model provenance may be unavailable, requiring additional training work. Historical weather targets can leak information if random splits are used; use chronological splits. Open-Meteo outages must not block the sample path. Repeated scheduled jobs may create duplicates unless database uniqueness and upsert policies are explicit.
