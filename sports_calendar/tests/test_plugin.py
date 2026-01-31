"""
Unit tests for Sports Calendarr plugin.
"""

import pytest
from unittest.mock import MagicMock, patch, mock_open
import json

from sports_calendar.plugin import Plugin, CALENDARS_FILE


class TestPlugin:
    """Test the Plugin class."""

    @pytest.fixture
    def plugin(self):
        """Create a fresh plugin instance for each test."""
        return Plugin()

    @pytest.fixture
    def mock_logger(self):
        """Create a mock logger."""
        return MagicMock()

    @pytest.fixture
    def mock_context(self, mock_logger):
        """Create a mock context with empty settings."""
        return {
            "settings": {},
            "logger": mock_logger,
        }


class TestPluginMetadata(TestPlugin):
    """Test plugin metadata."""

    def test_plugin_has_name(self, plugin):
        assert plugin.name == "Sports Calendarr"

    def test_plugin_has_version(self, plugin):
        assert "0.1" in plugin.version

    def test_plugin_has_description(self, plugin):
        assert "sports" in plugin.description.lower()

    def test_plugin_has_fields(self, plugin):
        assert len(plugin.fields) >= 2
        field_ids = [f["id"] for f in plugin.fields]
        assert "calendar_url" in field_ids
        assert "calendar_name" in field_ids

    def test_plugin_has_actions(self, plugin):
        action_ids = [a["id"] for a in plugin.actions]
        assert "add_calendar" in action_ids
        assert "list_calendars" in action_ids
        assert "remove_calendar" in action_ids


class TestAddCalendar(TestPlugin):
    """Test the add_calendar action."""

    def test_add_calendar_requires_url(self, plugin, mock_context):
        """Should fail if no URL provided."""
        mock_context["settings"]["calendar_name"] = "Test Calendar"
        mock_context["settings"]["calendar_url"] = ""

        result = plugin.run("add_calendar", {}, mock_context)

        assert result["status"] == "error"
        assert "URL" in result["message"]

    def test_add_calendar_requires_name(self, plugin, mock_context):
        """Should fail if no name provided."""
        mock_context["settings"]["calendar_url"] = "https://example.com/cal.ics"
        mock_context["settings"]["calendar_name"] = ""

        result = plugin.run("add_calendar", {}, mock_context)

        assert result["status"] == "error"
        assert "Name" in result["message"]

    def test_add_calendar_validates_url_format(self, plugin, mock_context):
        """Should reject invalid URL formats."""
        mock_context["settings"]["calendar_url"] = "not-a-url"
        mock_context["settings"]["calendar_name"] = "Test"

        result = plugin.run("add_calendar", {}, mock_context)

        assert result["status"] == "error"
        assert "http" in result["message"].lower()

    @patch.object(Plugin, "_save_calendars", return_value=True)
    @patch.object(Plugin, "_get_calendars", return_value=[])
    def test_add_calendar_success(self, mock_get, mock_save, plugin, mock_context):
        """Should successfully add a valid calendar."""
        mock_context["settings"]["calendar_url"] = "https://example.com/cal.ics"
        mock_context["settings"]["calendar_name"] = "Test Calendar"

        result = plugin.run("add_calendar", {}, mock_context)

        assert result["status"] == "ok"
        assert "Test Calendar" in result["message"]
        assert result["calendar"]["name"] == "Test Calendar"
        assert result["calendar"]["url"] == "https://example.com/cal.ics"
        assert "id" in result["calendar"]
        assert "added_at" in result["calendar"]
        mock_save.assert_called_once()

    @patch.object(Plugin, "_save_calendars", return_value=True)
    @patch.object(Plugin, "_get_calendars")
    def test_add_calendar_prevents_duplicate_url(self, mock_get, mock_save, plugin, mock_context):
        """Should reject duplicate calendar URLs."""
        mock_get.return_value = [
            {"id": "123", "name": "Existing", "url": "https://example.com/cal.ics"}
        ]
        mock_context["settings"]["calendar_url"] = "https://example.com/cal.ics"
        mock_context["settings"]["calendar_name"] = "New Name"

        result = plugin.run("add_calendar", {}, mock_context)

        assert result["status"] == "error"
        assert "already exists" in result["message"]
        mock_save.assert_not_called()

    @patch.object(Plugin, "_save_calendars", return_value=True)
    @patch.object(Plugin, "_get_calendars")
    def test_add_calendar_prevents_duplicate_name(self, mock_get, mock_save, plugin, mock_context):
        """Should reject duplicate calendar names (case-insensitive)."""
        mock_get.return_value = [
            {"id": "123", "name": "Test Calendar", "url": "https://example.com/old.ics"}
        ]
        mock_context["settings"]["calendar_url"] = "https://example.com/new.ics"
        mock_context["settings"]["calendar_name"] = "test calendar"  # lowercase

        result = plugin.run("add_calendar", {}, mock_context)

        assert result["status"] == "error"
        assert "already exists" in result["message"]
        mock_save.assert_not_called()


