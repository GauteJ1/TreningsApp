import tkinter as tk
from tkinter import ttk

from models import DataStore
from views import DashboardTab, LogWorkoutTab, HistoryTab, GoalsTab

ACCENT   = "#2563eb"   # blue-600
BG_LIGHT = "#f8fafc"   # near-white background
FG_HEAD  = "#1e293b"   # dark slate for headings


def _apply_styles(root: tk.Tk) -> None:
    style = ttk.Style(root)
    style.theme_use("clam")

    root.configure(bg=BG_LIGHT)

    # --- Base ---
    style.configure(".", background=BG_LIGHT, foreground=FG_HEAD,
                    font=("Helvetica", 10))

    # --- Notebook tabs ---
    style.configure("TNotebook", background=BG_LIGHT, borderwidth=0)
    style.configure("TNotebook.Tab", padding=[14, 7], font=("Helvetica", 10))
    style.map("TNotebook.Tab",
              background=[("selected", "#ffffff"), ("!selected", "#e2e8f0")],
              foreground=[("selected", ACCENT), ("!selected", "#475569")])

    # --- Frames ---
    style.configure("TFrame", background=BG_LIGHT)
    style.configure("TLabelframe", background=BG_LIGHT, bordercolor="#cbd5e1")
    style.configure("TLabelframe.Label",
                    background=BG_LIGHT, foreground=FG_HEAD,
                    font=("Helvetica", 10, "bold"))

    # --- Labels ---
    style.configure("TLabel", background=BG_LIGHT, foreground=FG_HEAD)
    style.configure("Heading.TLabel",
                    font=("Helvetica", 13, "bold"), foreground=FG_HEAD)

    # --- Buttons ---
    style.configure("TButton", padding=[10, 5], font=("Helvetica", 10),
                    background="#e2e8f0", foreground=FG_HEAD, borderwidth=0)
    style.map("TButton",
              background=[("active", "#cbd5e1")])
    style.configure("Accent.TButton", background=ACCENT, foreground="white",
                    font=("Helvetica", 10, "bold"), padding=[12, 6])
    style.map("Accent.TButton",
              background=[("active", "#1d4ed8")])

    # --- Entry / Combobox / Spinbox ---
    style.configure("TEntry", fieldbackground="white", bordercolor="#cbd5e1",
                    lightcolor="#cbd5e1", darkcolor="#cbd5e1")
    style.configure("TCombobox", fieldbackground="white")
    style.configure("TSpinbox", fieldbackground="white", bordercolor="#cbd5e1")

    # --- Checkbutton ---
    style.configure("TCheckbutton", background=BG_LIGHT)

    # --- Treeview ---
    style.configure("Treeview", background="white", fieldbackground="white",
                    rowheight=26, font=("Helvetica", 10))
    style.configure("Treeview.Heading",
                    font=("Helvetica", 10, "bold"), background="#e2e8f0",
                    foreground=FG_HEAD)
    style.map("Treeview", background=[("selected", "#bfdbfe")])

    # --- Progress bars (three colour variants) ---
    for name, colour in [("green",  "#22c55e"),
                         ("amber",  "#f59e0b"),
                         ("red",    "#ef4444")]:
        style.configure(f"{name}.Horizontal.TProgressbar",
                        troughcolor="#e2e8f0", background=colour,
                        borderwidth=0, thickness=14)


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("TreningsApp")
        self.geometry("880x620")
        self.minsize(720, 500)

        _apply_styles(self)

        self.store = DataStore()
        self.store.load()

        self._build_tabs()

    def _build_tabs(self):
        nb = ttk.Notebook(self)
        nb.pack(fill="both", expand=True, padx=6, pady=6)

        self.dashboard = DashboardTab(nb, self.store)
        self.log_tab = LogWorkoutTab(nb, self.store, on_save_callback=self._on_workout_saved)
        self.history = HistoryTab(nb, self.store, on_delete_callback=self._on_workout_saved)
        self.goals_tab = GoalsTab(nb, self.store)

        nb.add(self.dashboard, text="  Dashboard  ")
        nb.add(self.log_tab, text="  Log Workout  ")
        nb.add(self.history, text="  History  ")
        nb.add(self.goals_tab, text="  Goals  ")

        nb.bind("<<NotebookTabChanged>>", self._on_tab_changed)

        # Initial refresh
        self.dashboard.refresh()

    def _on_workout_saved(self):
        self.dashboard.refresh()
        self.history.refresh()

    def _on_tab_changed(self, event):
        tab_text = event.widget.tab("current")["text"].strip()
        if tab_text == "Dashboard":
            self.dashboard.refresh()
        elif tab_text == "History":
            self.history.refresh()


if __name__ == "__main__":
    App().mainloop()
