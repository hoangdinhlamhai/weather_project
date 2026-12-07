import os
import sys
import time
from datetime import date, datetime, timedelta, timezone

import schedule

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from common.weather_db import get_conn


PERIODS = {
    "day": "1 day",
    "week": "1 week",
    "month": "1 month",
    "year": "1 year",
}
INTERVAL_SECONDS = int(os.getenv("ANALYSIS_INTERVAL_SECONDS", "30"))

AGGREGATE_COLUMNS = [
    "temperature_2m_min", "temperature_2m_mean", "temperature_2m_max",
    "temperature_2m_std", "temperature_2m_median", "humidity_2m_min",
    "humidity_2m_mean", "humidity_2m_max", "humidity_2m_std",
    "humidity_2m_median", "cloud_cover_min", "cloud_cover_mean",
    "cloud_cover_max", "cloud_cover_std", "cloud_cover_median",
    "dew_point_2m_mean", "dew_point_2m_median", "wind_speed_10m_mean",
    "wind_speed_10m_max", "wind_speed_10m_median", "wind_gusts_10m_mean",
    "wind_gusts_10m_max", "wind_gusts_10m_median", "surface_pressure_mean",
    "surface_pressure_std", "surface_pressure_median", "sunshine_duration_sum",
    "sunshine_duration_median", "rain_sum", "rain_median", "soil_moisture_mean",
    "soil_moisture_median", "soil_temperature_mean", "soil_temperature_median",
    "weather_type",
]

AGGREGATES = """
    MIN(temperature_2m), AVG(temperature_2m), MAX(temperature_2m),
    STDDEV_POP(temperature_2m), PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY temperature_2m),
    MIN(humidity_2m), AVG(humidity_2m), MAX(humidity_2m), STDDEV_POP(humidity_2m),
    PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY humidity_2m),
    MIN(cloud_cover), AVG(cloud_cover), MAX(cloud_cover), STDDEV_POP(cloud_cover),
    PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY cloud_cover),
    AVG(dew_point_2m), PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY dew_point_2m),
    AVG(wind_speed_10m), MAX(wind_speed_10m),
    PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY wind_speed_10m),
    AVG(wind_gusts_10m), MAX(wind_gusts_10m),
    PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY wind_gusts_10m),
    AVG(surface_pressure), STDDEV_POP(surface_pressure),
    PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY surface_pressure),
    SUM(COALESCE(sunshine_duration, 0)),
    PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY sunshine_duration),
    SUM(COALESCE(rain, 0)), PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY rain),
    AVG(soil_moisture), PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY soil_moisture),
    AVG(soil_temperature), PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY soil_temperature),
    CASE
        WHEN SUM(COALESCE(rain, 0)) > 0 AND AVG(COALESCE(cloud_cover, 0)) > 60 THEN 'rainy'
        WHEN AVG(COALESCE(cloud_cover, 0)) < 20 THEN 'clear'
        WHEN AVG(COALESCE(cloud_cover, 0)) < 60 THEN 'partly_cloudy'
        ELSE 'cloudy'
    END
"""


def _period_start(value: date, period_type: str) -> date:
    if period_type == "day":
        return value
    if period_type == "week":
        return value - timedelta(days=value.weekday())
    if period_type == "month":
        return value.replace(day=1)
    return value.replace(month=1, day=1)


def _latest_complete_period(max_timestamp: datetime, period_type: str) -> date:
    latest_complete_day = max_timestamp.date()
    # The aggregate query also verifies every expected hourly timestamp in the
    # entire period; this boundary only avoids scanning a still-open period.
    if max_timestamp.hour < 23:
        latest_complete_day -= timedelta(days=1)

    candidate = _period_start(latest_complete_day, period_type)
    if period_type == "week" and latest_complete_day.weekday() != 6:
        candidate -= timedelta(days=7)
    elif period_type == "month":
        next_month = (latest_complete_day.replace(day=1) + timedelta(days=32)).replace(day=1)
        if latest_complete_day != next_month - timedelta(days=1):
            candidate = (candidate - timedelta(days=1)).replace(day=1)
    elif period_type == "year" and (latest_complete_day.month, latest_complete_day.day) != (12, 31):
        candidate = candidate.replace(year=candidate.year - 1)
    return candidate