class TestListCalendars(TestPlugin):
    """Test the list_calendars action."""

    @patch.object(Plugin, "_get_calendars", return_value=[])
    def test_list_calendars_empty(self, mock_get, plugin, mock_context):
        """Should handle empty calendar list."""
        result = plugin.run("list_calendars", {}, mock_context)

        assert result["status"] == "ok"
        assert result["calendars"] == []
        assert "No calendars" in result["message"]

    @patch.object(Plugin, "_get_calendars")
    def test_list_calendars_with_calendars(self, mock_get, plugin, mock_context):
        """Should list all configured calendars."""
        mock_get.return_value = [
            {"id": "1", "name": "Calendar One", "url": "https://example.com/one.ics"},
            {"id": "2", "name": "Calendar Two", "url": "https://example.com/two.ics"},
        ]

        result = plugin.run("list_calendars", {}, mock_context)

        assert result["status"] == "ok"
        assert len(result["calendars"]) == 2
        assert "Calendar One" in result["message"]
        assert "Calendar Two" in result["message"]
        assert "2 calendar(s)" in result["message"]


class TestListEvents(TestPlugin):
    """Test the list_events action."""

    @patch.object(Plugin, "_get_calendars", return_value=[])
    def test_list_events_no_calendars(self, mock_get, plugin, mock_context):
        """Should handle no calendars."""
        result = plugin.run("list_events", {}, mock_context)

        assert result["status"] == "ok"
        assert "No calendars" in result["message"]

    @patch.object(Plugin, "_get_calendars")
    def test_list_events_no_events(self, mock_get, plugin, mock_context):
        """Should handle calendars with no events."""
        mock_get.return_value = [
            {"id": "1", "name": "Empty Cal", "url": "https://example.com/empty.ics", "events": []},
        ]

        result = plugin.run("list_events", {}, mock_context)

        assert result["status"] == "ok"
        assert "No upcoming events" in result["message"]

    @patch.object(Plugin, "_get_calendars")
    def test_list_events_shows_next_per_calendar(self, mock_get, plugin, mock_context):
        """Should show only the next upcoming event per calendar."""
        mock_get.return_value = [
            {
                "id": "1",
                "name": "Team A",
                "url": "https://example.com/a.ics",
                "events": [
                    {"title": "Game 1", "start": "2099-02-15T19:00:00Z"},
                    {"title": "Game 2", "start": "2099-02-20T18:00:00Z"},
                ],
            },
            {
                "id": "2",
                "name": "Team B",
                "url": "https://example.com/b.ics",
                "events": [
                    {"title": "Match X", "start": "2099-02-17T20:00:00Z"},
                ],
            },
        ]

        result = plugin.run("list_events", {}, mock_context)

        assert result["status"] == "ok"
        # Should only have 2 events (one per calendar)
        assert len(result["events"]) == 2
        # Should show the earliest event for Team A (Game 1, not Game 2)
        assert "Game 1" in result["message"]
        assert "Game 2" not in result["message"]
        assert "Match X" in result["message"]
        assert "Team A" in result["message"]
        assert "Team B" in result["message"]

    @patch.object(Plugin, "_get_calendars")
    def test_list_events_filters_past(self, mock_get, plugin, mock_context):
        """Should filter out past events."""
        mock_get.return_value = [
            {
                "id": "1",
                "name": "Team A",
                "url": "https://example.com/a.ics",
                "events": [
                    {"title": "Past Game", "start": "2020-01-01T19:00:00Z"},
                    {"title": "Future Game", "start": "2099-12-31T19:00:00Z"},
                ],
            },
        ]

        result = plugin.run("list_events", {}, mock_context)

        assert result["status"] == "ok"
        assert len(result["events"]) == 1
        assert "Future Game" in result["message"]
        assert "Past Game" not in result["message"]

    def test_list_events_action_in_actions_list(self, plugin):
        """Should have list_events in actions list."""
        action_ids = [a["id"] for a in plugin.actions]
        assert "list_events" in action_ids


