from __future__ import annotations

import tkinter as tk
from tkinter import ttk, messagebox
import uuid
import datetime
from typing import Callable, Optional

from models import (
    DataStore, Workout, Goals,
    ACTIVITY_TYPES, RUNNING_SUBTYPES, STRENGTH_SUBTYPES,
)

MONTHS = [
    "All", "Jan", "Feb", "Mar", "Apr", "May", "Jun",
    "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
]

PAD = {"padx": 10, "pady": 5}

_BG = "#f8fafc"   # matches main.py BG_LIGHT

# Activity colour tags (for treeviews)
ACTIVITY_COLORS = {
    "running":    "#dbeafe",   # blue-100
    "skiing":     "#d1fae5",   # emerald-100
    "strength":   "#fce7f3",   # pink-100
    "stretching": "#fef9c3",   # yellow-100
    "yoga":       "#ede9fe",   # violet-100
}


def _bar_color(pct: float, year_pct: float) -> str:
    """Bar colour based on whether you are on pace relative to the year."""
    if year_pct <= 0 or pct >= year_pct:
        return "#22c55e"          # green – on pace or ahead
    if pct >= year_pct * 0.8:
        return "#f59e0b"          # amber – slightly behind
    return "#ef4444"              # red – well behind


def _year_pct() -> float:
    """Percentage of the current year that has elapsed (0–100)."""
    today = datetime.date.today()
    jan1  = datetime.date(today.year, 1, 1)
    jan1_next = datetime.date(today.year + 1, 1, 1)
    return (today - jan1).days / (jan1_next - jan1).days * 100


class GoalBar(tk.Canvas):
    """Canvas-based progress bar with a pace-line showing day-of-year %."""

    _H = 16

    def __init__(self, parent, width: int = 320, **kw):
        super().__init__(
            parent, width=width, height=self._H,
            highlightthickness=0, bd=0, bg=_BG, **kw,
        )
        self._pct: float  = 0.0
        self._pace: float = 0.0
        self._fill: str   = "#22c55e"
        self.bind("<Configure>", lambda _: self._draw())

    def update_bar(self, pct: float, pace_pct: float, fill: str) -> None:
        self._pct  = pct
        self._pace = pace_pct
        self._fill = fill
        self._draw()

    def _draw(self) -> None:
        self.delete("all")
        w, h = self.winfo_width(), self.winfo_height()
        if w <= 1:
            self.after(50, self._draw)
            return

        # Trough
        self.create_rectangle(0, 2, w, h - 2, fill="#e2e8f0", outline="")

        # Progress fill
        fill_w = int(w * min(self._pct, 100) / 100)
        if fill_w > 0:
            self.create_rectangle(0, 2, fill_w, h - 2, fill=self._fill, outline="")

        # Pace marker (day-of-year line + small downward triangle)
        px = max(1, min(w - 1, int(w * self._pace / 100)))
        self.create_line(px, 0, px, h, fill="#334155", width=2)
        self.create_polygon(px - 5, 0, px + 5, 0, px, 7,
                            fill="#334155", outline="")


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------

