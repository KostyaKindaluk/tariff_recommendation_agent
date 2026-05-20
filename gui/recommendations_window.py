from __future__ import annotations

try:
    import ttkbootstrap as ttk
except ImportError:
    from tkinter import ttk
import tkinter as tk

from tariffs import tariff_label


class RecommendationsWindow(tk.Toplevel):
    def __init__(self, master, recommendations):
        super().__init__(master)
        self.title("Нові рекомендації агента")
        self.geometry("760x420")
        self.transient(master)
        self.grab_set()

        title = ttk.Label(self, text="Агент сформував нові рекомендації", font=("Arial", 14, "bold"))
        title.pack(anchor="w", padx=16, pady=(14, 6))

        container = ttk.Frame(self)
        container.pack(fill="both", expand=True, padx=16, pady=8)

        columns = ("user", "current", "recommended", "saving")
        self.tree = ttk.Treeview(container, columns=columns, show="headings", height=7)
        self.tree.heading("user", text="Користувач")
        self.tree.heading("current", text="Поточний тариф")
        self.tree.heading("recommended", text="Рекомендований")
        self.tree.heading("saving", text="Економія")
        self.tree.column("user", width=180)
        self.tree.column("current", width=140)
        self.tree.column("recommended", width=160)
        self.tree.column("saving", width=110)
        self.tree.pack(fill="x")

        self.details = tk.Text(container, height=8, wrap="word")
        self.details.pack(fill="both", expand=True, pady=(10, 0))

        self.recommendations = recommendations
        for idx, item in enumerate(recommendations):
            self.tree.insert(
                "",
                "end",
                iid=str(idx),
                values=(
                    f"{item.user_id} — {item.full_name}",
                    tariff_label(item.current_tariff),
                    tariff_label(item.recommended_tariff),
                    f"{item.saving:.2f} грн / {item.saving_percent:.1f}%",
                ),
            )
        self.tree.bind("<<TreeviewSelect>>", self._show_selected)
        if recommendations:
            self.tree.selection_set("0")
            self._show_selected()

        ttk.Button(self, text="Закрити", command=self.destroy).pack(pady=(0, 14))

    def _show_selected(self, event=None):
        selected = self.tree.selection()
        if not selected:
            return

        item = self.recommendations[int(selected[0])]

        details_text = (
            f"{item.text}\n\n"
            f"Метрики якості рекомендації:\n"
            f"- Поточна вартість: {item.current_cost:.2f} грн\n"
            f"- Вартість за рекомендованим тарифом: {item.recommended_cost:.2f} грн\n"
            f"- Економія: {item.saving:.2f} грн ({item.saving_percent:.1f}%)\n"
            f"- Проаналізовано записів: {item.records_analyzed}\n"
            f"- Latency аналізу користувача: {item.analysis_latency_ms:.2f} мс\n"
            f"- Профіль: {item.profile_summary}\n"
        )

        self.details.delete("1.0", "end")
        self.details.insert("end", details_text)