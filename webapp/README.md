# Daily Dispatch

A morning briefing dashboard that syncs your calendars with daily news and lighthearted content.

## Quick Start

```bash
cd webapp
pip install -r requirements.txt
FLASK_SECRET_KEY=your-secret-key python3 app.py --debug
```

Open `http://localhost:5000` in your browser.

## Calendar Setup

### Option 1: ICS Feeds (Simplest)

Export a public calendar URL from iCloud, Google Calendar, or any calendar app:

```bash
export ICS_FEEDS="https://your-calendar-feed-url.ics,https://another-feed.ics"
```

**iCloud**: Calendar app > right-click calendar > Share Settings > Public Calendar > copy URL.

**Google Calendar**: Settings > calendar > Integrate > Secret address in iCal format.

### Option 2: CalDAV (Full iCloud Access)

1. Generate an app-specific password at [appleid.apple.com](https://appleid.apple.com)
2. Set environment variables:

```bash
export CALDAV_URL="https://caldav.icloud.com/"
export CALDAV_USERNAME="your@icloud.com"
export CALDAV_PASSWORD="xxxx-xxxx-xxxx-xxxx"
```

### Option 3: Google Calendar (OAuth2)

1. Create a project at [Google Cloud Console](https://console.cloud.google.com)
2. Enable the Google Calendar API
3. Create OAuth2 credentials (Web application type)
4. Set redirect URI to `http://localhost:5000/auth/google/callback`
5. Set environment variables:

```bash
export GOOGLE_CLIENT_ID="your-client-id"
export GOOGLE_CLIENT_SECRET="your-client-secret"
```

6. Click "Connect Google Calendar" in the dashboard

## Environment Variables

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `FLASK_SECRET_KEY` | Yes | - | Session encryption key |
| `GOOGLE_CLIENT_ID` | No | - | Google OAuth client ID |
| `GOOGLE_CLIENT_SECRET` | No | - | Google OAuth client secret |
| `GOOGLE_REDIRECT_URI` | No | `http://localhost:5000/auth/google/callback` | OAuth redirect URI |
| `CALDAV_URL` | No | - | CalDAV server URL |
| `CALDAV_USERNAME` | No | - | CalDAV username |
| `CALDAV_PASSWORD` | No | - | CalDAV app-specific password |
| `ICS_FEEDS` | No | - | Comma-separated .ics feed URLs |
| `NEWS_CACHE_MINUTES` | No | `30` | RSS cache duration in minutes |
| `TIMEZONE` | No | `America/New_York` | IANA timezone |

## Features

- **Calendar**: Google Calendar, iCloud (CalDAV), and any ICS feed
- **News**: Top stories, technology, science, and business from RSS feeds
- **Lighthearted**: Rotating dad jokes, inspirational quotes, and fun facts
- **Offline fallback**: Bundled jokes, quotes, and facts when APIs are unreachable
- **Auto-refresh**: Dashboard refreshes every 30 minutes
