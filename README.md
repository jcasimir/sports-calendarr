# Sports Calendarr ⚽📅

**Never miss another game.** A [Dispatcharr](https://github.com/Dispatcharr/Dispatcharr) plugin that automatically schedules recordings for your favorite sports teams.

## The Problem 😤

You're a sports fan. Maybe you follow RB Leipzig in the Bundesliga, or you're tracking Chelsea's Champions League run. You've got your IPTV setup dialed in with Dispatcharr, but here's the thing: sports schedules are *chaos*. Games get moved for TV, rescheduled for weather, pushed around for international breaks.

Manually checking schedules and setting up recordings? That's for people who have time. You don't have time. You have *games to watch*.

## The Solution 🎯

Sports Calendarr connects ICS calendar feeds (like the ones from [Fixtur.es](https://www.fixtur.es/)) to Dispatcharr's EPG and recording system. Subscribe to calendars for your teams, and the plugin handles the rest:

1. **Subscribe** to ICS calendars for your teams
2. **Sync** events automatically from those calendars
3. **Match** calendar events to EPG programs *(coming soon)*
4. **Record** automatically when games air *(coming soon)*

No more missed matches. No more "I forgot to set the recording." Just sports, automatically captured.

## Installation 🛠️

1. Copy the `sports_calendar` folder to your Dispatcharr plugins directory:
   ```
   /app/data/plugins/sports_calendar/
   ```

2. Restart Dispatcharr

3. Enable the plugin in Settings → Plugins

## Usage 📺

### Adding a Calendar

1. Go to **Fixtur.es** and find your team
2. Copy the ICS calendar URL (looks like `https://ics.fixtur.es/v2/team-name.ics`)
3. In Dispatcharr, go to Settings → Plugins → Sports Calendarr
4. Enter the Calendar URL and a friendly name (like "RB Leipzig")
5. Click **Add Calendar**

The plugin will automatically sync events from the calendar.

### Managing Calendars

- **List Calendars** - See all your subscribed calendars and their sync status
- **List Events** - View the next upcoming event for each calendar
- **Sync All Calendars** - Manually refresh events from all calendar sources
- **Remove Calendar** - Delete a calendar subscription

## Current Features ✅

- [x] Add/remove calendar subscriptions
- [x] Fetch and parse ICS calendar feeds
- [x] Background sync via Celery
- [x] View upcoming events per calendar
- [x] Persistent storage across restarts

## Roadmap 🚀

- [ ] EPG matching - find programs that match calendar events
- [ ] Auto-schedule recordings when matches are found
- [ ] Periodic background sync (Celery beat)
- [ ] Channel preferences per calendar
- [ ] Match confidence scoring

## Calendar Sources 📆

This plugin works with any standard ICS calendar feed. We recommend:

- **[Fixtur.es](https://www.fixtur.es/)** - Comprehensive sports fixture calendars for teams worldwide

## Thanks 🙏

This project builds on the shoulders of giants:

- **[Dispatcharr](https://github.com/Dispatcharr/Dispatcharr)** - The IPTV stream management platform that makes this all possible
- **[Fixtur.es](https://www.fixtur.es/)** - For providing excellent ICS calendar feeds for sports teams
- **[Celery](https://docs.celeryq.dev/)** - Background task processing that keeps syncs snappy
- **[Requests](https://requests.readthedocs.io/)** - The HTTP library that fetches our calendars

## License 📄

MIT License - See LICENSE file for details.

---

*Built with ☕ and frustration at missing games*
