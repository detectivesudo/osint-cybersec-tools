#!/usr/bin/env python3

from datetime import datetime, date, timedelta

from dateutil import tz

try:
    import caldav
    CALDAV_AVAILABLE = True
except ImportError:
    CALDAV_AVAILABLE = False

try:
    from icalendar import Calendar
    ICAL_AVAILABLE = True
except ImportError:
    ICAL_AVAILABLE = False


def fetch_events(
    url: str,
    username: str,
    password: str,
    target_date: date,
    timezone_str: str = "America/New_York",
) -> list[dict]:
    if not CALDAV_AVAILABLE:
        return []

    local_tz = tz.gettz(timezone_str)
    day_start = datetime.combine(target_date, datetime.min.time()).replace(tzinfo=local_tz)
    day_end = day_start + timedelta(days=1)

    events: list[dict] = []

    try:
        client = caldav.DAVClient(url=url, username=username, password=password)
        principal = client.principal()
        calendars = principal.calendars()

        for cal in calendars:
            try:
                results = cal.date_search(start=day_start, end=day_end, expand=True)
                for event_obj in results:
                    event_data = _parse_caldav_event(event_obj, local_tz)
                    if event_data:
                        events.append(event_data)
            except Exception:
                continue
    except Exception:
        return []

    events.sort(key=lambda e: e["start_sort"])
    return events


def _parse_caldav_event(event_obj, local_tz) -> dict | None:
    if not ICAL_AVAILABLE:
        return None

    try:
        cal = Calendar.from_ical(event_obj.data)
        for component in cal.walk():
            if component.name != "VEVENT":
                continue

            summary = str(component.get("summary", "Untitled"))
            location = str(component.get("location", "")) if component.get("location") else ""
            description = str(component.get("description", "")) if component.get("description") else ""

            dtstart = component.get("dtstart")
            dtend = component.get("dtend")
            if not dtstart:
                continue

            start_val = dtstart.dt

            if isinstance(start_val, date) and not isinstance(start_val, datetime):
                return {
                    "title": summary,
                    "start": "All Day",
                    "end": "",
                    "start_sort": "00:00",
                    "location": location,
                    "description": description[:200],
                    "all_day": True,
                    "source": "caldav",
                }

            if start_val.tzinfo is None:
                start_val = start_val.replace(tzinfo=local_tz)
            start_local = start_val.astimezone(local_tz)

            end_str = ""
            if dtend:
                end_val = dtend.dt
                if isinstance(end_val, datetime):
                    if end_val.tzinfo is None:
                        end_val = end_val.replace(tzinfo=local_tz)
                    end_str = end_val.astimezone(local_tz).strftime("%I:%M %p")

            return {
                "title": summary,
                "start": start_local.strftime("%I:%M %p"),
                "end": end_str,
                "start_sort": start_local.strftime("%H:%M"),
                "location": location,
                "description": description[:200],
                "all_day": False,
                "source": "caldav",
            }
    except Exception:
        return None

    return None
