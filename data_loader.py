from __future__ import annotations

import pandas as pd

from config import (
    AGENT_MEMORY_CSV,
    CONSUMPTION_CSV,
    DATA_DIR,
    DATETIME_FORMAT,
    DEFAULT_USERS,
    GENERATOR_MEMORY_CSV,
    USERS_CSV,
)


AGENT_MEMORY_COLUMNS = [
    "user_id",
    "last_analyzed_datetime",
    "last_recommended_tariff",
    "last_saving_percent",
    "last_saving_uah",
    "last_current_cost",
    "last_recommended_cost",
    "last_records_analyzed",
    "last_analysis_latency_ms",
    "last_decision",
    "last_recommendation_text",
    "last_profile_summary",
]


def ensure_data_dir() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)


def load_users() -> pd.DataFrame:
    ensure_data_dir()

    if not USERS_CSV.exists():
        save_users(pd.DataFrame(DEFAULT_USERS))

    return pd.read_csv(
        USERS_CSV,
        dtype={
            "user_id": str,
            "full_name": str,
            "current_tariff": str,
        },
        keep_default_na=False,
    )


def save_users(users: pd.DataFrame) -> None:
    ensure_data_dir()
    users.to_csv(USERS_CSV, index=False)


def load_consumption() -> pd.DataFrame:
    ensure_data_dir()

    if not CONSUMPTION_CSV.exists():
        return pd.DataFrame(columns=["datetime", "user_id", "consumption_kwh"])

    df = pd.read_csv(CONSUMPTION_CSV, dtype={"user_id": str}, keep_default_na=False)

    if df.empty:
        return pd.DataFrame(columns=["datetime", "user_id", "consumption_kwh"])

    df["datetime"] = pd.to_datetime(df["datetime"], errors="coerce")
    df["consumption_kwh"] = pd.to_numeric(df["consumption_kwh"], errors="coerce")
    df = df.dropna(subset=["datetime", "user_id", "consumption_kwh"])
    df = df[df["consumption_kwh"] >= 0]

    return df.sort_values(["user_id", "datetime"]).reset_index(drop=True)


def save_consumption(consumption: pd.DataFrame) -> None:
    ensure_data_dir()

    df = consumption.copy()

    if not df.empty:
        df["datetime"] = pd.to_datetime(df["datetime"]).dt.strftime(DATETIME_FORMAT)

    df.to_csv(CONSUMPTION_CSV, index=False)


def append_consumption(rows: list[dict]) -> None:
    if not rows:
        return

    old = load_consumption()
    new = pd.DataFrame(rows)

    new["datetime"] = pd.to_datetime(new["datetime"], errors="coerce")
    new["user_id"] = new["user_id"].astype(str)
    new["consumption_kwh"] = pd.to_numeric(new["consumption_kwh"], errors="coerce")

    new = new.dropna(subset=["datetime", "user_id", "consumption_kwh"])

    combined = pd.concat([old, new], ignore_index=True)
    combined = combined.drop_duplicates(subset=["datetime", "user_id"], keep="last")
    combined = combined.sort_values(["user_id", "datetime"]).reset_index(drop=True)

    save_consumption(combined)


def create_empty_agent_memory(users: pd.DataFrame | None = None) -> pd.DataFrame:
    if users is None:
        users = load_users()

    rows = []

    for user in users.itertuples():
        rows.append({
            "user_id": str(user.user_id),
            "last_analyzed_datetime": "",
            "last_recommended_tariff": "",
            "last_saving_percent": 0.0,
            "last_saving_uah": 0.0,
            "last_current_cost": 0.0,
            "last_recommended_cost": 0.0,
            "last_records_analyzed": 0,
            "last_analysis_latency_ms": 0.0,
            "last_decision": "",
            "last_recommendation_text": "",
            "last_profile_summary": "",
        })

    return pd.DataFrame(rows, columns=AGENT_MEMORY_COLUMNS)


