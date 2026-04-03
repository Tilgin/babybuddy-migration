"""Parse Amila/Nighp Baby Tracker .abt backup files.

.abt files are ZIP archives containing baby.json with all records.
"""

from __future__ import annotations

import json
import logging
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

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
from src.settings import TIMEZONE

logger = logging.getLogger(__name__)

TZ = ZoneInfo(TIMEZONE)

# Date format used in .abt files: "2024-01-15 14:30:00 +0000"
DATE_FORMAT = "%Y-%m-%d %H:%M:%S %z"


def parse_date(date_str: str) -> datetime:
    """Parse a date string from the .abt file into a timezone-aware datetime."""
    dt = datetime.strptime(date_str, DATE_FORMAT)
    return dt.astimezone(TZ)


def _parse_feeding(record: dict) -> FeedingRecord:
    subtype = record.get("subtype", "").upper()

    # Map subtype to BabyBuddy method and type
    if subtype in ("LEFT_BREAST", "LEFT"):
        method = "left breast"
        feed_type = "breast milk"
    elif subtype in ("RIGHT_BREAST", "RIGHT"):
        method = "right breast"
        feed_type = "breast milk"
    elif subtype in ("BOTH_BREASTS", "BOTH"):
        method = "both breasts"
        feed_type = "breast milk"
    elif subtype == "BOTTLE":
        method = "bottle"
        # Bottle could be formula or breast milk — default to breast milk
        feed_type = "breast milk"
    elif "FORMULA" in subtype:
        method = "bottle"
        feed_type = "formula"
    elif "SOLID" in subtype:
        method = "parent fed"
        feed_type = "solid food"
    else:
        # Fallback
        method = "bottle"
        feed_type = "breast milk"

    amount = record.get("amount")
    if amount and amount != 0:
        amount = float(amount)
    else:
        amount = None

    return FeedingRecord(
        start=parse_date(record["fromDate"]),
        end=parse_date(record["toDate"]),
        type=feed_type,
        method=method,
        amount=amount,
        notes=record.get("details", "") or "",
    )


def _parse_diaper(record: dict) -> DiaperRecord:
    subtype = record.get("subtype", "").upper()
    return DiaperRecord(
        time=parse_date(record["fromDate"]),
        wet="PEE" in subtype,
        solid="POO" in subtype,
        notes=record.get("details", "") or "",
    )


def _parse_sleep(record: dict) -> SleepRecord:
    return SleepRecord(
        start=parse_date(record["fromDate"]),
        end=parse_date(record["toDate"]),
        notes=record.get("details", "") or "",
    )


def _parse_tummy_time(record: dict) -> TummyTimeRecord:
    return TummyTimeRecord(
        start=parse_date(record["fromDate"]),
        end=parse_date(record["toDate"]),
        milestone=record.get("details", "") or "",
    )


def _parse_pump(record: dict) -> PumpingRecord:
    amount = record.get("amount", 0)
    return PumpingRecord(
        start=parse_date(record["fromDate"]),
        end=parse_date(record["toDate"]),
        amount=float(amount) if amount else 0.0,
        notes=record.get("details", "") or "",
    )


def _parse_growth(record: dict) -> GrowthRecord:
    """Parse growth/measurement records.

    Growth records may have weight, height, or head circumference
    encoded in the details or amount fields.
    """
    details = record.get("details", "") or ""
    subtype = record.get("subtype", "").upper()
    amount = record.get("amount", 0)
    date_val = parse_date(record["fromDate"]).date()

    weight = None
    height = None
    head = None

    if "WEIGHT" in subtype:
        weight = float(amount) if amount else None
    elif "HEIGHT" in subtype or "LENGTH" in subtype:
        height = float(amount) if amount else None
    elif "HEAD" in subtype:
        head = float(amount) if amount else None

    return GrowthRecord(
        date=date_val,
        weight=weight,
        height=height,
        head_circumference=head,
        notes=details,
    )


def _parse_temperature(record: dict) -> TemperatureRecord:
    amount = record.get("amount", 0)
    return TemperatureRecord(
        time=parse_date(record["fromDate"]),
        temperature=float(amount) if amount else 0.0,
        notes=record.get("details", "") or "",
    )


def parse_abt(file_path: Path) -> ParsedData:
    """Parse an .abt backup file and return structured data."""
    logger.info("Parsing %s", file_path)

    with zipfile.ZipFile(file_path, "r") as zf:
        names = zf.namelist()
        logger.debug("Archive contents: %s", names)

        # Find the JSON data file
        json_file = None
        for name in names:
            if name.endswith(".json"):
                json_file = name
                break

        if not json_file:
            raise ValueError(f"No JSON file found in {file_path}. Contents: {names}")

        with zf.open(json_file) as f:
            data = json.load(f)

    parsed = ParsedData(
        baby_name=data.get("name", ""),
        birthday=data.get("birthday", ""),
    )

    records = data.get("records", [])
    logger.info("Processing %d records", len(records))

    skipped_types: dict[str, int] = {}

    for record in records:
        record_type = record.get("type", "").upper()

        try:
            if record_type == "FEEDING":
                parsed.feedings.append(_parse_feeding(record))
            elif record_type == "DIAPERING":
                parsed.diapers.append(_parse_diaper(record))
            elif record_type == "SLEEPING":
                parsed.sleeps.append(_parse_sleep(record))
            elif record_type in ("TUMMY_TIME", "TUMMYTIME"):
                parsed.tummy_times.append(_parse_tummy_time(record))
            elif record_type in ("PUMP", "PUMPING"):
                parsed.pumpings.append(_parse_pump(record))
            elif record_type in ("GROWTH", "MEASUREMENT"):
                parsed.growths.append(_parse_growth(record))
            elif record_type in ("TEMPERATURE", "HEALTH"):
                parsed.temperatures.append(_parse_temperature(record))
            else:
                skipped_types[record_type] = skipped_types.get(record_type, 0) + 1
        except Exception:
            logger.exception("Failed to parse record: %s", record)

    if skipped_types:
        logger.warning("Skipped record types: %s", skipped_types)

    logger.info(
        "Parsed: %d feedings, %d diapers, %d sleeps, %d tummy times, "
        "%d pumpings, %d growths, %d temperatures",
        len(parsed.feedings),
        len(parsed.diapers),
        len(parsed.sleeps),
        len(parsed.tummy_times),
        len(parsed.pumpings),
        len(parsed.growths),
        len(parsed.temperatures),
    )

    return parsed
