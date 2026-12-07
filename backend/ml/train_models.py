"""Fetch a fixed weather history, train the models, and write evaluation evidence."""

import argparse
import calendar
import hashlib
import json
import pickle
from datetime import date, datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import requests
from sklearn.cluster import KMeans
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    mean_absolute_error,
    mean_squared_error,
    precision_score,
    r2_score,
    recall_score,
    silhouette_score,
)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler


LATITUDE = 16.0678
LONGITUDE = 108.2208
ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"
HOURLY_FIELDS = [
    "temperature_2m", "relative_humidity_2m", "dew_point_2m", "rain",
    "weather_code", "surface_pressure", "cloud_cover", "wind_speed_10m",
    "wind_gusts_10m", "sunshine_duration", "soil_moisture_0_to_7cm",
    "soil_temperature_0_to_7cm",
]
REGRESSION_FEATURES = [
    "temperature_2m_median", "humidity_2m_median", "dew_point_2m_median",
    "soil_moisture_median", "soil_temperature_median", "surface_pressure_median",
    "sunshine_duration_median",
]
WEATHER_FEATURES = [
    "rain_sum", "cloud_cover_mean", "humidity_2m_mean", "humidity_2m_min",
    "humidity_2m_max", "sunshine_duration_sum", "temperature_2m_mean",
    "temperature_2m_min", "temperature_2m_max", "surface_pressure_median",
    "soil_moisture_mean", "soil_temperature_mean",
]
CLUSTER_FEATURES = [
    "temperature_2m_mean", "temperature_2m_std", "humidity_2m_mean",
    "humidity_2m_std", "cloud_cover_mean", "cloud_cover_std",
    "wind_speed_10m_mean", "wind_gusts_10m_mean", "surface_pressure_mean",
    "surface_pressure_std", "sunshine_duration_sum", "rain_sum",
    "soil_moisture_mean", "soil_temperature_mean", "dew_point_2m_mean",
]
WEATHER_LABELS = {0: "clear", 1: "cloudy", 2: "rain", 3: "thunderstorm"}


def weather_class(code: float) -> int:
    if pd.isna(code):
        return 1
    code = int(code)
    if code >= 95:
        return 3
    if 51 <= code <= 67 or 80 <= code <= 82:
        return 2
    if code in (0, 1):
        return 0
    return 1


def fetch_hourly_data(start: date, end: date) -> pd.DataFrame:
    frames = []
    cursor = start.replace(day=1)
    while cursor <= end:
        month_end = date(cursor.year, cursor.month, calendar.monthrange(cursor.year, cursor.month)[1])
        request_start = max(start, cursor)
        request_end = min(end, month_end)
        params = {
            "latitude": LATITUDE,
            "longitude": LONGITUDE,
            "start_date": request_start.isoformat(),
            "end_date": request_end.isoformat(),
            "hourly": ",".join(HOURLY_FIELDS),
            "timezone": "UTC",
        }
        response = requests.get(ARCHIVE_URL, params=params, timeout=60)
        response.raise_for_status()
        payload = response.json()
        if "hourly" not in payload:
            raise RuntimeError(f"No hourly data returned for {request_start} through {request_end}")
        hourly = payload["hourly"]
        frame = pd.DataFrame(hourly)
        frames.append(frame)
        cursor = (cursor.replace(day=1) + pd.offsets.MonthBegin(1)).date()
    return pd.concat(frames, ignore_index=True)