class TestRemoveCalendar(TestPlugin):
    """Test the remove_calendar action."""

    def test_remove_calendar_requires_name(self, plugin, mock_context):
        """Should fail if no name provided."""
        mock_context["settings"]["calendar_name"] = ""

        result = plugin.run("remove_calendar", {}, mock_context)

        assert result["status"] == "error"
        assert "Name" in result["message"]

    @patch.object(Plugin, "_get_calendars", return_value=[])
    def test_remove_calendar_not_found(self, mock_get, plugin, mock_context):
        """Should fail if calendar not found."""
        mock_context["settings"]["calendar_name"] = "Nonexistent"

        result = plugin.run("remove_calendar", {}, mock_context)

        assert result["status"] == "error"
        assert "No calendar found" in result["message"]

    @patch.object(Plugin, "_save_calendars", return_value=True)
    @patch.object(Plugin, "_get_calendars")
    def test_remove_calendar_success(self, mock_get, mock_save, plugin, mock_context):
        """Should successfully remove an existing calendar."""
        mock_get.return_value = [
            {"id": "1", "name": "Calendar One", "url": "https://example.com/one.ics"},
            {"id": "2", "name": "Calendar Two", "url": "https://example.com/two.ics"},
        ]
        mock_context["settings"]["calendar_name"] = "Calendar One"

        result = plugin.run("remove_calendar", {}, mock_context)

        assert result["status"] == "ok"
        assert "Calendar One" in result["message"]
        mock_save.assert_called_once()
        # Verify the calendar was removed from the list passed to save
        saved_calendars = mock_save.call_args[0][0]
        assert len(saved_calendars) == 1
        assert saved_calendars[0]["name"] == "Calendar Two"

    @patch.object(Plugin, "_save_calendars", return_value=True)
    @patch.object(Plugin, "_get_calendars")
    def test_remove_calendar_case_insensitive(self, mock_get, mock_save, plugin, mock_context):
        """Should find calendar by name case-insensitively."""
        mock_get.return_value = [
            {"id": "1", "name": "Test Calendar", "url": "https://example.com/test.ics"},
        ]
        mock_context["settings"]["calendar_name"] = "TEST CALENDAR"  # uppercase

        result = plugin.run("remove_calendar", {}, mock_context)

        assert result["status"] == "ok"
        mock_save.assert_called_once()


class TestUnknownAction(TestPlugin):
    """Test handling of unknown actions."""

    def test_unknown_action_returns_error(self, plugin, mock_context):
        """Should return error for unknown action."""
        result = plugin.run("unknown_action", {}, mock_context)

        assert result["status"] == "error"
        assert "Unknown action" in result["message"]


