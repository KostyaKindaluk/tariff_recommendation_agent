from __future__ import annotations

from datetime import datetime
import tkinter as tk

try:
    import ttkbootstrap as ttk
except ImportError:
    from tkinter import ttk

from config import DEFAULT_ROWS_PER_USER_PER_SECOND
from data_generator import generate_initial_data, generate_next_period
from data_loader import clear_agent_memory, load_generator_memory, load_users, save_generator_memory
from tariffs import get_tariff_options, tariff_label


class DataGeneratorWindow(tk.Toplevel):
    def __init__(self, master, on_start_realtime, on_stop_realtime, on_log, on_data_changed):
        super().__init__(master)

        self.title("Налаштування генерації синтетичних даних")
        self.geometry("980x520")

        self.on_start_realtime = on_start_realtime
        self.on_stop_realtime = on_stop_realtime
        self.on_log = on_log
        self.on_data_changed = on_data_changed

        self.target_vars: dict[str, tk.StringVar] = {}
        self.tariff_ids = get_tariff_options()
        self.tariff_labels = [tariff_label(tariff_id) for tariff_id in self.tariff_ids]
        self.label_to_id = {tariff_label(tariff_id): tariff_id for tariff_id in self.tariff_ids}
        self.id_to_label = {tariff_id: tariff_label(tariff_id) for tariff_id in self.tariff_ids}

        self._build_ui()

    def _build_ui(self) -> None:
        top = ttk.Frame(self, padding=10)
        top.pack(fill="x")

        ttk.Label(top, text="Записів для кожного користувача за секунду:").pack(side="left")

        self.rows_per_second_var = tk.StringVar(value=str(DEFAULT_ROWS_PER_USER_PER_SECOND))
        ttk.Entry(top, textvariable=self.rows_per_second_var, width=8).pack(side="left", padx=8)

        ttk.Button(top, text="Старт генерації", command=self._start_realtime).pack(side="left", padx=4)
        ttk.Button(top, text="Стоп", command=self.on_stop_realtime).pack(side="left", padx=4)
        ttk.Button(top, text="Додати наступні 7 днів", command=self._generate_next).pack(side="right", padx=4)
        ttk.Button(top, text="Згенерувати 30 днів", command=self._generate_initial).pack(side="right", padx=4)

        info = ttk.Label(
            self,
            text=(
                "Цільова рекомендація визначає, який профіль споживання створить генератор. "
                "Якщо поточний тариф уже збігається з цільовим, агент не створить нову рекомендацію."
            ),
            wraplength=940,
        )
        info.pack(anchor="w", padx=14, pady=(4, 8))

        table = ttk.Frame(self, padding=10)
        table.pack(fill="both", expand=True)
        self._build_settings_table(table)

        bottom = ttk.Frame(self, padding=10)
        bottom.pack(fill="x")

        ttk.Button(bottom, text="Очистити пам'ять агента", command=self._clear_memory).pack(side="left")
        ttk.Button(bottom, text="Зберегти налаштування", command=self._save_settings).pack(side="right")

    def _build_settings_table(self, parent) -> None:
        users = load_users()
        settings = load_generator_memory().set_index("user_id")

        headers = ["Користувач", "Поточний тариф", "Цільова рекомендація", "Пояснення"]

        for column, header in enumerate(headers):
            ttk.Label(parent, text=header, font=("Arial", 9, "bold")).grid(
                row=0,
                column=column,
                padx=4,
                pady=6,
                sticky="w",
            )

        for row, user in enumerate(users.itertuples(), start=1):
            user_id = str(user.user_id)
            current_tariff = str(user.current_tariff)
            target_tariff = str(settings.at[user_id, "target_tariff"])

            ttk.Label(parent, text=f"{user_id} — {user.full_name}").grid(
                row=row,
                column=0,
                padx=4,
                pady=6,
                sticky="w",
            )

            ttk.Label(parent, text=tariff_label(current_tariff)).grid(
                row=row,
                column=1,
                padx=4,
                pady=6,
                sticky="w",
            )

            target_var = tk.StringVar(value=self.id_to_label[target_tariff])
            self.target_vars[user_id] = target_var

            combo = ttk.Combobox(
                parent,
                textvariable=target_var,
                values=self.tariff_labels,
                width=28,
                state="readonly",
            )
            combo.grid(row=row, column=2, padx=4, pady=6, sticky="w")

            note_var = tk.StringVar()
            ttk.Label(parent, textvariable=note_var, width=36).grid(
                row=row,
                column=3,
                padx=4,
                pady=6,
                sticky="w",
            )

            def update_note(*_, current_tariff=current_tariff, target_var=target_var, note_var=note_var):
                selected = self.label_to_id[target_var.get()]
                if selected == current_tariff:
                    note_var.set("зміни не буде: тариф уже поточний")
                else:
                    note_var.set(f"очікується рекомендація: {tariff_label(selected)}")

            target_var.trace_add("write", update_note)
            update_note()

    def _save_settings(self) -> None:
        users = load_users()
        rows = []

        for user in users.itertuples():
            user_id = str(user.user_id)
            selected_label = self.target_vars[user_id].get()
            rows.append({
                "user_id": user_id,
                "target_tariff": self.label_to_id[selected_label],
            })

        import pandas as pd
        save_generator_memory(pd.DataFrame(rows))
        self.on_log(f"[{datetime.now().strftime('%H:%M:%S')}] Налаштування генератора збережено.")

    def _clear_memory(self) -> None:
        clear_agent_memory()
        self.on_log(f"[{datetime.now().strftime('%H:%M:%S')}] Пам'ять агента очищено.")
        self.on_data_changed()

    def _generate_initial(self) -> None:
        self._save_settings()
        clear_agent_memory()
        generate_initial_data(days=30)

        self.on_log(f"[{datetime.now().strftime('%H:%M:%S')}] Згенеровано 30 днів синтетичних даних.")
        self.on_data_changed()

    def _generate_next(self) -> None:
        self._save_settings()
        generate_next_period(hours=24 * 7)

        self.on_log(f"[{datetime.now().strftime('%H:%M:%S')}] Додано наступні 7 днів синтетичних даних.")
        self.on_data_changed()

    def _start_realtime(self) -> None:
        self._save_settings()

        try:
            rows_per_second = max(1, int(self.rows_per_second_var.get()))
        except ValueError:
            rows_per_second = DEFAULT_ROWS_PER_USER_PER_SECOND
            self.rows_per_second_var.set(str(rows_per_second))

        self.on_start_realtime(rows_per_second)
