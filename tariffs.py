from __future__ import annotations

from dataclasses import dataclass
from config import NIGHT_START_HOUR, NIGHT_END_HOUR, PEAK_START_HOUR, PEAK_END_HOUR


@dataclass(frozen=True)
class Tariff:
    tariff_id: str
    name: str
    day_price: float
    night_price: float
    peak_price: float
    description: str

    def price_for_hour(self, hour: int) -> float:
        if is_night_hour(hour):
            return self.night_price
        if is_peak_hour(hour):
            return self.peak_price
        return self.day_price


TARIFFS: dict[str, Tariff] = {
    "standard": Tariff(
        tariff_id="standard",
        name="Стандартний",
        day_price=4.32,
        night_price=4.32,
        peak_price=4.32,
        description="Однакова ціна незалежно від часу доби.",
    ),
    "day_night": Tariff(
        tariff_id="day_night",
        name="День/ніч",
        day_price=4.60,
        night_price=2.16,
        peak_price=4.60,
        description="Вигідний при значному нічному споживанні, але дорожчий вдень.",
    ),
    "peak_aware": Tariff(
        tariff_id="peak_aware",
        name="Погодинний з піками",
        day_price=4.00,
        night_price=2.40,
        peak_price=6.20,
        description="Вигідний при низькому вечірньому піковому споживанні.",
    ),
}


def is_night_hour(hour: int) -> bool:
    return hour >= NIGHT_START_HOUR or hour < NIGHT_END_HOUR


def is_peak_hour(hour: int) -> bool:
    return PEAK_START_HOUR <= hour < PEAK_END_HOUR


def get_tariff_options() -> list[str]:
    return list(TARIFFS.keys())


def tariff_label(tariff_id: str) -> str:
    tariff = TARIFFS.get(tariff_id)
    return tariff.name if tariff else tariff_id
