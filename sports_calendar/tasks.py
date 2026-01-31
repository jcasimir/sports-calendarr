"""
Celery tasks for Sports Calendarr plugin.
"""

import json
import logging
import os
import re
from datetime import datetime, timezone

import requests
from celery import shared_task

# Data file location
DATA_DIR = "/data"
CALENDARS_FILE = os.path.join(DATA_DIR, "sports_calendarr_calendars.json")

logger = logging.getLogger(__name__)


def _get_calendars() -> list:
    """Load calendars from JSON file."""
    try:
        if os.path.exists(CALENDARS_FILE):
            with open(CALENDARS_FILE, "r") as f:
                data = json.load(f)
                return data.get("calendars", [])
    except Exception as e:
        logger.error(f"Failed to load calendars: {e}")
    return []


def _save_calendars(calendars: list) -> bool:
    """Save calendars to JSON file."""
    try:
        os.makedirs(DATA_DIR, exist_ok=True)

        data = {
            "calendars": calendars,
            "updated_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        }

        with open(CALENDARS_FILE, "w") as f:
            json.dump(data, f, indent=2)

        logger.info(f"Saved {len(calendars)} calendar(s) to {CALENDARS_FILE}")
        return True
    except Exception as e:
        logger.error(f"Failed to save calendars: {e}")
        return False


def _ics_datetime_to_iso(ics_dt: str) -> str:
    """Convert ICS datetime (20260131T143000Z) to ISO format."""
    try:
        if ics_dt.endswith("Z"):
            dt = datetime.strptime(ics_dt, "%Y%m%dT%H%M%SZ")
            dt = dt.replace(tzinfo=timezone.utc)
        else:
            dt = datetime.strptime(ics_dt, "%Y%m%dT%H%M%S")
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.isoformat().replace("+00:00", "Z")
    except Exception:
        return ics_dt


def _parse_vevent(block: str) -> dict:
    """Parse a single VEVENT block into a dict."""
    event = {}

    patterns = {
        "uid": r"UID:(.+)",
        "summary": r"SUMMARY:(.+)",
        "description": r"DESCRIPTION:(.+)",
        "location": r"LOCATION:(.+)",
        "dtstart": r"DTSTART(?:;[^:]*)?:(\d{8}T\d{6}Z?)",
        "dtend": r"DTEND(?:;[^:]*)?:(\d{8}T\d{6}Z?)",
    }

    for field, pattern in patterns.items():
        match = re.search(pattern, block, re.MULTILINE)
        if match:
            value = match.group(1).strip()
            event[field] = value

    for dt_field in ["dtstart", "dtend"]:
        if dt_field in event:
            event[dt_field] = _ics_datetime_to_iso(event[dt_field])

    if "dtstart" in event:
        event["start"] = event.pop("dtstart")
    if "dtend" in event:
        event["end"] = event.pop("dtend")
    if "summary" in event:
        event["title"] = event.pop("summary")

    return event if event.get("title") else None


def _parse_ics(ics_content: str) -> list:
    """Parse ICS content and extract VEVENT components."""
    events = []

    event_blocks = re.split(r"BEGIN:VEVENT", ics_content)[1:]

    for block in event_blocks:
        block = "BEGIN:VEVENT" + block
        end_idx = block.find("END:VEVENT")
        if end_idx == -1:
            continue
        block = block[: end_idx + len("END:VEVENT")]

        event = _parse_vevent(block)
        if event:
            events.append(event)

    events.sort(key=lambda e: e.get("start", ""))

    return events


def _fetch_and_parse_ics(url: str) -> list:
    """Fetch an ICS file and parse events from it."""
    response = requests.get(url, timeout=30)
    response.raise_for_status()

    ics_content = response.text
    return _parse_ics(ics_content)


@shared_task(bind=True)
def sync_calendars_task(self):
    """
    Celery task to sync all calendars in the background.

    This fetches ICS files from all configured calendar URLs,
    parses the events, and saves them to the calendars JSON file.
    """
    logger.info("Sports Calendarr: Starting background calendar sync")

    calendars = _get_calendars()

    if not calendars:
        logger.info("Sports Calendarr: No calendars to sync")
        return {"status": "ok", "message": "No calendars to sync"}

    results = []
    total_events = 0
    errors = 0

    for cal in calendars:
        try:
            events = _fetch_and_parse_ics(cal["url"])
            cal["events"] = events
            cal["last_synced"] = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
            total_events += len(events)
            results.append(f"✓ {cal['name']}: {len(events)} events")
            logger.info(f"Sports Calendarr: Synced {cal['name']} - {len(events)} events")
        except Exception as e:
            results.append(f"✗ {cal['name']}: Error - {str(e)}")
            logger.error(f"Sports Calendarr: Failed to sync {cal['name']}: {e}")
            errors += 1

    if not _save_calendars(calendars):
        logger.error("Sports Calendarr: Failed to save synced calendars")
        return {"status": "error", "message": "Failed to save synced calendars"}

    message = f"Synced {len(calendars)} calendar(s), {total_events} total events"
    logger.info(f"Sports Calendarr: {message}")

    return {
        "status": "ok",
        "message": message,
        "calendars_synced": len(calendars),
        "total_events": total_events,
        "errors": errors,
        "details": results,
    }