def build_daily_frame(hourly: pd.DataFrame) -> pd.DataFrame:
    data = hourly.rename(
        columns={
            "relative_humidity_2m": "humidity_2m",
            "soil_moisture_0_to_7cm": "soil_moisture",
            "soil_temperature_0_to_7cm": "soil_temperature",
        }
    ).copy()
    data["time"] = pd.to_datetime(data["time"], utc=True)
    data["date"] = data["time"].dt.date
    data["weather_class"] = data["weather_code"].map(weather_class)

    daily = data.groupby("date").agg(
        temperature_2m_min=("temperature_2m", "min"),
        temperature_2m_mean=("temperature_2m", "mean"),
        temperature_2m_max=("temperature_2m", "max"),
        temperature_2m_std=("temperature_2m", "std"),
        temperature_2m_median=("temperature_2m", "median"),
        humidity_2m_min=("humidity_2m", "min"),
        humidity_2m_mean=("humidity_2m", "mean"),
        humidity_2m_max=("humidity_2m", "max"),
        humidity_2m_std=("humidity_2m", "std"),
        humidity_2m_median=("humidity_2m", "median"),
        cloud_cover_mean=("cloud_cover", "mean"),
        cloud_cover_std=("cloud_cover", "std"),
        cloud_cover_median=("cloud_cover", "median"),
        dew_point_2m_mean=("dew_point_2m", "mean"),
        dew_point_2m_median=("dew_point_2m", "median"),
        wind_speed_10m_mean=("wind_speed_10m", "mean"),
        wind_gusts_10m_mean=("wind_gusts_10m", "mean"),
        surface_pressure_mean=("surface_pressure", "mean"),
        surface_pressure_std=("surface_pressure", "std"),
        surface_pressure_median=("surface_pressure", "median"),
        sunshine_duration_sum=("sunshine_duration", "sum"),
        sunshine_duration_median=("sunshine_duration", "median"),
        rain_sum=("rain", "sum"),
        rain_median=("rain", "median"),
        soil_moisture_mean=("soil_moisture", "mean"),
        soil_moisture_median=("soil_moisture", "median"),
        soil_temperature_mean=("soil_temperature", "mean"),
        soil_temperature_median=("soil_temperature", "median"),
        weather_class=("weather_class", "max"),
        observation_count=("temperature_2m", "count"),
    )
    daily.index = pd.to_datetime(daily.index)
    daily = daily[daily["observation_count"] == 24].drop(columns="observation_count")
    daily["weather_type"] = daily["weather_class"].map(WEATHER_LABELS)
    return daily.sort_index()


def build_windows(frame: pd.DataFrame, feature_columns: list[str], window: int, target: str):
    samples = []
    targets = []
    target_dates = []
    values = frame[feature_columns].to_numpy(dtype=float)
    labels = frame[target].to_numpy()
    dates = frame.index
    for target_index in range(window, len(frame)):
        if (dates[target_index] - dates[target_index - window]).days != window:
            continue
        window_values = values[target_index - window : target_index]
        if not np.isfinite(window_values).all():
            continue
        if pd.isna(labels[target_index]):
            continue
        samples.append(window_values.reshape(-1))
        targets.append(labels[target_index])
        target_dates.append(dates[target_index])
    return np.asarray(samples), np.asarray(targets), pd.DatetimeIndex(target_dates)


def chronological_split(values, target, dates):
    split_index = int(len(values) * 0.8)
    if split_index <= 10 or len(values) - split_index < 2:
        raise ValueError("Not enough samples for a chronological 80/20 train/test split")
    return (
        values[:split_index], values[split_index:], target[:split_index], target[split_index:],
        dates[split_index - 1],
    )