def load_agent_memory(users: pd.DataFrame | None = None) -> pd.DataFrame:
    ensure_data_dir()

    if users is None:
        users = load_users()

    if not AGENT_MEMORY_CSV.exists():
        memory = create_empty_agent_memory(users)
        save_agent_memory(memory)
        return memory

    memory = pd.read_csv(AGENT_MEMORY_CSV, dtype={"user_id": str}, keep_default_na=False)

    for column in AGENT_MEMORY_COLUMNS:
        if column not in memory.columns:
            memory[column] = "" if column not in _numeric_memory_columns() else 0.0

    memory = memory[AGENT_MEMORY_COLUMNS]

    existing_ids = set(memory["user_id"].astype(str))

    missing_rows = []
    for user in users.itertuples():
        user_id = str(user.user_id)

        if user_id not in existing_ids:
            missing_rows.append({
                "user_id": user_id,
                "last_analyzed_datetime": "",
                "last_recommended_tariff": "",
                "last_saving_percent": 0.0,
                "last_saving_uah": 0.0,
                "last_current_cost": 0.0,
                "last_recommended_cost": 0.0,
                "last_records_analyzed": 0,
                "last_analysis_latency_ms": 0.0,
                "last_decision": "",
                "last_recommendation_text": "",
                "last_profile_summary": "",
            })

    if missing_rows:
        memory = pd.concat([memory, pd.DataFrame(missing_rows)], ignore_index=True)

    user_ids = set(users["user_id"].astype(str))
    memory = memory[memory["user_id"].astype(str).isin(user_ids)]
    memory = normalize_agent_memory(memory)

    save_agent_memory(memory)

    return memory


def save_agent_memory(memory: pd.DataFrame) -> None:
    ensure_data_dir()
    normalize_agent_memory(memory).to_csv(AGENT_MEMORY_CSV, index=False)


def clear_agent_memory() -> None:
    users = load_users()
    save_agent_memory(create_empty_agent_memory(users))


def normalize_agent_memory(memory: pd.DataFrame) -> pd.DataFrame:
    df = memory.copy()

    for column in AGENT_MEMORY_COLUMNS:
        if column not in df.columns:
            df[column] = "" if column not in _numeric_memory_columns() else 0.0

    df = df[AGENT_MEMORY_COLUMNS]

    text_columns = [
        "user_id",
        "last_analyzed_datetime",
        "last_recommended_tariff",
        "last_decision",
        "last_recommendation_text",
        "last_profile_summary",
    ]

    float_columns = [
        "last_saving_percent",
        "last_saving_uah",
        "last_current_cost",
        "last_recommended_cost",
        "last_analysis_latency_ms",
    ]

    int_columns = [
        "last_records_analyzed",
    ]

    for column in text_columns:
        df[column] = df[column].fillna("").astype(str)

    for column in float_columns:
        df[column] = pd.to_numeric(df[column], errors="coerce").fillna(0.0).astype(float)

    for column in int_columns:
        df[column] = pd.to_numeric(df[column], errors="coerce").fillna(0).astype(int)

    df = df.drop_duplicates(subset=["user_id"], keep="first")
    df = df.sort_values("user_id").reset_index(drop=True)

    return df


def load_generator_memory() -> pd.DataFrame:
    ensure_data_dir()

    if not GENERATOR_MEMORY_CSV.exists():
        users = load_users()
        settings = pd.DataFrame({
            "user_id": users["user_id"].astype(str),
            "target_tariff": ["standard"] * len(users),
        })
        save_generator_memory(settings)
        return settings

    settings = pd.read_csv(GENERATOR_MEMORY_CSV, dtype={"user_id": str}, keep_default_na=False)

    if "user_id" not in settings.columns:
        settings["user_id"] = ""

    if "target_tariff" not in settings.columns:
        settings["target_tariff"] = "standard"

    settings = settings[["user_id", "target_tariff"]]
    settings["user_id"] = settings["user_id"].astype(str)
    settings["target_tariff"] = settings["target_tariff"].astype(str)

    settings = settings.drop_duplicates(subset=["user_id"], keep="first")
    settings = settings.sort_values("user_id").reset_index(drop=True)

    return settings


def save_generator_memory(settings: pd.DataFrame) -> None:
    ensure_data_dir()

    df = settings.copy()

    if "user_id" not in df.columns:
        df["user_id"] = ""

    if "target_tariff" not in df.columns:
        df["target_tariff"] = "standard"

    df = df[["user_id", "target_tariff"]]
    df["user_id"] = df["user_id"].astype(str)
    df["target_tariff"] = df["target_tariff"].astype(str)

    df.to_csv(GENERATOR_MEMORY_CSV, index=False)


def format_dt(value) -> str:
    if pd.isna(value) or value == "":
        return ""

    return pd.to_datetime(value).strftime(DATETIME_FORMAT)


def _numeric_memory_columns() -> set[str]:
    return {
        "last_saving_percent",
        "last_saving_uah",
        "last_current_cost",
        "last_recommended_cost",
        "last_records_analyzed",
        "last_analysis_latency_ms",
    }