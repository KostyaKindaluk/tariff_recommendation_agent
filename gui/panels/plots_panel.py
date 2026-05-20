from __future__ import annotations

try:
    import ttkbootstrap as ttk
except ImportError:
    from tkinter import ttk
import tkinter as tk

from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

from data_loader import load_consumption, load_users
from features import average_by_hour


class PlotsPanel(ttk.Frame):
    def __init__(self, master):
        super().__init__(master, padding=10)
        controls = ttk.Frame(self)
        controls.pack(fill="x")
        ttk.Label(controls, text="Користувач:").pack(side="left")
        self.user_var = tk.StringVar(value="Усі")
        self.user_box = ttk.Combobox(controls, textvariable=self.user_var, state="readonly", width=28)
        self.user_box.pack(side="left", padx=8)
        ttk.Button(controls, text="Оновити графік", command=self.refresh).pack(side="left")

        self.figure = Figure(figsize=(8, 4), dpi=100)
        self.ax = self.figure.add_subplot(111)
        self.canvas = FigureCanvasTkAgg(self.figure, self)
        self.canvas.get_tk_widget().pack(fill="both", expand=True, pady=(10, 0))
        self._load_users()
        self.refresh()

    def _load_users(self) -> None:
        users = load_users()
        labels = ["Усі"] + [f"{row.user_id} — {row.full_name}" for row in users.itertuples()]
        self.user_box["values"] = labels
        if self.user_var.get() not in labels:
            self.user_var.set("Усі")

    def refresh(self) -> None:
        self._load_users()
        selection = self.user_var.get()
        user_id = None if selection == "Усі" else selection.split(" — ")[0]
        df = load_consumption()
        avg = average_by_hour(df, user_id)
        self.ax.clear()
        self.ax.bar(avg["hour"], avg["consumption_kwh"])
        self.ax.set_title("Середнє споживання по годинах доби")
        self.ax.set_xlabel("Година доби")
        self.ax.set_ylabel("кВт·год")
        self.ax.set_xticks(range(24))
        self.figure.tight_layout()
        self.canvas.draw_idle()
