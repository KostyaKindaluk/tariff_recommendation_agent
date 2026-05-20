from __future__ import annotations

try:
    import ttkbootstrap as ttk
except ImportError:
    from tkinter import ttk
import tkinter as tk


class AgentLogsPanel(ttk.Frame):
    def __init__(self, master):
        super().__init__(master, padding=10)
        self.text = tk.Text(self, wrap="word", height=20)
        self.text.pack(fill="both", expand=True)

    def add_logs(self, logs: list[str]) -> None:
        for log in logs:
            self.text.insert("end", log + "\n")
        self.text.see("end")

    def add_log(self, log: str) -> None:
        self.add_logs([log])
