from __future__ import annotations

from datetime import datetime
import tkinter as tk

try:
    import ttkbootstrap as ttk
    from ttkbootstrap import Style
except ImportError:
    from tkinter import ttk
    Style = None

from agent import TariffAgent
from config import DEFAULT_ANALYSIS_UNIT, DEFAULT_ANALYSIS_VALUE, TIME_UNITS_TO_SECONDS
from data_generator import ensure_initial_files, generate_initial_data, generate_realtime_tick
from data_loader import load_consumption
from gui.data_generator_window import DataGeneratorWindow
from gui.panels.agent_logs_panel import AgentLogsPanel
from gui.panels.agent_settings_panel import AgentSettingsPanel
from gui.panels.plots_panel import PlotsPanel
from gui.panels.users_panel import UsersPanel
from gui.recommendations_window import RecommendationsWindow


class MainWindow:
    def __init__(self) -> None:
        ensure_initial_files()

        if load_consumption().empty:
            generate_initial_data(days=30)

        self.root = ttk.Window(themename="flatly") if Style is not None else tk.Tk()
        self.root.title("AI Tariff Recommendation Agent")
        self.root.geometry("1200x760")

        self.agent = TariffAgent()

        self.analysis_after_id = None
        self.countdown_after_id = None
        self.next_analysis_timestamp: float | None = None
        self.analysis_interval_ms = DEFAULT_ANALYSIS_VALUE * TIME_UNITS_TO_SECONDS[DEFAULT_ANALYSIS_UNIT] * 1000

        self.generator_after_id = None
        self.rows_per_user_per_second = 1

        self._build_ui()
        self.logs_panel.add_log(self._log("Програму запущено. Початкові дані готові."))

    def _build_ui(self) -> None:
        top = ttk.Frame(self.root, padding=10)
        top.pack(fill="x")

        ttk.Label(
            top,
            text="AI Tariff Recommendation Agent",
            font=("Arial", 16, "bold"),
        ).pack(side="left")

        ttk.Button(
            top,
            text="Налаштування генерації синтетичних даних",
            command=self.open_generator_window,
        ).pack(side="right")

        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill="both", expand=True, padx=10, pady=(0, 10))

        self.settings_panel = AgentSettingsPanel(
            self.notebook,
            on_start=self.start_agent,
            on_stop=self.stop_agent,
            on_run_once=self.run_agent_once,
        )
        self.users_panel = UsersPanel(self.notebook)
        self.plots_panel = PlotsPanel(self.notebook)
        self.logs_panel = AgentLogsPanel(self.notebook)

        self.notebook.add(self.settings_panel, text="Налаштування агента")
        self.notebook.add(self.users_panel, text="Тарифи та метрики")
        self.notebook.add(self.plots_panel, text="Графіки")
        self.notebook.add(self.logs_panel, text="Логи агента")

    def run(self) -> None:
        self.root.mainloop()

    def start_agent(self, interval_ms: int) -> None:
        self.stop_agent(log_stop=False)
        self.analysis_interval_ms = interval_ms

        self.settings_panel.set_status(f"Агент активний. Період аналізу: {interval_ms // 1000} сек.")
        self.logs_panel.add_log(self._log("Агент запущено. Перший аналіз буде виконано одразу."))

        self._schedule_analysis(delay_ms=0)

    def stop_agent(self, log_stop: bool = True) -> None:
        was_active = self.analysis_after_id is not None

        if self.analysis_after_id is not None:
            self.root.after_cancel(self.analysis_after_id)
            self.analysis_after_id = None

        if self.countdown_after_id is not None:
            self.root.after_cancel(self.countdown_after_id)
            self.countdown_after_id = None

        self.next_analysis_timestamp = None
        self.settings_panel.set_status("Агент зупинений")
        self.settings_panel.set_countdown("—")

        if was_active and log_stop:
            self.logs_panel.add_log(self._log("Агент зупинено."))

    def run_agent_once(self) -> None:
        self.logs_panel.add_log(self._log("Виконується цикл аналізу агента..."))

        try:
            recommendations, logs = self.agent.run_once()
        except Exception as exc:
            self.logs_panel.add_log(self._log(f"ПОМИЛКА під час аналізу агента: {exc}"))
            return

        self.logs_panel.add_logs(logs)
        self.users_panel.refresh()
        self.plots_panel.refresh()

        if recommendations:
            RecommendationsWindow(self.root, recommendations)
            self.logs_panel.add_log(self._log(f"Показано нові рекомендації: {len(recommendations)}."))
        else:
            self.logs_panel.add_log(self._log("Нових рекомендацій для показу немає."))

    def _schedule_analysis(self, delay_ms: int) -> None:
        self.analysis_after_id = self.root.after(delay_ms, self._analysis_tick)
        self.next_analysis_timestamp = datetime.now().timestamp() + delay_ms / 1000
        self._update_countdown()

    def _analysis_tick(self) -> None:
        self.analysis_after_id = None
        self.settings_panel.set_countdown("виконується зараз")

        self.run_agent_once()
        self._schedule_analysis(delay_ms=self.analysis_interval_ms)

    def _update_countdown(self) -> None:
        if self.countdown_after_id is not None:
            self.root.after_cancel(self.countdown_after_id)

        if self.next_analysis_timestamp is None:
            self.settings_panel.set_countdown("—")
            return

        seconds_left = max(0, round(self.next_analysis_timestamp - datetime.now().timestamp()))

        if seconds_left == 0:
            text = "зараз"
        elif seconds_left < 60:
            text = f"через {seconds_left} сек"
        else:
            minutes = seconds_left // 60
            seconds = seconds_left % 60
            text = f"через {minutes} хв {seconds:02d} сек"

        self.settings_panel.set_countdown(text)
        self.countdown_after_id = self.root.after(1000, self._update_countdown)

    def open_generator_window(self) -> None:
        DataGeneratorWindow(
            self.root,
            on_start_realtime=self.start_realtime_generation,
            on_stop_realtime=self.stop_realtime_generation,
            on_log=self.logs_panel.add_log,
            on_data_changed=self._on_data_changed,
        )

    def start_realtime_generation(self, rows_per_user_per_second: int) -> None:
        self.stop_realtime_generation()

        self.rows_per_user_per_second = rows_per_user_per_second
        self.logs_panel.add_log(self._log(
            f"Генерацію запущено: {rows_per_user_per_second} запис(ів) "
            "для кожного користувача за секунду."
        ))

        self._schedule_generation(delay_ms=0)

    def stop_realtime_generation(self) -> None:
        if self.generator_after_id is not None:
            self.root.after_cancel(self.generator_after_id)
            self.generator_after_id = None
            self.logs_panel.add_log(self._log("Генерацію у реальному часі зупинено."))

    def _schedule_generation(self, delay_ms: int) -> None:
        self.generator_after_id = self.root.after(delay_ms, self._generation_tick)

    def _generation_tick(self) -> None:
        rows = generate_realtime_tick(self.rows_per_user_per_second)
        self.logs_panel.add_log(self._log(f"Згенеровано нові записи споживання: {rows}."))
        self._on_data_changed()
        self._schedule_generation(delay_ms=1000)

    def _on_data_changed(self) -> None:
        self.users_panel.refresh()
        self.plots_panel.refresh()

    def _log(self, message: str) -> str:
        return f"[{datetime.now().strftime('%H:%M:%S')}] {message}"