class TestFileStorage(TestPlugin):
    """Test file-based storage methods."""

    @patch("builtins.open", mock_open(read_data='{"calendars": [{"id": "1", "name": "Test"}]}'))
    @patch("os.path.exists", return_value=True)
    def test_get_calendars_reads_file(self, mock_exists, plugin, mock_logger):
        """Should read calendars from JSON file."""
        calendars = plugin._get_calendars(mock_logger)

        assert len(calendars) == 1
        assert calendars[0]["name"] == "Test"

    @patch("os.path.exists", return_value=False)
    def test_get_calendars_returns_empty_when_no_file(self, mock_exists, plugin, mock_logger):
        """Should return empty list when file doesn't exist."""
        calendars = plugin._get_calendars(mock_logger)

        assert calendars == []

    def test_save_calendars_writes_file(self, plugin, mock_logger, tmp_path):
        """Should write calendars to JSON file."""
        import sports_calendar.plugin as plugin_module

        # Temporarily override the paths to use tmp_path
        original_dir = plugin_module.DATA_DIR
        original_file = plugin_module.CALENDARS_FILE
        plugin_module.DATA_DIR = str(tmp_path)
        plugin_module.CALENDARS_FILE = str(tmp_path / "test_calendars.json")

        try:
            calendars = [{"id": "1", "name": "Test", "url": "https://example.com"}]
            result = plugin._save_calendars(calendars, mock_logger)

            assert result is True
            # Verify the file was written
            import json
            with open(plugin_module.CALENDARS_FILE, "r") as f:
                data = json.load(f)
            assert data["calendars"] == calendars
        finally:
            plugin_module.DATA_DIR = original_dir
            plugin_module.CALENDARS_FILE = original_file


class TestICSParsing(TestPlugin):
    """Test ICS calendar parsing."""

    def test_parse_vevent_extracts_fields(self, plugin):
        """Should extract standard VEVENT fields."""
        vevent = """BEGIN:VEVENT
UID:test-123@example.com
SUMMARY:Team A vs Team B
DTSTART:20260215T190000Z
DTEND:20260215T210000Z
LOCATION:Stadium Name
DESCRIPTION:Championship match
END:VEVENT"""

        event = plugin._parse_vevent(vevent)

        assert event["uid"] == "test-123@example.com"
        assert event["title"] == "Team A vs Team B"
        assert event["location"] == "Stadium Name"
        assert event["description"] == "Championship match"
        assert "start" in event
        assert "end" in event

    def test_parse_vevent_handles_missing_fields(self, plugin):
        """Should handle events with only required fields."""
        vevent = """BEGIN:VEVENT
UID:minimal-123
SUMMARY:Minimal Event
DTSTART:20260301T120000Z
END:VEVENT"""

        event = plugin._parse_vevent(vevent)

        assert event["title"] == "Minimal Event"
        assert "start" in event
        assert "location" not in event
        assert "description" not in event

    def test_parse_vevent_returns_none_without_summary(self, plugin):
        """Should return None if no SUMMARY field."""
        vevent = """BEGIN:VEVENT
UID:no-title-123
DTSTART:20260301T120000Z
END:VEVENT"""

        event = plugin._parse_vevent(vevent)

        assert event is None

    def test_ics_datetime_to_iso_with_z(self, plugin):
        """Should convert ICS datetime with Z suffix."""
        result = plugin._ics_datetime_to_iso("20260215T190000Z")

        assert result == "2026-02-15T19:00:00Z"

    def test_ics_datetime_to_iso_without_z(self, plugin):
        """Should convert ICS datetime without Z suffix (assumes UTC)."""
        result = plugin._ics_datetime_to_iso("20260215T190000")

        assert result == "2026-02-15T19:00:00Z"

    def test_parse_ics_extracts_multiple_events(self, plugin, mock_logger):
        """Should extract all events from ICS content."""
        ics_content = """BEGIN:VCALENDAR
VERSION:2.0
BEGIN:VEVENT
UID:event-1
SUMMARY:Game 1
DTSTART:20260201T180000Z
END:VEVENT
BEGIN:VEVENT
UID:event-2
SUMMARY:Game 2
DTSTART:20260208T190000Z
END:VEVENT
BEGIN:VEVENT
UID:event-3
SUMMARY:Game 3
DTSTART:20260215T200000Z
END:VEVENT
END:VCALENDAR"""

        events = plugin._parse_ics(ics_content, mock_logger)

        assert len(events) == 3
        assert events[0]["title"] == "Game 1"
        assert events[1]["title"] == "Game 2"
        assert events[2]["title"] == "Game 3"

    def test_parse_ics_sorts_by_start_time(self, plugin, mock_logger):
        """Should sort events by start time."""
        ics_content = """BEGIN:VCALENDAR
BEGIN:VEVENT
UID:late-event
SUMMARY:Late Game
DTSTART:20260315T200000Z
END:VEVENT
BEGIN:VEVENT
UID:early-event
SUMMARY:Early Game
DTSTART:20260115T180000Z
END:VEVENT
BEGIN:VEVENT
UID:mid-event
SUMMARY:Middle Game
DTSTART:20260215T190000Z
END:VEVENT
END:VCALENDAR"""

        events = plugin._parse_ics(ics_content, mock_logger)

        assert events[0]["title"] == "Early Game"
        assert events[1]["title"] == "Middle Game"
        assert events[2]["title"] == "Late Game"


