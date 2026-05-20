from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import time

from config import MIN_SAVING_PERCENT
from data_loader import (
    format_dt,
    load_agent_memory,
    load_consumption,
    load_users,
    save_agent_memory,
)
from features import calculate_profile, clean_consumption, filter_new_period, profile_summary
from recommender import TariffRecommender
from tariffs import tariff_label


@dataclass
class AgentResult:
    user_id: str
    full_name: str
    current_tariff: str
    recommended_tariff: str
    saving_percent: float
    saving: float
    current_cost: float
    recommended_cost: float
    records_analyzed: int
    analysis_latency_ms: float
    profile_summary: str
    text: str
    is_new_recommendation: bool


class TariffAgent:
    def __init__(self, min_saving_percent: float = MIN_SAVING_PERCENT) -> None:
        self.min_saving_percent = min_saving_percent
        self.recommender = TariffRecommender()

    def run_once(self) -> tuple[list[AgentResult], list[str]]:
        cycle_started = time.perf_counter()
        logs: list[str] = []
        new_results: list[AgentResult] = []

        logs.append(self._log("=== Початок циклу аналізу агента ==="))

        users = load_users()
        memory = load_agent_memory(users)
        consumption = clean_consumption(load_consumption())

        logs.append(self._log(
            f"Завантажено користувачів: {len(users)}; "
            f"записів споживання: {len(consumption)}; "
            f"поріг рекомендації: {self.min_saving_percent:.1f}%."
        ))

        if consumption.empty:
            logs.append(self._log("Дані споживання порожні. Аналіз пропущено."))
            return [], logs

        for user in users.itertuples():
            result, user_logs = self._analyze_user(user, memory, consumption)
            logs.extend(user_logs)

            if result is not None:
                new_results.append(result)

        save_agent_memory(memory)

        elapsed = time.perf_counter() - cycle_started

        logs.append(self._log(f"Нових неповторюваних рекомендацій: {len(new_results)}."))
        logs.append(self._log(f"=== Аналіз завершено за {elapsed:.3f} сек. ==="))

        return new_results, logs

    def _analyze_user(self, user, memory, consumption) -> tuple[AgentResult | None, list[str]]:
        started = time.perf_counter()
        logs: list[str] = []

        user_id = str(user.user_id)
        full_name = str(user.full_name)
        current_tariff = str(user.current_tariff)

        row_index = memory.index[memory["user_id"].astype(str) == user_id][0]

        last_dt = self._clean_text(memory.at[row_index, "last_analyzed_datetime"])
        previous_recommendation = self._clean_text(memory.at[row_index, "last_recommended_tariff"])

        new_period = filter_new_period(consumption, user_id, last_dt)

        if new_period.empty:
            logs.append(self._log(
                f"{user_id}: нових даних немає. Останній проаналізований час: "
                f"{last_dt or 'ще не було'}."
            ))
            return None, logs

        profile = calculate_profile(new_period)

        logs.append(self._log(
            f"{user_id}: аналізується період {format_dt(profile['start_datetime'])} — "
            f"{format_dt(profile['end_datetime'])}; записів: {profile['records']}; "
            f"усього: {profile['total_kwh']:.2f} кВт·год; "
            f"ніч: {profile['night_share'] * 100:.1f}%; "
            f"пік: {profile['peak_share'] * 100:.1f}%."
        ))

        recommendation = self.recommender.recommend(new_period, current_tariff, profile)

        if recommendation is None:
            logs.append(self._log(f"{user_id}: не вдалося сформувати рекомендацію."))
            return None, logs

        ranked_text = "; ".join(
            f"{item['tariff_id']}={item['cost']:.2f} грн, score={item['utility_score']:.2f}"
            for item in recommendation["ranked_tariffs"]
        )
        logs.append(self._log(f"{user_id}: ранжування тарифів: {ranked_text}."))

        best_tariff = str(recommendation["recommended_tariff"])
        saving_percent = float(recommendation["saving_percent"])
        saving = float(recommendation["saving"])
        current_cost = float(recommendation["current_cost"])
        recommended_cost = float(recommendation["recommended_cost"])

        is_actionable = best_tariff != current_tariff and saving_percent >= self.min_saving_percent
        is_new = is_actionable and best_tariff != previous_recommendation

        if is_actionable:
            saved_tariff = best_tariff
            saved_text = str(recommendation["text"])
            saved_saving_percent = saving_percent
            saved_saving_uah = saving
            decision = "нова рекомендація" if is_new else "повторна рекомендація"

            logs.append(self._log(
                f"{user_id}: сформовано рекомендацію {tariff_label(current_tariff)} → "
                f"{tariff_label(best_tariff)}; економія {saving:.2f} грн ({saving_percent:.1f}%)."
            ))
        else:
            saved_tariff = current_tariff
            saved_text = self._build_no_change_text(
                current_tariff=current_tariff,
                best_tariff=best_tariff,
                saving_percent=saving_percent,
                recommendation=recommendation,
            )
            saved_saving_percent = 0.0
            saved_saving_uah = 0.0

            if best_tariff == current_tariff:
                decision = "поточний тариф найкращий"
                logs.append(self._log(
                    f"{user_id}: поточний тариф залишається найкращим. Нова рекомендація не потрібна."
                ))
            else:
                decision = "економія нижче порогу"
                logs.append(self._log(
                    f"{user_id}: тариф {tariff_label(best_tariff)} має лише "
                    f"{saving_percent:.1f}% економії, що менше порогу "
                    f"{self.min_saving_percent:.1f}%. Рекомендовано залишити поточний тариф."
                ))

        latency_ms = (time.perf_counter() - started) * 1000
        saved_profile_summary = profile_summary(profile)

        memory.at[row_index, "last_analyzed_datetime"] = format_dt(profile["end_datetime"])
        memory.at[row_index, "last_recommended_tariff"] = saved_tariff
        memory.at[row_index, "last_saving_percent"] = saved_saving_percent
        memory.at[row_index, "last_saving_uah"] = saved_saving_uah
        memory.at[row_index, "last_current_cost"] = current_cost
        memory.at[row_index, "last_recommended_cost"] = recommended_cost
        memory.at[row_index, "last_records_analyzed"] = int(profile["records"])
        memory.at[row_index, "last_analysis_latency_ms"] = latency_ms
        memory.at[row_index, "last_decision"] = decision
        memory.at[row_index, "last_recommendation_text"] = saved_text
        memory.at[row_index, "last_profile_summary"] = saved_profile_summary

        logs.append(self._log(
            f"{user_id}: метрики аналізу: "
            f"поточна вартість={current_cost:.2f} грн; "
            f"вартість рекомендованого тарифу={recommended_cost:.2f} грн; "
            f"економія={saved_saving_uah:.2f} грн ({saved_saving_percent:.1f}%); "
            f"записів={profile['records']}; latency={latency_ms:.2f} мс; "
            f"рішення={decision}."
        ))

        logs.append(self._log(
            f"{user_id}: пам'ять агента оновлено; "
            f"last_analyzed_datetime={format_dt(profile['end_datetime'])}; "
            f"last_recommended_tariff={saved_tariff}."
        ))

        if not is_new:
            if is_actionable:
                logs.append(self._log(
                    f"{user_id}: рекомендація повторюється, окреме вікно не показується."
                ))
            return None, logs

        logs.append(self._log(
            f"{user_id}: рекомендація нова, буде показана у вікні рекомендацій."
        ))

        return AgentResult(
            user_id=user_id,
            full_name=full_name,
            current_tariff=current_tariff,
            recommended_tariff=best_tariff,
            saving_percent=saving_percent,
            saving=saving,
            current_cost=current_cost,
            recommended_cost=recommended_cost,
            records_analyzed=int(profile["records"]),
            analysis_latency_ms=latency_ms,
            profile_summary=saved_profile_summary,
            text=str(recommendation["text"]),
            is_new_recommendation=True,
        ), logs

    def _build_no_change_text(
        self,
        current_tariff: str,
        best_tariff: str,
        saving_percent: float,
        recommendation: dict,
    ) -> str:
        if best_tariff == current_tariff:
            return str(recommendation["text"])

        return (
            f"Залишити поточний тариф {tariff_label(current_tariff)}. "
            f"Найкращий альтернативний тариф за розрахунком — {tariff_label(best_tariff)}, "
            f"але очікувана економія становить лише {saving_percent:.1f}%, "
            f"що менше встановленого порогу {self.min_saving_percent:.1f}%."
        )

    def _clean_text(self, value) -> str:
        if value is None:
            return ""

        text = str(value).strip()

        if text in ("nan", "NaT", "None"):
            return ""

        return text

    def _log(self, message: str) -> str:
        return f"[{datetime.now().strftime('%H:%M:%S')}] {message}"