class DashboardTab(ttk.Frame):
    def __init__(self, parent: ttk.Notebook, store: DataStore):
        super().__init__(parent)
        self.store = store
        self._build()

    def _build(self):
        year = datetime.date.today().year
        self._year_var = tk.IntVar(value=year)

        # --- Header row ---
        top = ttk.Frame(self)
        top.pack(fill="x", padx=16, pady=(14, 6))
        ttk.Label(top, text="Dashboard", style="Heading.TLabel").pack(side="left")
        ttk.Label(top, text="Year:").pack(side="right", padx=(0, 4))
        year_spin = ttk.Spinbox(
            top, from_=2000, to=2100, textvariable=self._year_var,
            width=6, command=self.refresh,
        )
        year_spin.pack(side="right")
        year_spin.bind("<Return>", lambda _: self.refresh())

        # --- Progress section ---
        prog_frame = ttk.LabelFrame(self, text="Progress towards goals")
        prog_frame.pack(fill="x", padx=16, pady=(0, 8))
        prog_frame.columnconfigure(1, weight=1)

        self._goal_rows: list[dict] = []
        goal_labels = [
            ("Total km",       "km"),
            ("Running km",     "km"),
            ("Skiing km",      "km"),
            ("Total hours",    "h"),
            ("Weight volume",  "kg"),
            ("Sessions",       ""),
        ]
        for i, (label, unit) in enumerate(goal_labels):
            ttk.Label(prog_frame, text=label, width=16, anchor="w").grid(
                row=i, column=0, sticky="w", padx=(12, 4), pady=4
            )
            bar = GoalBar(prog_frame, width=320)
            bar.grid(row=i, column=1, padx=4, pady=4, sticky="ew")
            val_lbl = ttk.Label(prog_frame, text="—", width=24, anchor="w")
            val_lbl.grid(row=i, column=2, padx=(4, 12), pady=4, sticky="w")
            self._goal_rows.append({"bar": bar, "label": val_lbl, "unit": unit})

        # --- Recent workouts ---
        recent_frame = ttk.LabelFrame(self, text="Recent workouts")
        recent_frame.pack(fill="both", expand=True, padx=16, pady=(0, 10))

        cols = ("Date", "Type", "Subtype", "Detail", "Duration", "Session")
        self._tree = ttk.Treeview(recent_frame, columns=cols, show="headings", height=8)
        self._tree.heading("Date", text="Date")
        self._tree.heading("Type", text="Type")
        self._tree.heading("Subtype", text="Subtype")
        self._tree.heading("Detail", text="Detail")
        self._tree.heading("Duration", text="Duration")
        self._tree.heading("Session", text="Session")
        self._tree.column("Date",     width=100,  anchor="center")
        self._tree.column("Type",     width=100, anchor="center")
        self._tree.column("Subtype",  width=100, anchor="center")
        self._tree.column("Detail",   width=100, anchor="center")
        self._tree.column("Duration", width=100,  anchor="center")
        self._tree.column("Session",  width=100,  anchor="center")

        for act, colour in ACTIVITY_COLORS.items():
            self._tree.tag_configure(act, background=colour)

        sb = ttk.Scrollbar(recent_frame, orient="vertical", command=self._tree.yview)
        self._tree.configure(yscrollcommand=sb.set)
        self._tree.pack(side="left", fill="both", expand=True, padx=(4, 0), pady=4)
        sb.pack(side="right", fill="y", pady=4)

    def refresh(self):
        try:
            year = self._year_var.get()
        except tk.TclError:
            return

        goals = self.store.get_goals()

        actuals = [
            self.store.total_km(year),
            self.store.km_by_type("running", year),
            self.store.km_by_type("skiing", year),
            self.store.total_hours(year),
            self.store.total_volume_kg(year),
            self.store.total_sessions(year),
        ]
        targets = [
            goals.total_km,
            goals.running_km,
            goals.skiing_km,
            goals.total_hours,
            goals.total_volume_kg,
            float(goals.total_sessions),
        ]

        pace = _year_pct()

        for row, actual, target in zip(self._goal_rows, actuals, targets):
            unit = row["unit"]
            pct = min(100.0, actual / target * 100) if target > 0 else 0.0
            if unit == "kg" and actual >= 1000:
                actual_str = f"{actual/1000:.1f}k"
                target_str = f"{target/1000:.1f}k"
            elif unit in ("km", "h"):
                actual_str = f"{actual:.1f}"
                target_str = f"{target:.1f}"
            else:
                actual_str = f"{int(actual)}"
                target_str = f"{int(target)}"
            suffix = f" {unit}" if unit else ""
            row["label"].config(
                text=f"{actual_str} / {target_str}{suffix}  ({pct:.0f}%)"
            )
            row["bar"].update_bar(pct, pace, _bar_color(pct, pace))

        # Recent workouts
        for item in self._tree.get_children():
            self._tree.delete(item)

        workouts = self.store.get_workouts(year=year)[:15]
        for w in workouts:
            detail = _workout_detail(w)
            dur = f"{w.duration_minutes} min"
            sess = "New" if w.new_session else "cont."
            self._tree.insert(
                "", "end",
                values=(w.date, w.type.capitalize(), w.subtype.replace("_", " ").capitalize() if w.subtype else "—", detail, dur, sess),
                tags=(w.type,),
            )


