from __future__ import annotations

import json
import os
import uuid
from dataclasses import dataclass, field
from datetime import date
from typing import Optional

DATA_FILE = os.path.join(os.path.dirname(__file__), "data.json")

ACTIVITY_TYPES = ["Running", "Skiing", "Strength", "Stretching", "Yoga"]
RUNNING_SUBTYPES = ["Outdoors", "Treadmill"]
STRENGTH_SUBTYPES = ["Legs", "Upper Body", "Full Body"]


@dataclass
class Workout:
    id: str
    date: str               # ISO "YYYY-MM-DD"
    type: str               # "running"|"skiing"|"strength"|"stretching"
    duration_minutes: int
    distance_km: Optional[float]
    volume_kg: Optional[float]
    subtype: Optional[str]  # running: "outdoors"|"treadmill"; strength: "legs"|"upper_body"|"full_body"
    new_session: bool       # False = continuation of previous session
    notes: str

    @classmethod
    def from_dict(cls, d: dict) -> Workout:
        return cls(
            id=d["id"],
            date=d["date"],
            type=d["type"],
            duration_minutes=int(d["duration_minutes"]),
            distance_km=d.get("distance_km"),
            volume_kg=d.get("volume_kg"),
            subtype=d.get("subtype"),
            new_session=d.get("new_session", True),
            notes=d.get("notes", ""),
        )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "date": self.date,
            "type": self.type,
            "duration_minutes": self.duration_minutes,
            "distance_km": self.distance_km,
            "volume_kg": self.volume_kg,
            "subtype": self.subtype,
            "new_session": self.new_session,
            "notes": self.notes,
        }


@dataclass
class Goals:
    year: int
    total_km: float = 0.0
    running_km: float = 0.0
    skiing_km: float = 0.0
    total_hours: float = 0.0
    total_volume_kg: float = 0.0
    total_sessions: int = 0

    @classmethod
    def from_dict(cls, d: dict) -> Goals:
        return cls(
            year=int(d["year"]),
            total_km=float(d.get("total_km", 0)),
            running_km=float(d.get("running_km", 0)),
            skiing_km=float(d.get("skiing_km", 0)),
            total_hours=float(d.get("total_hours", 0)),
            total_volume_kg=float(d.get("total_volume_kg", 0)),
            total_sessions=int(d.get("total_sessions", 0)),
        )

    def to_dict(self) -> dict:
        return {
            "year": self.year,
            "total_km": self.total_km,
            "running_km": self.running_km,
            "skiing_km": self.skiing_km,
            "total_hours": self.total_hours,
            "total_volume_kg": self.total_volume_kg,
            "total_sessions": self.total_sessions,
        }

    @classmethod
    def default(cls, year: int) -> Goals:
        return cls(year=year)


class DataStore:
    def __init__(self, path: str = DATA_FILE):
        self._path = path
        self._workouts: list[Workout] = []
        self._goals: Goals = Goals.default(date.today().year)

    def load(self) -> None:
        if not os.path.exists(self._path):
            return
        with open(self._path, "r", encoding="utf-8") as f:
            data = json.load(f)
        self._workouts = [Workout.from_dict(w) for w in data.get("workouts", [])]
        if "goals" in data:
            self._goals = Goals.from_dict(data["goals"])

    def save(self) -> None:
        tmp = self._path + ".tmp"
        data = {
            "workouts": [w.to_dict() for w in self._workouts],
            "goals": self._goals.to_dict(),
        }
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        os.replace(tmp, self._path)

    # --- Workouts ---

    def add_workout(self, workout: Workout) -> None:
        self._workouts.append(workout)
        self.save()

    def delete_workout(self, workout_id: str) -> None:
        self._workouts = [w for w in self._workouts if w.id != workout_id]
        self.save()

    def get_workouts(
        self,
        year: Optional[int] = None,
        month: Optional[int] = None,
        activity_type: Optional[str] = None,
    ) -> list[Workout]:
        result = self._workouts
        if year is not None:
            result = [w for w in result if w.date.startswith(str(year))]
        if month is not None:
            result = [w for w in result if int(w.date.split("-")[1]) == month]
        if activity_type is not None:
            result = [w for w in result if w.type == activity_type.lower()]
        return sorted(result, key=lambda w: w.date, reverse=True)

    # --- Goals ---

    def save_goals(self, goals: Goals) -> None:
        self._goals = goals
        self.save()

    def get_goals(self) -> Goals:
        return self._goals

    # --- Aggregates ---

    def _workouts_for_year(self, year: int) -> list[Workout]:
        return [w for w in self._workouts if w.date.startswith(str(year))]

    def total_km(self, year: int) -> float:
        return sum(
            w.distance_km for w in self._workouts_for_year(year)
            if w.distance_km is not None
        )

    def km_by_type(self, activity: str, year: int) -> float:
        return sum(
            w.distance_km for w in self._workouts_for_year(year)
            if w.type == activity.lower() and w.distance_km is not None
        )

    def total_hours(self, year: int) -> float:
        return sum(w.duration_minutes for w in self._workouts_for_year(year)) / 60.0

    def total_volume_kg(self, year: int) -> float:
        return sum(
            w.volume_kg for w in self._workouts_for_year(year)
            if w.volume_kg is not None
        )

    def total_sessions(self, year: int) -> int:
        return sum(1 for w in self._workouts_for_year(year) if w.new_session)
