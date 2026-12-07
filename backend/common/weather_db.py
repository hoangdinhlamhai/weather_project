import os
import time

import psycopg2


def get_conn():
    retries = max(1, int(os.getenv("DB_CONNECT_RETRIES", "3")))
    for attempt in range(retries):
        try:
            return psycopg2.connect(
                dbname=os.getenv("DB_NAME", "weather_db"),
                user=os.getenv("DB_USER", "weather"),
                password=os.getenv("DB_PASSWORD", "weather_dev"),
                host=os.getenv("DB_HOST", "localhost"),
                port=int(os.getenv("DB_PORT", "5433")),
                connect_timeout=int(os.getenv("DB_CONNECT_TIMEOUT", "5")),
            )
        except psycopg2.OperationalError:
            if attempt + 1 >= retries:
                raise
            time.sleep(min(2**attempt, 4))