# ---------------------------------------------------------------------------
# Log Workout
# ---------------------------------------------------------------------------

class LogWorkoutTab(ttk.Frame):
    def __init__(self, parent: ttk.Notebook, store: DataStore, on_save_callback: Callable):
        super().__init__(parent)
        self.store = store
        self.on_save_callback = on_save_callback
        self._build()

    def _build(self):
        # Outer wrapper centres the form
        outer = ttk.Frame(self)
        outer.pack(fill="both", expand=True, padx=30, pady=20)

        ttk.Label(outer, text="Log Workout", style="Heading.TLabel").pack(anchor="w", pady=(0, 12))

        form = ttk.Frame(outer)
        form.pack(anchor="nw")

        # StringVars
        self.var_date       = tk.StringVar(value=str(datetime.date.today()))
        self.var_activity   = tk.StringVar(value=ACTIVITY_TYPES[0])
        self.var_duration   = tk.StringVar()
        self.var_distance   = tk.StringVar()
        self.var_subtype    = tk.StringVar()
        self.var_volume     = tk.StringVar()
        self.var_notes      = tk.StringVar()
        self.var_new_session = tk.BooleanVar(value=True)

        # --- Static fields ---
        r = 0
        ttk.Label(form, text="Date:").grid(row=r, column=0, sticky="e", **PAD)
        ttk.Entry(form, textvariable=self.var_date, width=14).grid(
            row=r, column=1, sticky="w", **PAD)
        ttk.Label(form, text="YYYY-MM-DD", foreground="#94a3b8").grid(
            row=r, column=2, sticky="w", padx=(0, 10))

        r += 1
        ttk.Label(form, text="Activity:").grid(row=r, column=0, sticky="e", **PAD)
        act_cb = ttk.Combobox(
            form, textvariable=self.var_activity,
            values=ACTIVITY_TYPES, state="readonly", width=18,
        )
        act_cb.grid(row=r, column=1, sticky="w", **PAD)
        act_cb.bind("<<ComboboxSelected>>", self._on_activity_changed)

        r += 1
        ttk.Label(form, text="Duration (min):").grid(row=r, column=0, sticky="e", **PAD)
        ttk.Entry(form, textvariable=self.var_duration, width=10).grid(
            row=r, column=1, sticky="w", **PAD)

        # --- Dynamic fields (created once) ---
        r += 1
        self.lbl_distance = ttk.Label(form, text="Distance (km):")
        self.ent_distance = ttk.Entry(form, textvariable=self.var_distance, width=10)
        self.lbl_distance.grid(row=r, column=0, sticky="e", **PAD)
        self.ent_distance.grid(row=r, column=1, sticky="w", **PAD)

        r += 1
        self.lbl_subtype = ttk.Label(form, text="Subtype:")
        self.cmb_subtype = ttk.Combobox(
            form, textvariable=self.var_subtype, state="readonly", width=18,
        )
        self.lbl_subtype.grid(row=r, column=0, sticky="e", **PAD)
        self.cmb_subtype.grid(row=r, column=1, sticky="w", **PAD)

        r += 1
        self.lbl_volume = ttk.Label(form, text="Volume (kg):")
        self.ent_volume = ttk.Entry(form, textvariable=self.var_volume, width=10)
        self.lbl_volume.grid(row=r, column=0, sticky="e", **PAD)
        self.ent_volume.grid(row=r, column=1, sticky="w", **PAD)

        r += 1
        ttk.Label(form, text="Notes:").grid(row=r, column=0, sticky="e", **PAD)
        ttk.Entry(form, textvariable=self.var_notes, width=34).grid(
            row=r, column=1, columnspan=2, sticky="w", **PAD)

        r += 1
        ttk.Checkbutton(
            form,
            text="New session  (uncheck if this continues the same session)",
            variable=self.var_new_session,
        ).grid(row=r, column=0, columnspan=3, sticky="w", padx=10, pady=6)

        r += 1
        ttk.Separator(form, orient="horizontal").grid(
            row=r, column=0, columnspan=3, sticky="ew", pady=8)

        r += 1
        ttk.Button(
            form, text="Save Workout", style="Accent.TButton",
            command=self._save,
        ).grid(row=r, column=0, columnspan=3, sticky="w", padx=10, pady=4)

        self._on_activity_changed()

    def _on_activity_changed(self, event=None):
        activity = self.var_activity.get().lower()

        self.var_distance.set("")
        self.var_subtype.set("")
        self.var_volume.set("")

        show_distance = activity in ("running", "skiing")
        show_subtype  = activity in ("running", "strength")
        show_volume   = activity == "strength"

        if show_distance:
            self.lbl_distance.grid()
            self.ent_distance.grid()
        else:
            self.lbl_distance.grid_remove()
            self.ent_distance.grid_remove()

        if show_subtype:
            if activity == "running":
                self.cmb_subtype["values"] = RUNNING_SUBTYPES
                self.var_subtype.set(RUNNING_SUBTYPES[0])
            else:
                self.cmb_subtype["values"] = STRENGTH_SUBTYPES
                self.var_subtype.set(STRENGTH_SUBTYPES[2])
            self.lbl_subtype.grid()
            self.cmb_subtype.grid()
        else:
            self.lbl_subtype.grid_remove()
            self.cmb_subtype.grid_remove()

        if show_volume:
            self.lbl_volume.grid()
            self.ent_volume.grid()
        else:
            self.lbl_volume.grid_remove()
            self.ent_volume.grid_remove()

    def _save(self):
        errors = []

        try:
            date_val = datetime.date.fromisoformat(self.var_date.get().strip())
        except ValueError:
            errors.append("Invalid date. Use YYYY-MM-DD format.")
            date_val = None

        try:
            duration = int(self.var_duration.get().strip())
            if duration <= 0:
                raise ValueError
        except ValueError:
            errors.append("Duration must be a positive whole number (minutes).")
            duration = None

        activity = self.var_activity.get().lower()

        distance: Optional[float] = None
        if activity in ("running", "skiing"):
            try:
                distance = float(self.var_distance.get().strip())
                if distance <= 0:
                    raise ValueError
            except ValueError:
                errors.append("Distance must be a positive number.")

        subtype: Optional[str] = None
        if activity in ("running", "strength"):
            raw = self.var_subtype.get().strip().lower().replace(" ", "_")
            if not raw:
                errors.append("Subtype is required.")
            else:
                subtype = raw

        volume: Optional[float] = None
        if activity == "strength":
            try:
                volume = float(self.var_volume.get().strip())
                if volume <= 0:
                    raise ValueError
            except ValueError:
                errors.append("Volume must be a positive number.")

        if errors:
            messagebox.showerror("Validation error", "\n".join(errors))
            return

        workout = Workout(
            id=str(uuid.uuid4()),
            date=str(date_val),
            type=activity,
            duration_minutes=duration,
            distance_km=distance,
            volume_kg=volume,
            subtype=subtype,
            new_session=self.var_new_session.get(),
            notes=self.var_notes.get().strip(),
        )
        self.store.add_workout(workout)
        self._clear_form()
        self.on_save_callback()
        messagebox.showinfo("Saved", "Workout logged!")

    def _clear_form(self):
        self.var_date.set(str(datetime.date.today()))
        self.var_duration.set("")
        self.var_distance.set("")
        self.var_subtype.set("")
        self.var_volume.set("")
        self.var_notes.set("")
        self.var_new_session.set(True)
        self._on_activity_changed()


