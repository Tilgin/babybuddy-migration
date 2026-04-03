"""BabyBuddy API client with delete-then-create import strategy."""

from __future__ import annotations

import logging
import time

import httpx

from src.settings import BABYBUDDY_API_KEY, BABYBUDDY_URL, CHILD_ID

logger = logging.getLogger(__name__)

# Delay between API calls to avoid overwhelming the Pi
REQUEST_DELAY = 0.1  # 100ms
MAX_RETRIES = 3
RETRY_BASE_DELAY = 1.0  # seconds


def _client() -> httpx.Client:
    return httpx.Client(
        base_url=f"{BABYBUDDY_URL}/api",
        headers={
            "Authorization": f"Token {BABYBUDDY_API_KEY}",
            "Content-Type": "application/json",
        },
        timeout=30.0,
    )


def _request_with_retry(client: httpx.Client, method: str, url: str, **kwargs) -> httpx.Response:
    """Make an HTTP request with exponential backoff retry on 5xx errors."""
    for attempt in range(MAX_RETRIES):
        response = getattr(client, method)(url, **kwargs)

        if response.status_code < 500:
            return response

        delay = RETRY_BASE_DELAY * (2 ** attempt)
        logger.warning(
            "Server error %d on %s %s, retrying in %.1fs (attempt %d/%d)",
            response.status_code, method.upper(), url, delay, attempt + 1, MAX_RETRIES,
        )
        time.sleep(delay)

    return response  # Return last response after all retries


def delete_all_records(resource: str, dry_run: bool = False) -> int:
    """Delete all records of a given type for the configured child.

    Returns the number of records deleted.
    """
    deleted = 0

    with _client() as client:
        # Paginate through all records
        offset = 0
        limit = 100
        record_ids: list[int] = []

        while True:
            params = {"child": CHILD_ID, "limit": limit, "offset": offset}
            resp = _request_with_retry(client, "get", f"/{resource}/", params=params)

            if resp.status_code != 200:
                logger.error("Failed to list %s: %d %s", resource, resp.status_code, resp.text)
                break

            data = resp.json()
            results = data.get("results", [])
            record_ids.extend(r["id"] for r in results)

            if not data.get("next"):
                break
            offset += limit

        if not record_ids:
            logger.info("No existing %s records to delete", resource)
            return 0

        logger.info("Deleting %d existing %s records%s", len(record_ids), resource,
                     " (dry run)" if dry_run else "")

        if dry_run:
            return len(record_ids)

        for record_id in record_ids:
            resp = _request_with_retry(client, "delete", f"/{resource}/{record_id}/")
            if resp.status_code == 204:
                deleted += 1
            else:
                logger.error("Failed to delete %s/%d: %d %s",
                             resource, record_id, resp.status_code, resp.text)
            time.sleep(REQUEST_DELAY)

    logger.info("Deleted %d %s records", deleted, resource)
    return deleted


def create_records(resource: str, payloads: list[dict], dry_run: bool = False) -> int:
    """Create records via the BabyBuddy API.

    Returns the number of successfully created records.
    """
    if not payloads:
        return 0

    if dry_run:
        logger.info("Would create %d %s records (dry run)", len(payloads), resource)
        for p in payloads[:3]:
            logger.info("  Sample: %s", p)
        if len(payloads) > 3:
            logger.info("  ... and %d more", len(payloads) - 3)
        return len(payloads)

    created = 0
    errors = 0

    with _client() as client:
        for i, payload in enumerate(payloads):
            resp = _request_with_retry(client, "post", f"/{resource}/", json=payload)

            if resp.status_code in (200, 201):
                created += 1
            elif resp.status_code == 400:
                # Validation error — log and skip
                errors += 1
                if errors <= 5:
                    logger.warning("Validation error for %s: %s — payload: %s",
                                   resource, resp.text, payload)
                elif errors == 6:
                    logger.warning("Suppressing further validation errors for %s...", resource)
            else:
                errors += 1
                logger.error("Failed to create %s: %d %s", resource, resp.status_code, resp.text)

            time.sleep(REQUEST_DELAY)

            # Progress logging every 100 records
            if (i + 1) % 100 == 0:
                logger.info("  %s: %d/%d created", resource, created, i + 1)

    logger.info("Created %d/%d %s records (%d errors)", created, len(payloads), resource, errors)
    return created


def import_all(mapped_data: dict[str, list[dict]], dry_run: bool = False) -> dict[str, dict]:
    """Import all mapped data into BabyBuddy using delete-then-create strategy.

    Returns a summary dict with counts per resource.
    """
    summary: dict[str, dict] = {}

    for resource, payloads in mapped_data.items():
        if not payloads:
            summary[resource] = {"deleted": 0, "created": 0, "total": 0}
            continue

        logger.info("=== Importing %s (%d records) ===", resource, len(payloads))

        deleted = delete_all_records(resource, dry_run=dry_run)
        created = create_records(resource, payloads, dry_run=dry_run)

        summary[resource] = {
            "deleted": deleted,
            "created": created,
            "total": len(payloads),
        }

    return summary