def train_models(output_root: Path, start: date, end: date, refresh_data: bool) -> dict:
    data_dir = output_root / "backend" / "ml" / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    dataset_path = data_dir / "weather_daily_da_nang.csv"
    if dataset_path.exists() and not refresh_data:
        daily = pd.read_csv(dataset_path, index_col="date", parse_dates=True)
        daily["weather_type"] = daily["weather_type"].astype(str)
        daily["weather_class"] = daily["weather_class"].astype(int)
    else:
        hourly = fetch_hourly_data(start, end)
        daily = build_daily_frame(hourly)
        daily.to_csv(dataset_path, index_label="date", float_format="%.5f")

    dataset_hash = hashlib.sha256(dataset_path.read_bytes()).hexdigest()
    features = daily[CLUSTER_FEATURES].to_numpy(dtype=float)
    split_index = int(len(features) * 0.8)
    if split_index <= 10 or len(features) - split_index < 2:
        raise ValueError("Not enough complete daily rows to evaluate models")

    model_dir = output_root / "backend" / "prediction_service" / "models"
    cluster_dir = output_root / "backend" / "clustering_service" / "models"
    model_dir.mkdir(parents=True, exist_ok=True)
    cluster_dir.mkdir(parents=True, exist_ok=True)

    metrics = {
        "source": "Open-Meteo Historical Weather API (ERA5 archive)",
        "attribution": "Open-Meteo, CC BY 4.0",
        "coordinates": {"latitude": LATITUDE, "longitude": LONGITUDE},
        "period": {"start": str(daily.index.min().date()), "end": str(daily.index.max().date())},
        "complete_daily_rows": len(daily),
        "dataset_sha256": dataset_hash,
        "split": "chronological 80/20; oldest rows train, newest rows test",
        "models": {},
    }

    temp_x, temp_y, temp_dates = build_windows(daily, REGRESSION_FEATURES, 7, "temperature_2m_median")
    temp_train_x, temp_test_x, temp_train_y, temp_test_y, temp_cutoff = chronological_split(temp_x, temp_y, temp_dates)
    temp_model = RandomForestRegressor(
        n_estimators=300, max_depth=12, min_samples_leaf=2, random_state=42, n_jobs=-1
    )
    temp_model.fit(temp_train_x, temp_train_y)
    temp_prediction = temp_model.predict(temp_test_x)
    metrics["models"]["temperature"] = {
        "window_days": 7,
        "features_per_day": REGRESSION_FEATURES,
        "train_samples": len(temp_train_y),
        "test_samples": len(temp_test_y),
        "test_target_start": str(temp_dates[len(temp_train_y)].date()),
        "split_cutoff": str(temp_cutoff.date()),
        "mae_celsius": float(mean_absolute_error(temp_test_y, temp_prediction)),
        "rmse_celsius": float(np.sqrt(mean_squared_error(temp_test_y, temp_prediction))),
        "r2": float(r2_score(temp_test_y, temp_prediction)),
    }
    with (model_dir / "model_test_temperature.pkl").open("wb") as output:
        pickle.dump(temp_model, output)

    weather_x, weather_y, weather_dates = build_windows(daily, WEATHER_FEATURES, 10, "weather_class")
    weather_train_x, weather_test_x, weather_train_y, weather_test_y, weather_cutoff = chronological_split(
        weather_x, weather_y, weather_dates
    )
    weather_model = RandomForestClassifier(
        n_estimators=300, max_depth=12, min_samples_leaf=2, class_weight="balanced",
        random_state=42, n_jobs=-1,
    )
    weather_model.fit(weather_train_x, weather_train_y)
    weather_prediction = weather_model.predict(weather_test_x)
    all_labels = sorted(WEATHER_LABELS)
    test_supported_labels = sorted(int(label) for label in np.unique(weather_test_y))
    trained_labels = [int(label) for label in weather_model.classes_]
    metrics["models"]["weather_type"] = {
        "window_days": 10,
        "features_per_day": WEATHER_FEATURES,
        "labels": WEATHER_LABELS,
        "train_samples": len(weather_train_y),
        "test_samples": len(weather_test_y),
        "train_class_support": {
            WEATHER_LABELS[label]: int(np.count_nonzero(weather_train_y == label))
            for label in all_labels
        },
        "test_class_support": {
            WEATHER_LABELS[label]: int(np.count_nonzero(weather_test_y == label))
            for label in all_labels
        },
        "trained_labels": {str(label): WEATHER_LABELS[label] for label in trained_labels},
        "labels_not_observed_in_test": [WEATHER_LABELS[label] for label in all_labels if label not in test_supported_labels],
        "test_target_start": str(weather_dates[len(weather_train_y)].date()),
        "split_cutoff": str(weather_cutoff.date()),
        "accuracy": float(accuracy_score(weather_test_y, weather_prediction)),
        "macro_precision_all_labels": float(precision_score(
            weather_test_y, weather_prediction, labels=all_labels, average="macro", zero_division=0
        )),
        "macro_recall_all_labels": float(recall_score(
            weather_test_y, weather_prediction, labels=all_labels, average="macro", zero_division=0
        )),
        "macro_f1_all_labels": float(f1_score(
            weather_test_y, weather_prediction, labels=all_labels, average="macro", zero_division=0
        )),
        "macro_f1_test_supported_labels": float(f1_score(
            weather_test_y, weather_prediction, labels=test_supported_labels, average="macro", zero_division=0
        )),
        "weighted_f1": float(f1_score(weather_test_y, weather_prediction, average="weighted", zero_division=0)),
        "confusion_matrix_labels": [WEATHER_LABELS[label] for label in all_labels],
        "confusion_matrix": confusion_matrix(weather_test_y, weather_prediction, labels=all_labels).tolist(),
        "class_report": classification_report(
            weather_test_y, weather_prediction, labels=all_labels,
            target_names=[WEATHER_LABELS[label] for label in all_labels],
            output_dict=True, zero_division=0,
        ),
    }
    with (model_dir / "model_weather_type.pkl").open("wb") as output:
        pickle.dump(weather_model, output)

    cluster_model = Pipeline(
        [
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
            ("kmeans", KMeans(n_clusters=5, n_init=10, random_state=42)),
        ]
    )
    cluster_model.fit(features[:split_index])
    cluster_test = features[split_index:]
    cluster_ids = cluster_model.predict(cluster_test)
    cluster_scaled = cluster_model.named_steps["scaler"].transform(
        cluster_model.named_steps["imputer"].transform(cluster_test)
    )
    unique_ids = np.unique(cluster_ids)
    silhouette = (
        float(silhouette_score(cluster_scaled, cluster_ids))
        if 1 < len(unique_ids) < len(cluster_ids)
        else None
    )
    label_map = {cluster_id: f"Cluster {cluster_id + 1}" for cluster_id in range(5)}
    cluster_artifact = {
        "pipeline": cluster_model,
        "feature_cols": CLUSTER_FEATURES,
        "cluster_label_map": label_map,
    }
    joblib.dump(cluster_artifact, cluster_dir / "clustering_model.pkl")
    metrics["models"]["clustering"] = {
        "features": CLUSTER_FEATURES,
        "clusters": label_map,
        "train_samples": split_index,
        "test_samples": len(cluster_test),
        "silhouette_score": silhouette,
    }

    generated_at = datetime.now(timezone.utc).isoformat()
    metrics["generated_at_utc"] = generated_at
    metrics_path = output_root / "backend" / "ml" / "model_metrics.json"
    metrics_path.write_text(json.dumps(metrics, indent=2, ensure_ascii=False), encoding="utf-8")
    metadata = {
        "version": f"{start.isoformat()}-{end.isoformat()}-da-nang-v1",
        "trained_at_utc": generated_at,
        "training_source": metrics["source"],
        "dataset_sha256": dataset_hash,
        "dataset_period": metrics["period"],
        "python": "3.11",
        "scikit_learn": "1.7.2",
        "temperature": metrics["models"]["temperature"],
        "weather_type": {
            **metrics["models"]["weather_type"],
            "labels": {str(label): WEATHER_LABELS[label] for label in trained_labels},
        },
    }
    (model_dir / "model_metadata.json").write_text(
        json.dumps(metadata, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    cluster_metadata = {
        "version": metadata["version"],
        "trained_at_utc": generated_at,
        "training_source": metrics["source"],
        "dataset_sha256": dataset_hash,
        "dataset_period": metrics["period"],
        "scikit_learn": "1.7.2",
        "features": CLUSTER_FEATURES,
        "evaluation": metrics["models"]["clustering"],
    }
    (cluster_dir / "model_metadata.json").write_text(
        json.dumps(cluster_metadata, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return metrics


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start-date", type=date.fromisoformat, default=date(2021, 1, 1))
    parser.add_argument("--end-date", type=date.fromisoformat, default=date(2025, 11, 30))
    parser.add_argument("--output-root", type=Path, default=Path.cwd())
    parser.add_argument("--refresh-data", action="store_true")
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    report = train_models(args.output_root, args.start_date, args.end_date, args.refresh_data)
    print(json.dumps(report, indent=2, ensure_ascii=False))