def compute_period_analysis(period_type: str) -> int:
    if period_type not in PERIODS:
        raise ValueError(f"Unsupported period type: {period_type}")

    connection = get_conn()
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT min(time_utc)::date, max(time_utc) FROM weather.weather_raw")
            min_raw_date, max_raw_timestamp = cursor.fetchone()
            if min_raw_date is None or max_raw_timestamp is None:
                return 0

            end_period = _latest_complete_period(max_raw_timestamp, period_type)
            cursor.execute(
                """
                DELETE FROM weather.weather_analysis AS a
                WHERE a.period_type = %s
                  AND NOT EXISTS (
                    SELECT 1
                    FROM weather.weather_raw r
                    WHERE date_trunc(a.period_type, r.time_utc)::date = a.period_start
                    GROUP BY date_trunc(a.period_type, r.time_utc)
                    HAVING COUNT(*) = (
                        EXTRACT(EPOCH FROM (
                            date_trunc(a.period_type, MIN(r.time_utc))
                            + CASE a.period_type
                                WHEN 'day' THEN interval '1 day'
                                WHEN 'week' THEN interval '1 week'
                                WHEN 'month' THEN interval '1 month'
                                WHEN 'year' THEN interval '1 year'
                              END
                            - date_trunc(a.period_type, MIN(r.time_utc))
                        )) / 3600
                    )
                    AND COUNT(*) FILTER (
                        WHERE r.time_utc = date_trunc('hour', r.time_utc)
                    ) = COUNT(*)
                  )
                """,
                (period_type,),
            )
            cursor.execute(
                """
                SELECT MIN(candidate.period_start)
                FROM (
                    SELECT date_trunc(%s, time_utc)::date AS period_start,
                           MIN(time_utc) AS first_timestamp,
                           COUNT(*) AS hour_count,
                           COUNT(*) FILTER (
                               WHERE time_utc = date_trunc('hour', time_utc)
                           ) AS aligned_hour_count
                    FROM weather.weather_raw
                    GROUP BY 1
                ) AS candidate
                WHERE candidate.period_start <= %s
                  AND candidate.hour_count = candidate.aligned_hour_count
                  AND candidate.hour_count = (
                    EXTRACT(EPOCH FROM (
                        date_trunc(%s, candidate.first_timestamp)
                        + %s::interval
                        - date_trunc(%s, candidate.first_timestamp)
                    )) / 3600
                  )
                  AND NOT EXISTS (
                    SELECT 1 FROM weather.weather_analysis a
                    WHERE a.period_type = %s
                      AND a.period_start = candidate.period_start
                  )
                """,
                (
                    period_type,
                    end_period,
                    period_type,
                    PERIODS[period_type],
                    period_type,
                    period_type,
                ),
            )
            earliest_missing_period = cursor.fetchone()[0]
            cursor.execute(
                "SELECT max(period_start) FROM weather.weather_analysis WHERE period_type = %s",
                (period_type,),
            )
            last_period = cursor.fetchone()[0]
            # Revisit the most recently stored period so a late-arriving hour
            # can complete it (or a corrected completeness rule can remove it).
            candidates = [period for period in (earliest_missing_period, last_period) if period is not None]
            start_period = min(candidates) if candidates else _period_start(min_raw_date, period_type)
            if start_period > end_period:
                return 0

            cursor.execute(
                """
                DELETE FROM weather.weather_analysis
                WHERE period_type = %s AND period_start BETWEEN %s AND %s
                """,
                (period_type, start_period, end_period),
            )
            placeholders = ", ".join(["%s"] * len(AGGREGATE_COLUMNS))
            cursor.execute(
                f"""
                INSERT INTO weather.weather_analysis (
                    period_start, period_type, {", ".join(AGGREGATE_COLUMNS)}
                )
                SELECT date_trunc(%s, time_utc)::date, %s, {AGGREGATES}
                FROM weather.weather_raw
                WHERE time_utc >= %s
                  AND time_utc < %s + %s::interval
                GROUP BY 1
                HAVING COUNT(*) = (
                    EXTRACT(EPOCH FROM (
                        date_trunc(%s, MIN(time_utc)) + %s::interval
                        - date_trunc(%s, MIN(time_utc))
                    )) / 3600
                )
                AND COUNT(*) FILTER (
                    WHERE time_utc = date_trunc('hour', time_utc)
                ) = COUNT(*)
                ORDER BY 1
                """,
                (
                    period_type,
                    period_type,
                    start_period,
                    end_period,
                    PERIODS[period_type],
                    period_type,
                    PERIODS[period_type],
                    period_type,
                ),
            )
            inserted = cursor.rowcount
        connection.commit()
        print(
            f"Analyzed {period_type}: {start_period} through {end_period}; {inserted} rows",
            flush=True,
        )
        return inserted
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def run_all_periods() -> None:
    for period_type in PERIODS:
        try:
            compute_period_analysis(period_type)
        except Exception as exc:
            print(f"Analysis failed for {period_type}: {exc}", flush=True)


def main() -> None:
    run_all_periods()
    schedule.every(INTERVAL_SECONDS).seconds.do(run_all_periods)
    print(f"Analysis service ready; checking every {INTERVAL_SECONDS}s", flush=True)
    while True:
        schedule.run_pending()
        time.sleep(1)


if __name__ == "__main__":
    main()