class TestSyncCalendars(TestPlugin):
    """Test the sync_calendars action."""

    @patch.object(Plugin, "_get_calendars", return_value=[])
    def test_sync_calendars_empty(self, mock_get, plugin, mock_context):
        """Should handle empty calendar list."""
        result = plugin.run("sync_calendars", {}, mock_context)

        assert result["status"] == "ok"
        assert "No calendars to sync" in result["message"]

    @patch("sports_calendar.plugin.sync_calendars_task", create=True)
    @patch.object(Plugin, "_get_calendars")
    def test_sync_calendars_dispatches_celery_task(self, mock_get, mock_task, plugin, mock_context):
        """Should dispatch Celery task when calendars exist."""
        mock_get.return_value = [
            {"id": "1", "name": "Team A", "url": "https://example.com/a.ics", "events": []},
        ]
        mock_task_instance = MagicMock()
        mock_task_instance.id = "test-task-id-12345"
        mock_task.delay.return_value = mock_task_instance

        # Patch the import inside _sync_calendars
        with patch.dict("sys.modules", {"sports_calendar.tasks": MagicMock(sync_calendars_task=mock_task)}):
            result = plugin.run("sync_calendars", {}, mock_context)

        assert result["status"] == "ok"
        assert "background" in result["message"].lower()
        assert "task_id" in result

    @patch.object(Plugin, "_sync_calendars_sync")
    @patch.object(Plugin, "_get_calendars")
    def test_sync_calendars_falls_back_to_sync(self, mock_get, mock_sync_sync, plugin, mock_context):
        """Should fall back to synchronous sync when Celery unavailable."""
        mock_get.return_value = [
            {"id": "1", "name": "Team A", "url": "https://example.com/a.ics", "events": []},
        ]
        mock_sync_sync.return_value = {"status": "ok", "message": "Sync complete"}

        # Create a mock module that raises ImportError when sync_calendars_task is accessed
        mock_module = MagicMock()
        mock_module.sync_calendars_task.delay.side_effect = Exception("Celery not available")

        # Force import to use our mock that raises an exception
        with patch.dict("sys.modules", {"sports_calendar.tasks": mock_module}):
            result = plugin.run("sync_calendars", {}, mock_context)

        # Should have called the sync fallback
        mock_sync_sync.assert_called_once()

    @patch.object(Plugin, "_save_calendars", return_value=True)
    @patch.object(Plugin, "_fetch_and_parse_ics")
    @patch.object(Plugin, "_get_calendars")
    def test_sync_calendars_sync_success(self, mock_get, mock_fetch, mock_save, plugin, mock_context):
        """Should sync all calendars synchronously (fallback method)."""
        mock_get.return_value = [
            {"id": "1", "name": "Team A", "url": "https://example.com/a.ics", "events": []},
            {"id": "2", "name": "Team B", "url": "https://example.com/b.ics", "events": []},
        ]
        mock_fetch.side_effect = [
            [{"title": "Game 1", "start": "2026-02-15T19:00:00Z"}],
            [{"title": "Game 2", "start": "2026-02-16T20:00:00Z"}, {"title": "Game 3", "start": "2026-02-17T18:00:00Z"}],
        ]

        result = plugin._sync_calendars_sync(mock_context["logger"])

        assert result["status"] == "ok"
        assert "2 calendar(s)" in result["message"]
        assert "3 total events" in result["message"]
        assert "Team A" in result["message"]
        assert "Team B" in result["message"]
        mock_save.assert_called_once()

    @patch.object(Plugin, "_save_calendars", return_value=True)
    @patch.object(Plugin, "_fetch_and_parse_ics")
    @patch.object(Plugin, "_get_calendars")
    def test_sync_calendars_sync_handles_fetch_error(self, mock_get, mock_fetch, mock_save, plugin, mock_context):
        """Should report errors for individual calendar failures (sync fallback)."""
        mock_get.return_value = [
            {"id": "1", "name": "Good Calendar", "url": "https://example.com/good.ics", "events": []},
            {"id": "2", "name": "Bad Calendar", "url": "https://example.com/bad.ics", "events": []},
        ]
        mock_fetch.side_effect = [
            [{"title": "Game 1", "start": "2026-02-15T19:00:00Z"}],
            Exception("Connection timeout"),
        ]

        result = plugin._sync_calendars_sync(mock_context["logger"])

        assert result["status"] == "ok"
        assert "Good Calendar" in result["message"]
        assert "1 events" in result["message"]
        assert "Bad Calendar" in result["message"]
        assert "Error" in result["message"]

    @patch("requests.get")
    def test_fetch_and_parse_ics_makes_request(self, mock_requests, plugin, mock_logger):
        """Should fetch ICS content from URL."""
        mock_response = MagicMock()
        mock_response.text = """BEGIN:VCALENDAR
BEGIN:VEVENT
UID:test-1
SUMMARY:Test Game
DTSTART:20260215T190000Z
END:VEVENT
END:VCALENDAR"""
        mock_response.raise_for_status = MagicMock()
        mock_requests.return_value = mock_response

        events = plugin._fetch_and_parse_ics("https://example.com/calendar.ics", mock_logger)

        mock_requests.assert_called_once_with("https://example.com/calendar.ics", timeout=30)
        assert len(events) == 1
        assert events[0]["title"] == "Test Game"

    def test_sync_calendars_action_in_actions_list(self, plugin):
        """Should have sync_calendars in actions list."""
        action_ids = [a["id"] for a in plugin.actions]
        assert "sync_calendars" in action_ids


