from __future__ import annotations

from datetime import datetime, timedelta
import numpy as np
import pandas as pd

from config import (
    DATETIME_FORMAT,
    DEFAULT_USERS,
    GENERATOR_MEMORY_CSV,
    USERS_CSV,
)
from data_loader import (
    append_consumption,
    clear_agent_memory,
    load_consumption,
    load_generator_memory,
    load_users,
    save_consumption,
    save_generator_memory,
    save_users,
)
from tariffs import is_night_hour, is_peak_hour


TARGET_PROFILES = {
    "standard": {
        "day_mean": 0.85,
        "night_mean": 0.04,
        "peak_mean": 2.25,
        "variation": 0.12,
        "deviation": 0.05,
    },
    "day_night": {
        "day_mean": 0.35,
        "night_mean": 1.35,
        "peak_mean": 0.35,
        "variation": 0.10,
        "deviation": 0.04,
    },
    "peak_aware": {
        "day_mean": 1.00,
        "night_mean": 0.60,
        "peak_mean": 0.08,
        "variation": 0.10,
        "deviation": 0.04,
    },
}


def ensure_initial_files() -> None:
    if not USERS_CSV.exists():
        save_users(pd.DataFrame(DEFAULT_USERS))

    if not GENERATOR_MEMORY_CSV.exists():
        users = load_users()
        save_generator_memory(pd.DataFrame({
            "user_id": users["user_id"].astype(str),
            "target_tariff": ["standard"] * len(users),
        }))


def generate_initial_data(days: int = 30, overwrite: bool = True, start: datetime | None = None) -> None:
    users = load_users()
    settings = load_generator_memory()

    start_dt = start or datetime.now().replace(minute=0, second=0, microsecond=0) - timedelta(days=days)
    rows = _generate_rows(users, settings, start_dt, periods=days * 24)

    if overwrite:
        save_consumption(pd.DataFrame(rows))
        clear_agent_memory()
    else:
        append_consumption(rows)


def generate_next_period(hours: int = 24 * 7) -> None:
    users = load_users()
    settings = load_generator_memory()
    consumption = load_consumption()

    if consumption.empty:
        start_dt = datetime.now().replace(minute=0, second=0, microsecond=0) - timedelta(hours=hours)
    else:
        start_dt = pd.to_datetime(consumption["datetime"]).max().to_pydatetime() + timedelta(hours=1)

    rows = _generate_rows(users, settings, start_dt, periods=hours)
    append_consumption(rows)


def generate_realtime_tick(records_per_user: int = 1) -> int:
    users = load_users()
    settings = load_generator_memory()
    consumption = load_consumption()

    if consumption.empty:
        start_dt = datetime.now().replace(minute=0, second=0, microsecond=0)
    else:
        start_dt = pd.to_datetime(consumption["datetime"]).max().to_pydatetime() + timedelta(hours=1)

    records_per_user = max(1, int(records_per_user))
    rows = _generate_rows(users, settings, start_dt, periods=records_per_user)

    append_consumption(rows)

    return len(rows)


def _generate_rows(users: pd.DataFrame, settings: pd.DataFrame, start_dt: datetime, periods: int) -> list[dict]:
    target_by_user = {
        str(row.user_id): str(row.target_tariff)
        for row in settings.itertuples()
    }

    rows: list[dict] = []

    for user in users.itertuples():
        user_id = str(user.user_id)
        target_tariff = target_by_user.get(user_id, "standard")

        for i in range(periods):
            dt = start_dt + timedelta(hours=i)
            value = _sample_consumption(dt.hour, target_tariff)

            rows.append({
                "datetime": dt.strftime(DATETIME_FORMAT),
                "user_id": user_id,
                "consumption_kwh": round(value, 3),
            })

    return rows


def _sample_consumption(hour: int, target_tariff: str) -> float:
    profile = TARGET_PROFILES.get(target_tariff, TARGET_PROFILES["standard"])

    if is_night_hour(hour):
        mean = profile["night_mean"]
    elif is_peak_hour(hour):
        mean = profile["peak_mean"]
    else:
        mean = profile["day_mean"]

    value = mean
    value += np.random.uniform(-profile["variation"], profile["variation"])
    value += np.random.normal(0, profile["deviation"])

    return max(0.02, float(value))