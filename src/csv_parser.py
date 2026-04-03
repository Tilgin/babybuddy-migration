"""Parse Baby Tracker CSV export files from a zip archive."""

from __future__ import annotations

import csv
import io
import logging
import zipfile
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from src.models import (
    DiaperRecord,
    FeedingRecord,
    GrowthRecord,
    ParsedData,
    PumpingRecord,
    SleepRecord,
)
from src.settings import TIMEZONE

logger = logging.getLogger(__name__)

TZ = ZoneInfo(TIMEZONE)

# Date format used in Baby Tracker CSV exports: "3/17/26 23:52"
DATE_FORMAT = "%m/%d/%y %H:%M"


def _parse_date(date_str: str) -> datetime:
    dt = datetime.strptime(date_str.strip(), DATE_FORMAT)
    return dt.replace(tzinfo=TZ)


def _parse_float(value: str) -> float | None:
    """Parse float, handling comma as decimal separator."""
    value = value.strip().replace(",", ".")
    if not value:
        return None
    try:
        return float(value)
    except ValueError:
        return None


def _parse_diapers(rows: list[dict]) -> list[DiaperRecord]:
    records = []
    for row in rows:
        try:
            status = row.get("Status", "").strip().lower()
            wet = status in ("wet", "mixed")
            solid = status in ("dirty", "mixed")
            records.append(DiaperRecord(
                time=_parse_date(row["Time"]),
                wet=wet,
                solid=solid,
                notes=row.get("Note", "").strip(),
            ))
        except Exception:
            logger.exception("Failed to parse diaper row: %s", row)
    return records


def _parse_nursing(rows: list[dict]) -> list[FeedingRecord]:
    records = []
    for row in rows:
        try:
            start = _parse_date(row["Time"])
            left_min = _parse_float(row.get("Left duration (min)", "") or "")
            right_min = _parse_float(row.get("Right Duration (min)", "") or "")
            total_min = _parse_float(row.get("Total (min)", "") or "")
            notes = row.get("Note", "").strip()

            has_left = left_min is not None and left_min > 0
            has_right = right_min is not None and right_min > 0

            if has_left and has_right:
                method = "both breasts"
                duration = total_min or (left_min + right_min)
            elif has_left:
                method = "left breast"
                duration = left_min
            elif has_right:
                method = "right breast"
                duration = right_min
            else:
                duration = total_min or 0
                start_side = row.get("Start side", "").strip().lower()
                method = f"{start_side} breast" if start_side else "both breasts"

            end = start + timedelta(minutes=duration or 0)
            records.append(FeedingRecord(
                start=start,
                end=end,
                type="breast milk",
                method=method,
                notes=notes,
            ))
        except Exception:
            logger.exception("Failed to parse nursing row: %s", row)
    return records


def _parse_expressed(rows: list[dict]) -> list[FeedingRecord]:
    records = []
    for row in rows:
        try:
            start = _parse_date(row["Time"])
            amount = _parse_float(row.get("Amount (ml)", "") or "")
            notes = row.get("Note", "").strip()
            records.append(FeedingRecord(
                start=start,
                end=start,
                type="breast milk",
                method="bottle",
                amount=amount,
                notes=notes,
            ))
        except Exception:
            logger.exception("Failed to parse expressed row: %s", row)
    return records


def _parse_sleep(rows: list[dict]) -> list[SleepRecord]:
    records = []
    for row in rows:
        try:
            start = _parse_date(row["Time"])
            duration_min = _parse_float(row.get("Duration (min)", "") or "")
            end = start + timedelta(minutes=duration_min or 0)
            records.append(SleepRecord(
                start=start,
                end=end,
                notes=row.get("Note", "").strip(),
            ))
        except Exception:
            logger.exception("Failed to parse sleep row: %s", row)
    return records


def _parse_growth(rows: list[dict]) -> list[GrowthRecord]:
    records = []
    for row in rows:
        try:
            dt = _parse_date(row["Time"])
            weight = _parse_float(row.get("Weight (kg)", "") or "")
            height = _parse_float(row.get("Length (cm)", "") or "")
            head = _parse_float(row.get("Head Size (cm)", "") or "")
            records.append(GrowthRecord(
                date=dt.date(),
                weight=weight,
                height=height,
                head_circumference=head,
                notes=row.get("Note", "").strip(),
            ))
        except Exception:
            logger.exception("Failed to parse growth row: %s", row)
    return records


def _parse_pump(rows: list[dict]) -> list[PumpingRecord]:
    records = []
    for row in rows:
        try:
            start = _parse_date(row["Time"])
            total_min = _parse_float(row.get("Total duration (min)", "") or "")
            end = start + timedelta(minutes=total_min or 0)
            total_amount = _parse_float(row.get("Total amount (ml)", "") or "")
            left_amount = _parse_float(row.get("Left Amount (ml)", "") or "")
            right_amount = _parse_float(row.get("Right Amount (ml)", "") or "")
            amount = total_amount or ((left_amount or 0) + (right_amount or 0))
            records.append(PumpingRecord(
                start=start,
                end=end,
                amount=amount or 0.0,
                notes=row.get("Note", "").strip(),
            ))
        except Exception:
            logger.exception("Failed to parse pump row: %s", row)
    return records


def _read_csv(zf: zipfile.ZipFile, name: str) -> list[dict]:
    with zf.open(name) as f:
        text = f.read().decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(text))
    return list(reader)


def is_csv_zip(file_path: Path) -> bool:
    """Return True if the zip contains CSV files (Baby Tracker export)."""
    with zipfile.ZipFile(file_path, "r") as zf:
        return any(n.endswith(".csv") for n in zf.namelist())


def parse_csv_zip(file_path: Path) -> ParsedData:
    """Parse a Baby Tracker CSV export zip and return structured data."""
    logger.info("Parsing CSV export: %s", file_path)
    parsed = ParsedData(baby_name="", birthday="")

    with zipfile.ZipFile(file_path, "r") as zf:
        names = zf.namelist()
        logger.debug("Archive contents: %s", names)

        for name in names:
            lower = name.lower()
            rows = _read_csv(zf, name)
            if not rows:
                continue

            if "diaper" in lower:
                parsed.diapers.extend(_parse_diapers(rows))
                logger.info("  diapers: %d records", len(parsed.diapers))
            elif "nursing" in lower:
                parsed.feedings.extend(_parse_nursing(rows))
                logger.info("  nursing feedings: %d records", len(parsed.feedings))
            elif "expressed" in lower:
                feeds_before = len(parsed.feedings)
                parsed.feedings.extend(_parse_expressed(rows))
                logger.info("  expressed feedings: %d records", len(parsed.feedings) - feeds_before)
            elif "sleep" in lower:
                parsed.sleeps.extend(_parse_sleep(rows))
                logger.info("  sleeps: %d records", len(parsed.sleeps))
            elif "growth" in lower:
                parsed.growths.extend(_parse_growth(rows))
                logger.info("  growth: %d records", len(parsed.growths))
            elif "pump" in lower:
                parsed.pumpings.extend(_parse_pump(rows))
                logger.info("  pumpings: %d records", len(parsed.pumpings))
            else:
                logger.warning("Unrecognized CSV file, skipping: %s", name)

    # Infer baby name from first diaper/feeding record if available
    if not parsed.baby_name:
        with zipfile.ZipFile(file_path, "r") as zf:
            for name in zf.namelist():
                if name.endswith(".csv"):
                    rows = _read_csv(zf, name)
                    if rows and "Baby" in rows[0]:
                        parsed.baby_name = rows[0]["Baby"].strip()
                        break

    return parsed
