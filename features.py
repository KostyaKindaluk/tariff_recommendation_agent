from __future__ import annotations

import pandas as pd

from tariffs import is_night_hour, is_peak_hour


def clean_consumption(df: pd.DataFrame) -> pd.DataFrame:
    result = df.copy()
    if result.empty:
        return result
    result["datetime"] = pd.to_datetime(result["datetime"], errors="coerce")
    result["consumption_kwh"] = pd.to_numeric(result["consumption_kwh"], errors="coerce")
    result = result.dropna(subset=["datetime", "user_id", "consumption_kwh"])
    result = result[result["consumption_kwh"] >= 0]
    return result.sort_values("datetime")


def filter_new_period(df: pd.DataFrame, user_id: str, last_analyzed_datetime: str | float | None) -> pd.DataFrame:
    user_df = df[df["user_id"].astype(str) == str(user_id)].copy()
    if user_df.empty:
        return user_df
    if last_analyzed_datetime is not None and str(last_analyzed_datetime).strip() not in ("", "nan", "NaT"):
        last_dt = pd.to_datetime(last_analyzed_datetime, errors="coerce")
        if not pd.isna(last_dt):
            user_df = user_df[user_df["datetime"] > last_dt]
    return user_df.sort_values("datetime")


def calculate_profile(user_df: pd.DataFrame) -> dict:
    if user_df.empty:
        return {
            "total_kwh": 0.0,
            "night_kwh": 0.0,
            "day_kwh": 0.0,
            "peak_kwh": 0.0,
            "night_share": 0.0,
            "day_share": 0.0,
            "peak_share": 0.0,
            "avg_kwh": 0.0,
            "max_kwh": 0.0,
            "peak_hour": None,
            "start_datetime": "",
            "end_datetime": "",
            "records": 0,
        }
    df = user_df.copy()
    df["hour"] = df["datetime"].dt.hour
    total = float(df["consumption_kwh"].sum())
    night = float(df[df["hour"].apply(is_night_hour)]["consumption_kwh"].sum())
    peak = float(df[df["hour"].apply(is_peak_hour)]["consumption_kwh"].sum())
    day = max(0.0, total - night - peak)
    hourly = df.groupby("hour")["consumption_kwh"].mean()
    peak_hour = int(hourly.idxmax()) if not hourly.empty else None
    return {
        "total_kwh": total,
        "night_kwh": night,
        "day_kwh": day,
        "peak_kwh": peak,
        "night_share": night / total if total else 0.0,
        "day_share": day / total if total else 0.0,
        "peak_share": peak / total if total else 0.0,
        "avg_kwh": float(df["consumption_kwh"].mean()),
        "max_kwh": float(df["consumption_kwh"].max()),
        "peak_hour": peak_hour,
        "start_datetime": df["datetime"].min(),
        "end_datetime": df["datetime"].max(),
        "records": int(len(df)),
    }


def average_by_hour(df: pd.DataFrame, user_id: str | None = None) -> pd.DataFrame:
    data = clean_consumption(df)
    if user_id:
        data = data[data["user_id"].astype(str) == str(user_id)]
    if data.empty:
        return pd.DataFrame({"hour": list(range(24)), "consumption_kwh": [0.0] * 24})
    data["hour"] = data["datetime"].dt.hour
    result = data.groupby("hour", as_index=False)["consumption_kwh"].mean()
    return result.set_index("hour").reindex(range(24), fill_value=0).reset_index()


def profile_summary(profile: dict) -> str:
    return (
        f"Усього: {profile['total_kwh']:.2f} кВт·год; "
        f"ніч: {profile['night_share'] * 100:.1f}%; "
        f"пік: {profile['peak_share'] * 100:.1f}%; "
        f"година максимуму: {profile['peak_hour']}"
    )
