from __future__ import annotations

import pandas as pd

from tariffs import TARIFFS, tariff_label


class TariffRecommender:
    """Content-based recommender with utility scoring.

    It uses the user's consumption profile and tariff properties. The utility is
    the predicted saving compared with the current tariff.
    """

    def rank_tariffs(self, user_df: pd.DataFrame, current_tariff: str, profile: dict) -> list[dict]:
        if user_df.empty or current_tariff not in TARIFFS:
            return []
        costs = {tariff_id: self.calculate_cost(user_df, tariff_id) for tariff_id in TARIFFS}
        current_cost = costs[current_tariff]
        ranked: list[dict] = []
        for tariff_id, cost in costs.items():
            saving = current_cost - cost
            saving_percent = (saving / current_cost * 100) if current_cost > 0 else 0.0
            profile_bonus = self._profile_match_bonus(tariff_id, profile)
            risk_penalty = self._risk_penalty(tariff_id, profile)
            utility_score = saving_percent + profile_bonus - risk_penalty
            ranked.append({
                "tariff_id": tariff_id,
                "tariff_name": tariff_label(tariff_id),
                "cost": cost,
                "saving": saving,
                "saving_percent": saving_percent,
                "profile_bonus": profile_bonus,
                "risk_penalty": risk_penalty,
                "utility_score": utility_score,
            })
        return sorted(ranked, key=lambda item: item["utility_score"], reverse=True)

    def calculate_cost(self, user_df: pd.DataFrame, tariff_id: str) -> float:
        tariff = TARIFFS[tariff_id]
        df = user_df.copy()
        df["hour"] = df["datetime"].dt.hour
        prices = df["hour"].apply(tariff.price_for_hour)
        return float((df["consumption_kwh"] * prices).sum())

    def recommend(self, user_df: pd.DataFrame, current_tariff: str, profile: dict) -> dict | None:
        ranked = self.rank_tariffs(user_df, current_tariff, profile)
        if not ranked:
            return None
        best = ranked[0]
        current = next(item for item in ranked if item["tariff_id"] == current_tariff)
        text = self._build_explanation(best, current, profile)
        return {
            "recommended_tariff": best["tariff_id"],
            "recommended_tariff_name": best["tariff_name"],
            "current_tariff": current_tariff,
            "current_tariff_name": tariff_label(current_tariff),
            "current_cost": current["cost"],
            "recommended_cost": best["cost"],
            "saving": best["saving"],
            "saving_percent": best["saving_percent"],
            "utility_score": best["utility_score"],
            "ranked_tariffs": ranked,
            "text": text,
        }

    def _profile_match_bonus(self, tariff_id: str, profile: dict) -> float:
        night_share = float(profile.get("night_share", 0))
        peak_share = float(profile.get("peak_share", 0))
        if tariff_id == "day_night" and night_share >= 0.30:
            return 1.5
        if tariff_id == "peak_aware" and night_share >= 0.25 and peak_share <= 0.25:
            return 1.0
        return 0.0

    def _risk_penalty(self, tariff_id: str, profile: dict) -> float:
        peak_share = float(profile.get("peak_share", 0))
        if tariff_id == "peak_aware" and peak_share >= 0.35:
            return 3.0
        return 0.0

    def _build_explanation(self, best: dict, current: dict, profile: dict) -> str:
        if best["tariff_id"] == current["tariff_id"]:
            return (
                f"Поточний тариф {current['tariff_name']} є найкращим для нового періоду. "
                f"Частка нічного споживання: {profile['night_share'] * 100:.1f}%, "
                f"пікового: {profile['peak_share'] * 100:.1f}%."
            )
        return (
            f"Рекомендовано тариф {best['tariff_name']}. "
            f"Очікувана вартість за поточним тарифом: {current['cost']:.2f} грн, "
            f"за рекомендованим: {best['cost']:.2f} грн. "
            f"Прогнозована економія: {best['saving']:.2f} грн ({best['saving_percent']:.1f}%). "
            f"Нічне споживання становить {profile['night_share'] * 100:.1f}%, "
            f"пікове — {profile['peak_share'] * 100:.1f}%."
        )
