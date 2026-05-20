from __future__ import annotations

try:
    import ttkbootstrap as ttk
except ImportError:
    from tkinter import ttk

from data_loader import load_agent_memory, load_users
from tariffs import tariff_label


class UsersPanel(ttk.Frame):
    def __init__(self, master):
        super().__init__(master, padding=10)

        columns = (
            "user",
            "current",
            "recommended",
            "decision",
            "current_cost",
            "recommended_cost",
            "saving_uah",
            "saving_percent",
            "records",
            "latency",
            "text",
        )

        self.tree = ttk.Treeview(self, columns=columns, show="headings")

        headings = {
            "user": "Користувач",
            "current": "Поточний тариф",
            "recommended": "Останній рекомендований",
            "decision": "Рішення агента",
            "current_cost": "Поточна вартість",
            "recommended_cost": "Вартість рек.",
            "saving_uah": "Економія, грн",
            "saving_percent": "Економія, %",
            "records": "Записів",
            "latency": "Latency, мс",
            "text": "Текст рекомендації",
        }

        widths = {
            "user": 170,
            "current": 120,
            "recommended": 150,
            "decision": 150,
            "current_cost": 115,
            "recommended_cost": 105,
            "saving_uah": 95,
            "saving_percent": 90,
            "records": 70,
            "latency": 85,
            "text": 440,
        }

        for column in columns:
            self.tree.heading(column, text=headings[column])
            self.tree.column(column, width=widths[column])

        self.tree.pack(fill="both", expand=True)
        ttk.Button(self, text="Оновити таблицю", command=self.refresh).pack(anchor="e", pady=(8, 0))

        self.refresh()

    def refresh(self) -> None:
        self.tree.delete(*self.tree.get_children())

        users = load_users()
        memory = load_agent_memory()
        merged = users.merge(memory, on="user_id", how="left").fillna("")

        for row in merged.itertuples():
            recommended = str(row.last_recommended_tariff)

            self.tree.insert("", "end", values=(
                f"{row.user_id} — {row.full_name}",
                tariff_label(str(row.current_tariff)),
                tariff_label(recommended) if recommended else "—",
                row.last_decision,
                row.last_current_cost,
                row.last_recommended_cost,
                row.last_saving_uah,
                row.last_saving_percent,
                row.last_records_analyzed,
                row.last_analysis_latency_ms,
                row.last_recommendation_text,
            ))