# ---------------------------------------------------------------------------
# History
# ---------------------------------------------------------------------------

class HistoryTab(ttk.Frame):
    def __init__(self, parent: ttk.Notebook, store: DataStore, on_delete_callback: Callable):
        super().__init__(parent)
        self.store = store
        self.on_delete_callback = on_delete_callback
        self._build()

    def _build(self):
        # --- Header + filter bar ---
        top = ttk.Frame(self)
        top.pack(fill="x", padx=16, pady=(14, 6))
        ttk.Label(top, text="History", style="Heading.TLabel").pack(side="left")

        filter_frame = ttk.Frame(self)
        filter_frame.pack(fill="x", padx=16, pady=(0, 6))

        ttk.Label(filter_frame, text="Year:").pack(side="left")
        self.var_year = tk.StringVar(value=str(datetime.date.today().year))
        year_spin = ttk.Spinbox(
            filter_frame, from_=2000, to=2100, textvariable=self.var_year,
            width=6, command=self.refresh,
        )
        year_spin.pack(side="left", padx=(4, 14))
        year_spin.bind("<Return>", lambda _: self.refresh())

        ttk.Label(filter_frame, text="Month:").pack(side="left")
        self.var_month = tk.StringVar(value="All")
        month_cb = ttk.Combobox(
            filter_frame, textvariable=self.var_month,
            values=MONTHS, state="readonly", width=5,
        )
        month_cb.pack(side="left", padx=(4, 14))
        month_cb.bind("<<ComboboxSelected>>", lambda _: self.refresh())

        ttk.Label(filter_frame, text="Activity:").pack(side="left")
        self.var_filter_type = tk.StringVar(value="All")
        type_cb = ttk.Combobox(
            filter_frame, textvariable=self.var_filter_type,
            values=["All"] + ACTIVITY_TYPES, state="readonly", width=12,
        )
        type_cb.pack(side="left", padx=(4, 14))
        type_cb.bind("<<ComboboxSelected>>", lambda _: self.refresh())

        # --- Treeview ---
        cols = ("Date", "Type", "Subtype", "Detail", "Duration", "Session", "Notes")
        tree_frame = ttk.Frame(self)
        tree_frame.pack(fill="both", expand=True, padx=16, pady=(0, 6))

        self._tree = ttk.Treeview(tree_frame, columns=cols, show="headings")
        widths = {
            "Date": 95, "Type": 85, "Subtype": 100, "Detail": 110,
            "Duration": 80, "Session": 70, "Notes": 200,
        }
        for col in cols:
            self._tree.heading(col, text=col)
            self._tree.column(
                col, width=widths[col],
                anchor="w" if col == "Notes" else "center",
            )

        for act, colour in ACTIVITY_COLORS.items():
            self._tree.tag_configure(act, background=colour)
        self._tree.tag_configure("alt", background="#f8fafc")

        vsb = ttk.Scrollbar(tree_frame, orient="vertical", command=self._tree.yview)
        self._tree.configure(yscrollcommand=vsb.set)
        self._tree.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")

        # --- Bottom bar ---
        btn_frame = ttk.Frame(self)
        btn_frame.pack(fill="x", padx=16, pady=(0, 10))
        ttk.Button(btn_frame, text="Delete selected",
                   command=self._delete_selected).pack(side="left")

        self._row_ids: dict[str, str] = {}

    def refresh(self):
        for item in self._tree.get_children():
            self._tree.delete(item)
        self._row_ids.clear()

        try:
            year = int(self.var_year.get())
        except ValueError:
            return

        month_str = self.var_month.get()
        month = MONTHS.index(month_str) if month_str != "All" else None

        atype = self.var_filter_type.get()
        activity_type = None if atype == "All" else atype

        workouts = self.store.get_workouts(year=year, month=month, activity_type=activity_type)
        for idx, w in enumerate(workouts):
            detail = _workout_detail(w)
            subtype_display = w.subtype.replace("_", " ").capitalize() if w.subtype else "—"
            sess = "New" if w.new_session else "cont."
            # Activity colour takes priority; fall back to alternating rows
            tag = w.type if w.type in ACTIVITY_COLORS else ("alt" if idx % 2 else "")
            iid = self._tree.insert(
                "", "end",
                values=(w.date, w.type.capitalize(), subtype_display, detail,
                        f"{w.duration_minutes} min", sess, w.notes),
                tags=(tag,),
            )
            self._row_ids[iid] = w.id

    def _delete_selected(self):
        selected = self._tree.selection()
        if not selected:
            messagebox.showinfo("Nothing selected", "Select a row to delete.")
            return
        if not messagebox.askyesno("Confirm delete", f"Delete {len(selected)} workout(s)?"):
            return
        for iid in selected:
            workout_id = self._row_ids.get(iid)
            if workout_id:
                self.store.delete_workout(workout_id)
        self.refresh()
        self.on_delete_callback()


