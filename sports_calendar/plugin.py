"""
Sports Calendarr - A Dispatcharr plugin for automatic sports recording.

Subscribe to ICS calendars for your favorite teams, and the plugin will
find matching EPG programs and schedule recordings automatically.
"""


class Plugin:
    name = "Sports Calendarr"
    version = "0.1.0"
    description = "Automatic sports recording from ICS calendars"

    fields = []

    actions = [
        {
            "id": "hello",
            "label": "Say Hello",
            "description": "Test that the plugin is working",
        },
    ]

    def run(self, action: str, params: dict, context: dict):
        logger = context.get("logger")

        if action == "hello":
            logger.info("Sports Calendarr says hello!")
            return {
                "status": "ok",
                "message": "Hello from Sports Calendarr! 🏈⚽🏀",
            }

        return {"status": "error", "message": f"Unknown action: {action}"}
