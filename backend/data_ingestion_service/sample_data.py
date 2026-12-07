"""Generate deterministic synthetic hourly weather for an offline demo."""

from datetime import date, datetime, time, timedelta
import math


def build_sample_hourly(days: int = 75, end_date: date | None = None) -> dict[str, list]:
    """Return 75 complete days of repeatable sample weather values."""
    if days < 14:
        raise ValueError("The demo dataset must contain at least 14 complete days.")

    end_date = end_date or (date.today() - timedelta(days=1))
    start_date = end_date - timedelta(days=days - 1)
    hourly: dict[str, list] = {
        "time": [],
        "temperature_2m": [],
        "relative_humidity_2m": [],
        "dew_point_2m": [],
        "rain": [],
        "weather_code": [],
        "surface_pressure": [],
        "cloud_cover": [],
        "wind_speed_10m": [],
        "wind_direction_10m": [],
        "wind_gusts_10m": [],
        "sunshine_duration": [],
        "soil_moisture_0_to_7cm": [],
        "soil_temperature_0_to_7cm": [],
    }

    for day_index in range(days):
        current_day = start_date + timedelta(days=day_index)
        rain_day = day_index % 9 == 4
        cloudy_day = day_index % 7 in (1, 2)
        for hour in range(24):
            daily_cycle = math.sin(2 * math.pi * (hour - 8) / 24)
            seasonal_cycle = math.sin(2 * math.pi * day_index / 30)
            temperature = 25.0 + 3.2 * daily_cycle + 0.9 * seasonal_cycle
            cloud = min(100, max(5, 74 if cloudy_day else 28))
            rain = 0.8 if rain_day and hour in (15, 16, 17) else 0.0
            humidity = min(98, max(42, 75 - (temperature - 25) * 2 + (15 if rain_day else 0)))
            dew_point = temperature - (100 - humidity) / 5

            hourly["time"].append(datetime.combine(current_day, time(hour)).isoformat(timespec="minutes"))
            hourly["temperature_2m"].append(round(temperature, 2))
            hourly["relative_humidity_2m"].append(round(humidity, 2))
            hourly["dew_point_2m"].append(round(dew_point, 2))
            hourly["rain"].append(rain)
            hourly["weather_code"].append(61 if rain_day and rain else (3 if cloud >= 60 else 1))
            hourly["surface_pressure"].append(round(1011 + 3 * math.sin(day_index / 5), 2))
            hourly["cloud_cover"].append(cloud)
            hourly["wind_speed_10m"].append(round(7 + 2 * math.sin((hour + day_index) / 4), 2))
            hourly["wind_direction_10m"].append((hour * 15 + day_index * 11) % 360)
            hourly["wind_gusts_10m"].append(round(11 + 3 * math.sin((hour + day_index) / 3), 2))
            daylight = max(0, math.sin(math.pi * (hour - 6) / 12))
            hourly["sunshine_duration"].append(round(daylight * (0.25 if cloudy_day else 0.75) * 3600, 2))
            hourly["soil_moisture_0_to_7cm"].append(round(0.31 + (0.05 if rain_day else 0) + 0.01 * math.sin(day_index / 4), 4))
            hourly["soil_temperature_0_to_7cm"].append(round(temperature - 1.4, 2))

    return hourly
