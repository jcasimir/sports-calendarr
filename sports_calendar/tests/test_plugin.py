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
