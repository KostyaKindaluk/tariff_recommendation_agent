from __future__ import annotations

try:
    import ttkbootstrap as ttk
except ImportError:
    from tkinter import ttk
import tkinter as tk

from config import DEFAULT_ANALYSIS_UNIT, DEFAULT_ANALYSIS_VALUE, TIME_UNITS_TO_SECONDS


class AgentSettingsPanel(ttk.Frame):
    def __init__(self, master, on_start, on_stop, on_run_once):
        super().__init__(master, padding=14)
        self.on_start = on_start
        self.on_stop = on_stop
        self.on_run_once = on_run_once

        ttk.Label(
            self,
            text="Налаштування агента",
            font=("Arial", 14, "bold"),
        ).grid(row=0, column=0, columnspan=4, sticky="w", pady=(0, 12))

        ttk.Label(self, text="Частота аналізу:").grid(row=1, column=0, sticky="w")
        self.value_var = tk.StringVar(value=str(DEFAULT_ANALYSIS_VALUE))
        self.unit_var = tk.StringVar(value=DEFAULT_ANALYSIS_UNIT)

        ttk.Entry(
            self,
            textvariable=self.value_var,
            width=10,
        ).grid(row=1, column=1, sticky="w", padx=(8, 4))

        ttk.Combobox(
            self,
            textvariable=self.unit_var,
            values=list(TIME_UNITS_TO_SECONDS.keys()),
            width=12,
            state="readonly",
        ).grid(row=1, column=2, sticky="w")

        ttk.Button(
            self,
            text="Запустити агента",
            command=self._start,
        ).grid(row=2, column=0, pady=18, sticky="w")

        ttk.Button(
            self,
            text="Зупинити агента",
            command=self.on_stop,
        ).grid(row=2, column=1, pady=18, sticky="w")

        ttk.Button(
            self,
            text="Виконати аналіз зараз",
            command=self.on_run_once,
        ).grid(row=2, column=2, pady=18, sticky="w")

        self.status_var = tk.StringVar(value="Агент зупинений")
        ttk.Label(
            self,
            textvariable=self.status_var,
            font=("Arial", 10, "bold"),
        ).grid(row=3, column=0, columnspan=4, sticky="w", pady=(2, 8))

        self.countdown_var = tk.StringVar(value="Наступний автоматичний аналіз: —")
        ttk.Label(
            self,
            textvariable=self.countdown_var,
        ).grid(row=4, column=0, columnspan=4, sticky="w")

        hint_text = (
            "Порада для демонстрації: спочатку згенеруйте синтетичні дані, "
            "потім натисніть «Виконати аналіз зараз» або запустіть агента за таймером."
        )
        ttk.Label(
            self,
            text=hint_text,
            wraplength=720,
        ).grid(row=5, column=0, columnspan=4, sticky="w", pady=(14, 0))

    def _start(self) -> None:
        self.on_start(self.get_interval_ms())

    def get_interval_ms(self) -> int:
        try:
            value = max(1, int(self.value_var.get()))
        except ValueError:
            value = 10
            self.value_var.set("10")

        unit = self.unit_var.get()
        seconds = value * TIME_UNITS_TO_SECONDS.get(unit, 1)

        return seconds * 1000

    def set_status(self, text: str) -> None:
        self.status_var.set(text)

    def set_countdown(self, text: str) -> None:
        self.countdown_var.set(f"Наступний автоматичний аналіз: {text}")