# ---------------------------------------------------------------------------
# Goals
# ---------------------------------------------------------------------------

class GoalsTab(ttk.Frame):
    def __init__(self, parent: ttk.Notebook, store: DataStore):
        super().__init__(parent)
        self.store = store
        self._build()

    def _build(self):
        outer = ttk.Frame(self)
        outer.pack(fill="both", expand=True, padx=30, pady=20)

        ttk.Label(outer, text="Yearly Goals", style="Heading.TLabel").pack(anchor="w", pady=(0, 12))

        form = ttk.Frame(outer)
        form.pack(anchor="nw")

        r = 0
        ttk.Label(form, text="Year:").grid(row=r, column=0, sticky="e", **PAD)
        self.var_year = tk.IntVar(value=datetime.date.today().year)
        ttk.Spinbox(
            form, from_=2000, to=2100, textvariable=self.var_year, width=8,
        ).grid(row=r, column=1, sticky="w", **PAD)

        goal_fields = [
            ("Total km goal:",           "var_total_km"),
            ("Running km goal:",         "var_running_km"),
            ("Skiing km goal:",          "var_skiing_km"),
            ("Total hours goal:",        "var_total_hours"),
            ("Weight volume goal (kg):", "var_total_volume"),
            ("Total sessions goal:",     "var_total_sessions"),
        ]

        self._vars: dict[str, tk.StringVar] = {}
        for label, var_name in goal_fields:
            r += 1
            sv = tk.StringVar()
            self._vars[var_name] = sv
            ttk.Label(form, text=label).grid(row=r, column=0, sticky="e", **PAD)
            ttk.Entry(form, textvariable=sv, width=14).grid(
                row=r, column=1, sticky="w", **PAD)

        r += 1
        ttk.Separator(form, orient="horizontal").grid(
            row=r, column=0, columnspan=2, sticky="ew", pady=10)

        r += 1
        btn_row = ttk.Frame(form)
        btn_row.grid(row=r, column=0, columnspan=2, sticky="w", padx=10)
        ttk.Button(btn_row, text="Load", command=self._load_goals).pack(side="left", padx=(0, 8))
        ttk.Button(btn_row, text="Save Goals", style="Accent.TButton",
                   command=self._save_goals).pack(side="left")

        self._load_goals()

    def _load_goals(self):
        goals = self.store.get_goals()
        self._vars["var_total_km"].set(str(goals.total_km))
        self._vars["var_running_km"].set(str(goals.running_km))
        self._vars["var_skiing_km"].set(str(goals.skiing_km))
        self._vars["var_total_hours"].set(str(goals.total_hours))
        self._vars["var_total_volume"].set(str(goals.total_volume_kg))
        self._vars["var_total_sessions"].set(str(goals.total_sessions))
        self.var_year.set(goals.year)

    def _save_goals(self):
        errors = []
        values: dict[str, float] = {}

        def parse_float(key: str, label: str):
            try:
                v = float(self._vars[key].get().strip())
                if v < 0:
                    raise ValueError
                values[key] = v
            except ValueError:
                errors.append(f"{label} must be a non-negative number.")

        parse_float("var_total_km",      "Total km")
        parse_float("var_running_km",    "Running km")
        parse_float("var_skiing_km",     "Skiing km")
        parse_float("var_total_hours",   "Total hours")
        parse_float("var_total_volume",  "Weight volume")
        parse_float("var_total_sessions","Total sessions")

        if errors:
            messagebox.showerror("Validation error", "\n".join(errors))
            return

        goals = Goals(
            year=self.var_year.get(),
            total_km=values["var_total_km"],
            running_km=values["var_running_km"],
            skiing_km=values["var_skiing_km"],
            total_hours=values["var_total_hours"],
            total_volume_kg=values["var_total_volume"],
            total_sessions=int(values["var_total_sessions"]),
        )
        self.store.save_goals(goals)
        messagebox.showinfo("Saved", "Goals saved!")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _workout_detail(w: Workout) -> str:
    parts = []
    if w.distance_km is not None:
        parts.append(f"{w.distance_km:.1f} km")
    if w.volume_kg is not None:
        parts.append(f"{w.volume_kg:.0f} kg")
    return "  ".join(parts) if parts else "—"
