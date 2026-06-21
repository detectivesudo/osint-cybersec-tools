#!/usr/bin/env python3

from datetime import datetime, date, timedelta

import requests
from dateutil import tz
from icalendar import Calendar


def fetch_events(
    ics_urls: list[str], target_date: date, timezone_str: str = "America/New_York"
) -> list[dict]:
    local_tz = tz.gettz(timezone_str)
    events: list[dict] = []

    for url in ics_urls:
        try:
            resp = requests.get(url, timeout=10)
            resp.raise_for_status()
            cal = Calendar.from_ical(resp.content)
            events.extend(_extract_events(cal, target_date, local_tz))
        except Exception:
            continue

    events.sort(key=lambda e: e["start_sort"])
    return events


def parse_ics_content(
    content: bytes, target_date: date, timezone_str: str = "America/New_York"
) -> list[dict]:
    local_tz = tz.gettz(timezone_str)
    cal = Calendar.from_ical(content)
    events = _extract_events(cal, target_date, local_tz)
    events.sort(key=lambda e: e["start_sort"])
    return events


def _extract_events(cal: Calendar, target_date: date, local_tz) -> list[dict]:
    events: list[dict] = []
    day_start = datetime.combine(target_date, datetime.min.time()).replace(tzinfo=local_tz)
    day_end = day_start + timedelta(days=1)

    for component in cal.walk():
        if component.name != "VEVENT":
            continue

        dtstart = component.get("dtstart")
        dtend = component.get("dtend")
        if not dtstart:
            continue

        start_val = dtstart.dt
        all_day = False

        if isinstance(start_val, date) and not isinstance(start_val, datetime):
            all_day = True
            if start_val == target_date:
                events.append(_build_event(component, all_day=True, local_tz=local_tz))
            continue

        if start_val.tzinfo is None:
            start_val = start_val.replace(tzinfo=local_tz)
        start_local = start_val.astimezone(local_tz)

        if start_local >= day_start and start_local < day_end:
            end_val = None
            if dtend:
                end_val = dtend.dt
                if isinstance(end_val, datetime):
                    if end_val.tzinfo is None:
                        end_val = end_val.replace(tzinfo=local_tz)
                    end_val = end_val.astimezone(local_tz)

            events.append(_build_event(
                component,
                all_day=False,
                local_tz=local_tz,
                start_dt=start_local,
                end_dt=end_val,
            ))

    return events


def _build_event(
    component, all_day: bool, local_tz, start_dt=None, end_dt=None
) -> dict:
    summary = str(component.get("summary", "Untitled"))
    location = str(component.get("location", "")) if component.get("location") else ""
    description = str(component.get("description", "")) if component.get("description") else ""

    if all_day:
        return {
            "title": summary,
            "start": "All Day",
            "end": "",
            "start_sort": "00:00",
            "location": location,
            "description": description[:200],
            "all_day": True,
            "source": "ics",
        }

    start_str = start_dt.strftime("%I:%M %p") if start_dt else ""
    end_str = end_dt.strftime("%I:%M %p") if isinstance(end_dt, datetime) else ""
    sort_str = start_dt.strftime("%H:%M") if start_dt else "00:00"

    return {
        "title": summary,
        "start": start_str,
        "end": end_str,
        "start_sort": sort_str,
        "location": location,
        "description": description[:200],
        "all_day": False,
        "source": "ics",
    }