class TestCeleryTasks(TestPlugin):
    """Test the Celery tasks module."""

    @patch("sports_calendar.tasks.requests.get")
    @patch("sports_calendar.tasks._save_calendars", return_value=True)
    @patch("sports_calendar.tasks._get_calendars")
    def test_sync_calendars_task(self, mock_get, mock_save, mock_requests):
        """Should sync calendars in Celery task."""
        from sports_calendar.tasks import sync_calendars_task

        mock_get.return_value = [
            {"id": "1", "name": "Team A", "url": "https://example.com/a.ics", "events": []},
        ]
        mock_response = MagicMock()
        mock_response.text = """BEGIN:VCALENDAR
BEGIN:VEVENT
UID:test-1
SUMMARY:Test Game
DTSTART:20260215T190000Z
END:VEVENT
END:VCALENDAR"""
        mock_response.raise_for_status = MagicMock()
        mock_requests.return_value = mock_response

        # Call the task function directly (not via Celery)
        result = sync_calendars_task()

        assert result["status"] == "ok"
        assert result["calendars_synced"] == 1
        assert result["total_events"] == 1
        mock_save.assert_called_once()

    def test_tasks_parse_ics(self):
        """Should parse ICS content in tasks module."""
        from sports_calendar.tasks import _parse_ics

        ics_content = """BEGIN:VCALENDAR
BEGIN:VEVENT
UID:event-1
SUMMARY:Game 1
DTSTART:20260201T180000Z
END:VEVENT
END:VCALENDAR"""

        events = _parse_ics(ics_content)

        assert len(events) == 1
        assert events[0]["title"] == "Game 1"