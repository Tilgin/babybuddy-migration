"""Map parsed records to BabyBuddy API payloads."""

from __future__ import annotations

from src.models import (
    DiaperRecord,
    FeedingRecord,
    GrowthRecord,
    ParsedData,
    PumpingRecord,
    SleepRecord,
    TemperatureRecord,
    TummyTimeRecord,
)
from src.settings import CHILD_ID


def _fmt_dt(dt) -> str:
    """Format datetime as ISO 8601 string."""
    return dt.isoformat()


def map_feeding(record: FeedingRecord) -> dict:
    payload = {
        "child": CHILD_ID,
        "start": _fmt_dt(record.start),
        "end": _fmt_dt(record.end),
        "type": record.type,
        "method": record.method,
    }
    if record.amount is not None:
        payload["amount"] = record.amount
    if record.notes:
        payload["notes"] = record.notes
    return payload


def map_diaper(record: DiaperRecord) -> dict:
    payload = {
        "child": CHILD_ID,
        "time": _fmt_dt(record.time),
        "wet": record.wet,
        "solid": record.solid,
    }
    if record.color:
        payload["color"] = record.color
    if record.notes:
        payload["notes"] = record.notes
    return payload


def map_sleep(record: SleepRecord) -> dict:
    payload = {
        "child": CHILD_ID,
        "start": _fmt_dt(record.start),
        "end": _fmt_dt(record.end),
    }
    if record.notes:
        payload["notes"] = record.notes
    return payload


def map_tummy_time(record: TummyTimeRecord) -> dict:
    payload = {
        "child": CHILD_ID,
        "start": _fmt_dt(record.start),
        "end": _fmt_dt(record.end),
    }
    if record.milestone:
        payload["milestone"] = record.milestone
    return payload


def map_pumping(record: PumpingRecord) -> dict:
    payload = {
        "child": CHILD_ID,
        "start": _fmt_dt(record.start),
        "end": _fmt_dt(record.end),
        "amount": record.amount,
    }
    if record.notes:
        payload["notes"] = record.notes
    return payload


def map_weight(record: GrowthRecord) -> dict | None:
    if record.weight is None:
        return None
    payload = {
        "child": CHILD_ID,
        "weight": record.weight,
        "date": record.date.isoformat(),
    }
    if record.notes:
        payload["notes"] = record.notes
    return payload


def map_height(record: GrowthRecord) -> dict | None:
    if record.height is None:
        return None
    payload = {
        "child": CHILD_ID,
        "height": record.height,
        "date": record.date.isoformat(),
    }
    if record.notes:
        payload["notes"] = record.notes
    return payload


def map_head_circumference(record: GrowthRecord) -> dict | None:
    if record.head_circumference is None:
        return None
    payload = {
        "child": CHILD_ID,
        "head_circumference": record.head_circumference,
        "date": record.date.isoformat(),
    }
    if record.notes:
        payload["notes"] = record.notes
    return payload


def map_temperature(record: TemperatureRecord) -> dict:
    payload = {
        "child": CHILD_ID,
        "temperature": record.temperature,
        "time": _fmt_dt(record.time),
    }
    if record.notes:
        payload["notes"] = record.notes
    return payload


def map_all(data: ParsedData) -> dict[str, list[dict]]:
    """Map all parsed records to BabyBuddy API payloads.

    Returns a dict keyed by API resource name.
    """
    result: dict[str, list[dict]] = {
        "feedings": [map_feeding(r) for r in data.feedings],
        "changes": [map_diaper(r) for r in data.diapers],
        "sleep": [map_sleep(r) for r in data.sleeps],
        "tummy-times": [map_tummy_time(r) for r in data.tummy_times],
        "pumping": [map_pumping(r) for r in data.pumpings],
        "temperature": [map_temperature(r) for r in data.temperatures],
    }

    # Growth records split into separate endpoints
    weights = [map_weight(r) for r in data.growths]
    result["weight"] = [w for w in weights if w is not None]

    heights = [map_height(r) for r in data.growths]
    result["height"] = [h for h in heights if h is not None]

    heads = [map_head_circumference(r) for r in data.growths]
    result["head-circumference"] = [h for h in heads if h is not None]

    return result
