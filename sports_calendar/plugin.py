"""
Sports Calendarr - A Dispatcharr plugin for automatic sports recording.

Subscribe to ICS calendars for your favorite teams, and the plugin will
find matching EPG programs and schedule recordings automatically.
"""

import json
import os
import re
import uuid
from datetime import datetime, timezone

import requests

# Data file location (following pattern from other Dispatcharr plugins)
DATA_DIR = "/data"
CALENDARS_FILE = os.path.join(DATA_DIR, "sports_calendarr_calendars.json")


class Plugin:
    name = "Sports Calendarr"
    version = "0.1.5.0"
    description = "Automatic sports recording from ICS calendars"

    fields = [
        {
            "id": "calendar_url",
            "label": "Calendar URL",
            "type": "string",
            "default": "",
            "help_text": "Enter an ICS calendar URL (e.g., https://ics.fixtur.es/v2/team-name.ics)",
        },
        {
            "id": "calendar_name",
            "label": "Calendar Name",
            "type": "string",
            "default": "",
            "help_text": "A friendly name for this calendar (e.g., 'RB Leipzig')",
        },
    ]

    actions = [
        {
            "id": "add_calendar",
            "label": "Add Calendar",
            "description": "Add the calendar URL from the settings above",
        },
        {
            "id": "list_calendars",
            "label": "List Calendars",
            "description": "Show all configured calendars",
        },
        {
            "id": "remove_calendar",
            "label": "Remove Calendar",
            "description": "Remove a calendar by name (set Calendar Name field first)",
            "confirm": {
                "required": True,
                "title": "Remove Calendar?",
                "message": "Are you sure you want to remove this calendar? This cannot be undone.",
            },
        },
        {
            "id": "sync_calendars",
            "label": "Sync All Calendars",
            "description": "Fetch and parse events from all calendar URLs",
        },
        {
            "id": "list_events",
            "label": "List Events",
            "description": "Show upcoming events from all calendars",
        },
    ]

    def run(self, action: str, params: dict, context: dict):
        logger = context.get("logger")
        settings = context.get("settings", {})

        if action == "add_calendar":
            return self._add_calendar(settings, logger)

        if action == "list_calendars":
            return self._list_calendars(logger)

        if action == "remove_calendar":
            return self._remove_calendar(settings, logger)

        if action == "sync_calendars":
            return self._sync_calendars(logger)

        if action == "list_events":
            return self._list_events(logger)

        return {"status": "error", "message": f"Unknown action: {action}"}

    def _get_calendars(self, logger=None) -> list:
        """Load calendars from JSON file."""
        try:
            if os.path.exists(CALENDARS_FILE):
                with open(CALENDARS_FILE, "r") as f:
                    data = json.load(f)
                    return data.get("calendars", [])
        except Exception as e:
            if logger:
                logger.error(f"Failed to load calendars: {e}")
        return []

    def _save_calendars(self, calendars: list, logger) -> bool:
        """Save calendars to JSON file."""
        try:
            # Ensure data directory exists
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

    def _add_calendar(self, settings: dict, logger) -> dict:
        """Add a new calendar to the stored list."""
        url = settings.get("calendar_url", "").strip()
        name = settings.get("calendar_name", "").strip()

        if not url:
            return {"status": "error", "message": "Please enter a Calendar URL in the settings above"}

        if not name:
            return {"status": "error", "message": "Please enter a Calendar Name in the settings above"}

        # Validate URL format (basic check)
        if not url.startswith(("http://", "https://")):
            return {"status": "error", "message": "Calendar URL must start with http:// or https://"}

        # Get existing calendars from file
        calendars = self._get_calendars(logger)

        # Check for duplicate URL
        for cal in calendars:
            if cal.get("url") == url:
                return {"status": "error", "message": f"Calendar with URL '{url}' already exists"}

        # Check for duplicate name
        for cal in calendars:
            if cal.get("name").lower() == name.lower():
                return {"status": "error", "message": f"Calendar with name '{name}' already exists"}

        # Add the new calendar
        new_calendar = {
            "id": str(uuid.uuid4()),
            "name": name,
            "url": url,
            "added_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            "events": [],
            "last_synced": None,
        }
        calendars.append(new_calendar)

        # Save back to file
        if not self._save_calendars(calendars, logger):
            return {"status": "error", "message": "Failed to save calendar"}

        logger.info(f"Sports Calendarr: Added calendar '{name}' ({url})")

        # Automatically queue a sync to fetch events for the new calendar
        sync_message = ""
        try:
            from sports_calendar.tasks import sync_calendars_task

            task = sync_calendars_task.delay()
            sync_message = f" Sync started (task: {task.id[:8]}...)."
            logger.info(f"Sports Calendarr: Auto-queued sync task {task.id}")
        except Exception as e:
            logger.warning(f"Sports Calendarr: Could not auto-queue sync: {e}")
            sync_message = " Use 'Sync All Calendars' to fetch events."

        return {
            "status": "ok",
            "message": f"Added calendar '{name}'.{sync_message}",
            "calendar": new_calendar,
        }

    def _list_calendars(self, logger) -> dict:
        """List all configured calendars."""
        calendars = self._get_calendars(logger)

        if not calendars:
            return {
                "status": "ok",
                "message": "No calendars configured. Add one using the Calendar URL field above.",
                "calendars": [],
            }

        # Format for display
        lines = [f"📅 {len(calendars)} calendar(s) configured:\n"]
        for cal in calendars:
            event_count = len(cal.get("events", []))
            last_synced = cal.get("last_synced", "Never")
            if last_synced and last_synced != "Never":
                # Format the timestamp nicely
                try:
                    dt = datetime.fromisoformat(last_synced.replace("Z", "+00:00"))
                    last_synced = dt.strftime("%Y-%m-%d %H:%M UTC")
                except Exception:
                    pass
            lines.append(f"• {cal.get('name')} ({event_count} events, synced: {last_synced})")

        logger.info(f"Sports Calendarr: Listed {len(calendars)} calendars")

        return {
            "status": "ok",
            "message": "\n".join(lines),
            "calendars": calendars,
        }

    def _list_events(self, logger) -> dict:
        """List upcoming events from all calendars."""
        calendars = self._get_calendars(logger)

        if not calendars:
            return {
                "status": "ok",
                "message": "No calendars configured. Add one first.",
                "events": [],
            }

        # Collect all events with their calendar name
        all_events = []
        for cal in calendars:
            cal_name = cal.get("name", "Unknown")
            for event in cal.get("events", []):
                all_events.append({
                    **event,
                    "calendar": cal_name,
                })

        if not all_events:
            return {
                "status": "ok",
                "message": "No events found. Try 'Sync All Calendars' first.",
                "events": [],
            }

        # Sort by start time
        all_events.sort(key=lambda e: e.get("start", ""))

        # Filter to upcoming events only (from now onwards)
        now = datetime.now(timezone.utc)
        upcoming = []
        past_count = 0
        for event in all_events:
            try:
                start_str = event.get("start", "")
                start_dt = datetime.fromisoformat(start_str.replace("Z", "+00:00"))
                if start_dt >= now:
                    upcoming.append(event)
                else:
                    past_count += 1
            except Exception:
                # If we can't parse the date, include it anyway
                upcoming.append(event)

        # Format for display
        lines = [f"📅 {len(upcoming)} upcoming event(s):\n"]

        for event in upcoming[:20]:  # Limit to 20 to avoid huge popups
            title = event.get("title", "Untitled")
            calendar = event.get("calendar", "")
            start_str = event.get("start", "")

            # Format the date nicely
            try:
                start_dt = datetime.fromisoformat(start_str.replace("Z", "+00:00"))
                date_str = start_dt.strftime("%a %b %d, %H:%M UTC")
            except Exception:
                date_str = start_str

            lines.append(f"• {date_str}: {title} [{calendar}]")

        if len(upcoming) > 20:
            lines.append(f"\n... and {len(upcoming) - 20} more events")

        if past_count > 0:
            lines.append(f"\n({past_count} past events not shown)")

        logger.info(f"Sports Calendarr: Listed {len(upcoming)} upcoming events")

        return {
            "status": "ok",
            "message": "\n".join(lines),
            "events": upcoming,
            "total_upcoming": len(upcoming),
            "past_count": past_count,
        }

    def _remove_calendar(self, settings: dict, logger) -> dict:
        """Remove a calendar by name."""
        name = settings.get("calendar_name", "").strip()

        if not name:
            return {"status": "error", "message": "Please enter the Calendar Name to remove in the settings above"}

        # Get existing calendars from file
        calendars = self._get_calendars(logger)

        # Find calendar by name (case-insensitive)
        found_idx = None
        for idx, cal in enumerate(calendars):
            if cal.get("name", "").lower() == name.lower():
                found_idx = idx
                break

        if found_idx is None:
            return {"status": "error", "message": f"No calendar found with name '{name}'"}

        # Remove the calendar
        removed = calendars.pop(found_idx)

        # Save back to file
        if not self._save_calendars(calendars, logger):
            return {"status": "error", "message": "Failed to remove calendar"}

        logger.info(f"Sports Calendarr: Removed calendar '{removed.get('name')}'")

        return {
            "status": "ok",
            "message": f"Removed calendar '{removed.get('name')}'",
        }

    def _sync_calendars(self, logger) -> dict:
        """Dispatch calendar sync to Celery background task."""
        calendars = self._get_calendars(logger)

        if not calendars:
            return {
                "status": "ok",
                "message": "No calendars to sync. Add one first.",
            }

        # Import and dispatch the Celery task
        try:
            from sports_calendar.tasks import sync_calendars_task

            task = sync_calendars_task.delay()
            logger.info(f"Sports Calendarr: Dispatched sync task {task.id}")

            return {
                "status": "ok",
                "message": f"Calendar sync started in background (task: {task.id[:8]}...). Check 'List Calendars' for results.",
                "task_id": task.id,
            }
        except Exception as e:
            logger.error(f"Sports Calendarr: Failed to dispatch sync task: {e}")
            # Fall back to synchronous sync if Celery is unavailable
            logger.info("Sports Calendarr: Falling back to synchronous sync")
            return self._sync_calendars_sync(logger)

    def _sync_calendars_sync(self, logger) -> dict:
        """Synchronous fallback for calendar sync (used when Celery unavailable)."""
        calendars = self._get_calendars(logger)

        results = []
        total_events = 0

        for cal in calendars:
            try:
                events = self._fetch_and_parse_ics(cal["url"], logger)
                cal["events"] = events
                cal["last_synced"] = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
                total_events += len(events)
                results.append(f"✓ {cal['name']}: {len(events)} events")
                logger.info(f"Sports Calendarr: Synced {cal['name']} - {len(events)} events")
            except Exception as e:
                results.append(f"✗ {cal['name']}: Error - {str(e)}")
                logger.error(f"Sports Calendarr: Failed to sync {cal['name']}: {e}")

        # Save updated calendars
        if not self._save_calendars(calendars, logger):
            return {"status": "error", "message": "Failed to save synced calendars"}

        message = f"Synced {len(calendars)} calendar(s), {total_events} total events:\n\n" + "\n".join(results)

        return {
            "status": "ok",
            "message": message,
            "calendars": calendars,
        }

    def _fetch_and_parse_ics(self, url: str, logger) -> list:
        """Fetch an ICS file and parse events from it."""
        response = requests.get(url, timeout=30)
        response.raise_for_status()

        ics_content = response.text
        return self._parse_ics(ics_content, logger)

    def _parse_ics(self, ics_content: str, logger) -> list:
        """Parse ICS content and extract VEVENT components."""
        events = []

        # Split into event blocks
        event_blocks = re.split(r"BEGIN:VEVENT", ics_content)[1:]  # Skip header

        for block in event_blocks:
            block = "BEGIN:VEVENT" + block
            end_idx = block.find("END:VEVENT")
            if end_idx == -1:
                continue
            block = block[: end_idx + len("END:VEVENT")]

            event = self._parse_vevent(block)
            if event:
                events.append(event)

        # Sort by start time
        events.sort(key=lambda e: e.get("start", ""))

        return events

    def _parse_vevent(self, block: str) -> dict:
        """Parse a single VEVENT block into a dict."""
        event = {}

        # Extract common fields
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
                # Handle line continuations (lines starting with space/tab)
                # ICS format allows long values to wrap with leading whitespace
                event[field] = value

        # Convert datetime strings to ISO format
        for dt_field in ["dtstart", "dtend"]:
            if dt_field in event:
                event[dt_field] = self._ics_datetime_to_iso(event[dt_field])

        # Rename for clarity
        if "dtstart" in event:
            event["start"] = event.pop("dtstart")
        if "dtend" in event:
            event["end"] = event.pop("dtend")
        if "summary" in event:
            event["title"] = event.pop("summary")

        return event if event.get("title") else None

    def _ics_datetime_to_iso(self, ics_dt: str) -> str:
        """Convert ICS datetime (20260131T143000Z) to ISO format."""
        try:
            # Handle with or without Z suffix
            if ics_dt.endswith("Z"):
                dt = datetime.strptime(ics_dt, "%Y%m%dT%H%M%SZ")
                dt = dt.replace(tzinfo=timezone.utc)
            else:
                dt = datetime.strptime(ics_dt, "%Y%m%dT%H%M%S")
                # Assume UTC if no timezone specified
                dt = dt.replace(tzinfo=timezone.utc)
            return dt.isoformat().replace("+00:00", "Z")
        except Exception:
            return ics_dt  # Return as-is if parsing fails
