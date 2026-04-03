"""Pipeline orchestrator: parse -> map -> delete existing -> import."""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from src.abt_parser import parse_abt
from src.csv_parser import is_csv_zip, parse_csv_zip
from src.importer import import_all
from src.mapper import map_all

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)


def run(file_path: str, dry_run: bool = False) -> dict:
    """Run the full pipeline on a backup file.

    Args:
        file_path: Path to the .abt or .zip backup file.
        dry_run: If True, parse and map but don't modify BabyBuddy.

    Returns:
        Summary dict with counts per resource type.
    """
    backup_path = Path(file_path)
    if not backup_path.exists():
        logger.error("File not found: %s", file_path)
        sys.exit(1)

    # Step 1: Parse (auto-detect format)
    logger.info("Parsing %s ...", backup_path.name)
    if backup_path.suffix == ".zip" and is_csv_zip(backup_path):
        parsed = parse_csv_zip(backup_path)
    else:
        parsed = parse_abt(backup_path)
    logger.info("Baby: %s (birthday: %s)", parsed.baby_name, parsed.birthday)

    # Step 2: Map to BabyBuddy payloads
    logger.info("Mapping records to BabyBuddy format...")
    mapped = map_all(parsed)

    total_records = sum(len(v) for v in mapped.values())
    logger.info("Total records to import: %d", total_records)

    if total_records == 0:
        logger.info("No records to import.")
        return {}

    # Step 3: Import (delete-then-create)
    if dry_run:
        logger.info("=== DRY RUN — no changes will be made ===")

    summary = import_all(mapped, dry_run=dry_run)

    # Step 4: Summary
    logger.info("=== Import Summary ===")
    for resource, counts in summary.items():
        if counts["total"] > 0:
            logger.info(
                "  %s: %d deleted, %d created (of %d)",
                resource, counts["deleted"], counts["created"], counts["total"],
            )
    logger.info("=== Done ===")
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Import Baby Tracker backup into BabyBuddy")
    parser.add_argument("--file", type=str, required=True,
                        help="Path to .abt or .zip backup file")
    parser.add_argument("--dry-run", action="store_true",
                        help="Parse and map without importing")
    args = parser.parse_args()

    run(file_path=args.file, dry_run=args.dry_run)


if __name__ == "__main__":
    main()
