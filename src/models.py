"""Data models for parsed baby tracker records."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime


@dataclass
class FeedingRecord:
    start: datetime
    end: datetime
    type: str  # "breast milk", "formula", "fortified breast milk", "solid food"
    method: str  # "bottle", "left breast", "right breast", "both breasts", "parent fed", "self fed"
    amount: float | None = None
    notes: str = ""


@dataclass
class DiaperRecord:
    time: datetime
    wet: bool
    solid: bool
    color: str = ""
    notes: str = ""


@dataclass
class SleepRecord:
    start: datetime
    end: datetime
    notes: str = ""


@dataclass
class TummyTimeRecord:
    start: datetime
    end: datetime
    milestone: str = ""


@dataclass
class PumpingRecord:
    start: datetime
    end: datetime
    amount: float = 0.0
    notes: str = ""


@dataclass
class GrowthRecord:
    date: date
    weight: float | None = None
    height: float | None = None
    head_circumference: float | None = None
    notes: str = ""


@dataclass
class TemperatureRecord:
    time: datetime
    temperature: float
    notes: str = ""


@dataclass
class ParsedData:
    """Container for all parsed records from a backup file."""
    baby_name: str = ""
    birthday: str = ""
    feedings: list[FeedingRecord] = field(default_factory=list)
    diapers: list[DiaperRecord] = field(default_factory=list)
    sleeps: list[SleepRecord] = field(default_factory=list)
    tummy_times: list[TummyTimeRecord] = field(default_factory=list)
    pumpings: list[PumpingRecord] = field(default_factory=list)
    growths: list[GrowthRecord] = field(default_factory=list)
    temperatures: list[TemperatureRecord] = field(default_factory=list)
