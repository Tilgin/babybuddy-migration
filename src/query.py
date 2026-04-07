"""CLI for querying and analyzing BabyBuddy data."""

from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from datetime import datetime
from zoneinfo import ZoneInfo

import httpx

from src.settings import BABYBUDDY_API_KEY, BABYBUDDY_URL, CHILD_ID, TIMEZONE

TZ = ZoneInfo(TIMEZONE)


def _headers() -> dict:
    return {"Authorization": f"Token {BABYBUDDY_API_KEY}"}


def _get_all(endpoint: str) -> list[dict]:
    results = []
    url = f"{BABYBUDDY_URL}/api/{endpoint}/?child={CHILD_ID}&limit=200&ordering=time"
    while url:
        r = httpx.get(url, headers=_headers())
        r.raise_for_status()
        data = r.json()
        results.extend(data["results"])
        url = data.get("next")
    return results


def _get_all_ordered(endpoint: str, order_field: str = "start") -> list[dict]:
    results = []
    url = f"{BABYBUDDY_URL}/api/{endpoint}/?child={CHILD_ID}&limit=200&ordering={order_field}"
    while url:
        r = httpx.get(url, headers=_headers())
        r.raise_for_status()
        data = r.json()
        results.extend(data["results"])
        url = data.get("next")
    return results


def _parse_dt(s: str) -> datetime:
    return datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(TZ)


def _week_label(entries: list[dict], time_field: str = "time") -> str:
    dates = [_parse_dt(e[time_field]) for e in entries]
    return f'W{min(dates).isocalendar()[1]} ({min(dates).strftime("%b %d")}-{max(dates).strftime("%b %d")})'


def summary() -> None:
    counts = {}
    for ep, field in [("feedings", "start"), ("changes", "time"), ("sleep", "start"), ("pumping", "start")]:
        r = httpx.get(f"{BABYBUDDY_URL}/api/{ep}/?child={CHILD_ID}&limit=1", headers=_headers())
        counts[ep] = r.json()["count"]

    latest_feeding = httpx.get(f"{BABYBUDDY_URL}/api/feedings/?child={CHILD_ID}&limit=1&ordering=-start", headers=_headers()).json()["results"][0]
    latest_diaper = httpx.get(f"{BABYBUDDY_URL}/api/changes/?child={CHILD_ID}&limit=1&ordering=-time", headers=_headers()).json()["results"][0]
    latest_sleep = httpx.get(f"{BABYBUDDY_URL}/api/sleep/?child={CHILD_ID}&limit=1&ordering=-start", headers=_headers()).json()["results"][0]
    latest_weight = httpx.get(f"{BABYBUDDY_URL}/api/weight/?child={CHILD_ID}&limit=1&ordering=-date", headers=_headers()).json()["results"][0]
    latest_height = httpx.get(f"{BABYBUDDY_URL}/api/height/?child={CHILD_ID}&limit=1&ordering=-date", headers=_headers()).json()["results"][0]

    out = {
        "counts": counts,
        "latest_feeding": latest_feeding,
        "latest_diaper": latest_diaper,
        "latest_sleep": latest_sleep,
        "latest_weight": latest_weight,
        "latest_height": latest_height,
    }
    print(json.dumps(out, indent=2))


def feedings_weekly() -> None:
    records = _get_all_ordered("feedings", "start")
    weeks: dict = defaultdict(lambda: {"day": [], "night": []})
    for f in records:
        start = _parse_dt(f["start"])
        end = _parse_dt(f["end"])
        duration = (end - start).total_seconds() / 60
        period = "day" if 8 <= start.hour < 20 else "night"
        weeks[start.isocalendar()[1]][period].append({"start": start, "duration": duration, "method": f["method"]})

    rows = []
    for week in sorted(weeks.keys()):
        all_w = weeks[week]["day"] + weeks[week]["night"]
        dates = [e["start"] for e in all_w]
        label = f'W{week} ({min(dates).strftime("%b %d")}-{max(dates).strftime("%b %d")})'
        for period in ["day", "night"]:
            entries = weeks[week][period]
            durations = [e["duration"] for e in entries if e["duration"] > 0]
            rows.append({
                "week": label,
                "period": period,
                "count": len(entries),
                "avg_duration_min": round(sum(durations) / len(durations), 1) if durations else 0,
                "total_duration_min": round(sum(durations), 0),
            })
    print(json.dumps(rows, indent=2))


def diapers_weekly() -> None:
    records = _get_all("changes")
    weeks: dict = defaultdict(lambda: {"day": [], "night": []})
    for c in records:
        t = _parse_dt(c["time"])
        period = "day" if 8 <= t.hour < 20 else "night"
        weeks[t.isocalendar()[1]][period].append({
            "time": t, "wet": c["wet"], "solid": c["solid"], "hour": t.hour
        })

    rows = []
    for week in sorted(weeks.keys()):
        all_w = weeks[week]["day"] + weeks[week]["night"]
        dates = [e["time"] for e in all_w]
        label = f'W{week} ({min(dates).strftime("%b %d")}-{max(dates).strftime("%b %d")})'
        for period in ["day", "night"]:
            entries = weeks[week][period]
            rows.append({
                "week": label,
                "period": period,
                "count": len(entries),
                "wet_only": sum(1 for e in entries if e["wet"] and not e["solid"]),
                "solid_only": sum(1 for e in entries if e["solid"] and not e["wet"]),
                "mixed": sum(1 for e in entries if e["wet"] and e["solid"]),
                "avg_hour": round(sum(e["hour"] for e in entries) / len(entries), 1) if entries else 0,
            })
    print(json.dumps(rows, indent=2))


def sleep_weekly() -> None:
    records = _get_all_ordered("sleep", "start")
    weeks: dict = defaultdict(list)
    for s in records:
        start = _parse_dt(s["start"])
        end = _parse_dt(s["end"])
        duration = (end - start).total_seconds() / 60
        period = "day" if 8 <= start.hour < 20 else "night"
        weeks[start.isocalendar()[1]].append({
            "start": start, "end": end, "duration": duration, "period": period
        })

    rows = []
    for week in sorted(weeks.keys()):
        entries = weeks[week]
        dates = [e["start"] for e in entries]
        label = f'W{week} ({min(dates).strftime("%b %d")}-{max(dates).strftime("%b %d")})'
        for period in ["day", "night"]:
            period_entries = [e for e in entries if e["period"] == period]
            durations = [e["duration"] for e in period_entries]
            rows.append({
                "week": label,
                "period": period,
                "count": len(period_entries),
                "avg_duration_min": round(sum(durations) / len(durations), 1) if durations else 0,
                "total_duration_min": round(sum(durations), 0),
            })
    print(json.dumps(rows, indent=2))


COMMANDS = {
    "summary": summary,
    "feedings": feedings_weekly,
    "diapers": diapers_weekly,
    "sleep": sleep_weekly,
}


def main() -> None:
    parser = argparse.ArgumentParser(description="Query BabyBuddy data")
    parser.add_argument("command", choices=list(COMMANDS.keys()))
    args = parser.parse_args()
    COMMANDS[args.command]()


if __name__ == "__main__":
    main()
