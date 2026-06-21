#!/usr/bin/env python3

from datetime import datetime, date, timedelta

from dateutil import tz

try:
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import Flow
    from googleapiclient.discovery import build
    GOOGLE_AVAILABLE = True
except Exception:
    Credentials = None
    Flow = None
    build = None
    GOOGLE_AVAILABLE = False

SCOPES = ["https://www.googleapis.com/auth/calendar.readonly"]


def build_auth_url(client_id: str, client_secret: str, redirect_uri: str) -> str:
    if not GOOGLE_AVAILABLE:
        return ""

    flow = Flow.from_client_config(
        {
            "web": {
                "client_id": client_id,
                "client_secret": client_secret,
                "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                "token_uri": "https://oauth2.googleapis.com/token",
            }
        },
        scopes=SCOPES,
        redirect_uri=redirect_uri,
    )
    auth_url, _ = flow.authorization_url(
        access_type="offline",
        include_granted_scopes="true",
        prompt="consent",
    )
    return auth_url


def exchange_code(
    client_id: str, client_secret: str, redirect_uri: str, code: str
) -> dict:
    if not GOOGLE_AVAILABLE:
        return {}

    flow = Flow.from_client_config(
        {
            "web": {
                "client_id": client_id,
                "client_secret": client_secret,
                "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                "token_uri": "https://oauth2.googleapis.com/token",
            }
        },
        scopes=SCOPES,
        redirect_uri=redirect_uri,
    )
    flow.fetch_token(code=code)
    creds = flow.credentials
    return {
        "token": creds.token,
        "refresh_token": creds.refresh_token,
        "token_uri": creds.token_uri,
        "client_id": creds.client_id,
        "client_secret": creds.client_secret,
        "scopes": list(creds.scopes) if creds.scopes else SCOPES,
    }


def fetch_events(
    token_data: dict,
    target_date: date,
    timezone_str: str = "America/New_York",
) -> list[dict]:
    if not GOOGLE_AVAILABLE or not token_data:
        return []

    local_tz = tz.gettz(timezone_str)
    day_start = datetime.combine(target_date, datetime.min.time()).replace(tzinfo=local_tz)
    day_end = day_start + timedelta(days=1)

    try:
        creds = Credentials(
            token=token_data.get("token"),
            refresh_token=token_data.get("refresh_token"),
            token_uri=token_data.get("token_uri", "https://oauth2.googleapis.com/token"),
            client_id=token_data.get("client_id"),
            client_secret=token_data.get("client_secret"),
            scopes=token_data.get("scopes", SCOPES),
        )

        service = build("calendar", "v3", credentials=creds)
        events_result = (
            service.events()
            .list(
                calendarId="primary",
                timeMin=day_start.isoformat(),
                timeMax=day_end.isoformat(),
                singleEvents=True,
                orderBy="startTime",
            )
            .execute()
        )

        events: list[dict] = []
        for item in events_result.get("items", []):
            start_raw = item.get("start", {})
            end_raw = item.get("end", {})

            all_day = "date" in start_raw and "dateTime" not in start_raw

            if all_day:
                events.append({
                    "title": item.get("summary", "Untitled"),
                    "start": "All Day",
                    "end": "",
                    "start_sort": "00:00",
                    "location": item.get("location", ""),
                    "description": (item.get("description", "") or "")[:200],
                    "all_day": True,
                    "source": "google",
                })
            else:
                start_dt = datetime.fromisoformat(start_raw.get("dateTime", ""))
                start_local = start_dt.astimezone(local_tz)
                end_str = ""
                if "dateTime" in end_raw:
                    end_dt = datetime.fromisoformat(end_raw["dateTime"])
                    end_str = end_dt.astimezone(local_tz).strftime("%I:%M %p")

                events.append({
                    "title": item.get("summary", "Untitled"),
                    "start": start_local.strftime("%I:%M %p"),
                    "end": end_str,
                    "start_sort": start_local.strftime("%H:%M"),
                    "location": item.get("location", ""),
                    "description": (item.get("description", "") or "")[:200],
                    "all_day": False,
                    "source": "google",
                })

        return events
    except Exception:
        return []
