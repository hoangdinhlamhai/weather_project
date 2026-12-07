"""Assign a cluster to each complete historical daily analysis row."""

import os
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import schedule

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from common.weather_db import get_conn


MODEL_PATH = Path(__file__).resolve().parent / "models" / "clustering_model.pkl"
INTERVAL_SECONDS = int(os.getenv("CLUSTERING_INTERVAL_SECONDS", "30"))
model_obj = joblib.load(MODEL_PATH)
pipeline = model_obj["pipeline"]
feature_cols = model_obj["feature_cols"]
cluster_label_map = model_obj["cluster_label_map"]
if not feature_cols or any(not re.fullmatch(r"[a-zA-Z_][a-zA-Z0-9_]*", col) for col in feature_cols):
    raise ValueError("Clustering artifact contains invalid feature column names")


def classify_day(feature_dict: dict) -> tuple[int, str]:
    missing = [column for column in feature_cols if feature_dict.get(column) is None]
    if missing:
        raise ValueError(f"Missing clustering features: {', '.join(missing)}")
    values = np.asarray([[feature_dict[column] for column in feature_cols]], dtype=float)
    if not np.isfinite(values).all():
        raise ValueError("Clustering features contain non-finite values")
    cluster_id = int(pipeline.predict(values)[0])
    return cluster_id, str(cluster_label_map.get(cluster_id, f"Cluster {cluster_id + 1}"))


def cluster_past_days() -> int:
    connection = get_conn()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT wa.period_start
                FROM weather.weather_analysis wa
                WHERE wa.period_type = 'day'
                  AND NOT EXISTS (
                    SELECT 1 FROM weather.weather_cluster wc
                    WHERE wc.date = wa.period_start AND wc.is_forecast = FALSE
                  )
                ORDER BY wa.period_start
                """
            )
            dates = [row[0] for row in cursor.fetchall()]
            if not dates:
                return 0

            cursor.execute(
                f"""
                SELECT period_start, {', '.join(feature_cols)}
                FROM weather.weather_analysis
                WHERE period_type = 'day' AND period_start = ANY(%s)
                ORDER BY period_start
                """,
                (dates,),
            )
            rows = cursor.fetchall()
            classified = 0
            for row in rows:
                day, *values = row
                feature_dict = dict(zip(feature_cols, values))
                cluster_id, label = classify_day(feature_dict)
                cursor.execute(
                    """
                    INSERT INTO weather.weather_cluster (date, cluster_id, cluster_label, is_forecast)
                    VALUES (%s, %s, %s, FALSE)
                    ON CONFLICT (date) DO UPDATE
                    SET cluster_id = EXCLUDED.cluster_id,
                        cluster_label = EXCLUDED.cluster_label,
                        is_forecast = FALSE,
                        created_at = CURRENT_TIMESTAMP
                    """,
                    (day, cluster_id, label),
                )
                classified += 1
        connection.commit()
        print(f"Clustered {classified} historical days", flush=True)
        return classified
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def safe_cluster() -> None:
    try:
        cluster_past_days()
    except Exception as exc:
        print(f"Clustering job failed: {exc}", flush=True)


def main() -> None:
    safe_cluster()
    schedule.every(INTERVAL_SECONDS).seconds.do(safe_cluster)
    print(f"Clustering service ready; checking every {INTERVAL_SECONDS}s", flush=True)
    while True:
        schedule.run_pending()
        time.sleep(1)


if __name__ == "__main__":
    main()
