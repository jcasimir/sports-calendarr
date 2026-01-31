"""
Sports Calendarr - A Dispatcharr plugin for automatic sports recording.

Subscribe to ICS calendars for your favorite teams, and the plugin will
find matching EPG programs and schedule recordings automatically.
"""

import json
import os
import uuid
from datetime import datetime, timezone

# Data file location (following pattern from other Dispatcharr plugins)
DATA_DIR = "/data"
CALENDARS_FILE = os.path.join(DATA_DIR, "sports_calendarr_calendars.json")


class Plugin:
    name = "Sports Calendarr"
    version = "0.1.1.2"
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
        }
        calendars.append(new_calendar)

        # Save back to file
        if not self._save_calendars(calendars, logger):
            return {"status": "error", "message": "Failed to save calendar"}

        logger.info(f"Sports Calendarr: Added calendar '{name}' ({url})")

        return {
            "status": "ok",
            "message": f"Added calendar '{name}'",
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
            lines.append(f"• {cal.get('name')} - {cal.get('url')}")

        logger.info(f"Sports Calendarr: Listed {len(calendars)} calendars")

        return {
            "status": "ok",
            "message": "\n".join(lines),
            "calendars": calendars,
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
