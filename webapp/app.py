#!/usr/bin/env python3

import argparse
from datetime import date, datetime, timedelta

from flask import Flask, redirect, render_template, request, session, url_for

from config import Config
from services import calendar_caldav, calendar_google, calendar_ics, lighthearted, news

app = Flask(__name__)
config = Config()
app.secret_key = config.SECRET_KEY or "dev-secret-change-me"


@app.route("/")
def index():
    return redirect(url_for("dispatch"))


@app.route("/dispatch")
def dispatch():
    today = date.today()
    tomorrow = today + timedelta(days=1)
    tz = config.TIMEZONE

    events_today = _gather_events(today, tz)
    events_tomorrow = _gather_events(tomorrow, tz)

    all_news = {}
    try:
        all_news = news.fetch_all_news(cache_minutes=config.NEWS_CACHE_MINUTES)
    except Exception:
        pass

    fun_content = lighthearted.get_content(today)

    google_connected = "google_tokens" in session

    calendar_configured = (
        config.google_configured
        or config.caldav_configured
        or config.ics_configured
        or google_connected
    )

    now = datetime.now()

    return render_template(
        "dispatch.html",
        date=today,
        tomorrow_date=tomorrow,
        events_today=events_today,
        events_tomorrow=events_tomorrow,
        news=all_news,
        news_labels=news.CATEGORY_LABELS,
        lighthearted=fun_content,
        google_connected=google_connected,
        google_configured=config.google_configured,
        calendar_configured=calendar_configured,
        timezone=tz,
        now_hour=now.hour,
        gen_time=now.strftime("%I:%M %p"),
    )


@app.route("/auth/google")
def auth_google():
    if not config.google_configured:
        return render_template(
            "auth_google.html",
            status="error",
            message="Google Calendar is not configured. Set GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET environment variables.",
        )

    auth_url = calendar_google.build_auth_url(
        config.GOOGLE_CLIENT_ID, config.GOOGLE_CLIENT_SECRET, config.GOOGLE_REDIRECT_URI
    )
    if not auth_url:
        return render_template(
            "auth_google.html",
            status="error",
            message="Google auth libraries not installed. Run: pip install google-auth google-auth-oauthlib google-api-python-client",
        )
    return redirect(auth_url)


@app.route("/auth/google/callback")
def auth_google_callback():
    code = request.args.get("code")
    if not code:
        return render_template(
            "auth_google.html",
            status="error",
            message="No authorization code received from Google.",
        )

    token_data = calendar_google.exchange_code(
        config.GOOGLE_CLIENT_ID,
        config.GOOGLE_CLIENT_SECRET,
        config.GOOGLE_REDIRECT_URI,
        code,
    )
    if not token_data:
        return render_template(
            "auth_google.html",
            status="error",
            message="Failed to exchange authorization code for tokens.",
        )

    session["google_tokens"] = token_data
    return render_template(
        "auth_google.html",
        status="success",
        message="Google Calendar connected successfully!",
    )


@app.route("/auth/google/disconnect")
def auth_google_disconnect():
    session.pop("google_tokens", None)
    return redirect(url_for("dispatch"))


def _gather_events(target_date: date, timezone_str: str) -> list[dict]:
    events: list[dict] = []

    if "google_tokens" in session:
        try:
            events.extend(
                calendar_google.fetch_events(
                    session["google_tokens"], target_date, timezone_str
                )
            )
        except Exception:
            pass

    if config.caldav_configured:
        try:
            events.extend(
                calendar_caldav.fetch_events(
                    config.CALDAV_URL,
                    config.CALDAV_USERNAME,
                    config.CALDAV_PASSWORD,
                    target_date,
                    timezone_str,
                )
            )
        except Exception:
            pass

    if config.ics_configured:
        try:
            events.extend(
                calendar_ics.fetch_events(
                    config.ICS_FEEDS, target_date, timezone_str
                )
            )
        except Exception:
            pass

    events.sort(key=lambda e: e.get("start_sort", "99:99"))
    return events


@app.errorhandler(404)
def page_not_found(e):
    return render_template("error.html", code=404, message="Page not found."), 404


@app.errorhandler(500)
def internal_error(e):
    return render_template("error.html", code=500, message="Something went wrong."), 500


def main():
    parser = argparse.ArgumentParser(
        description="Daily Dispatch - Morning briefing dashboard"
    )
    parser.add_argument(
        "--port", type=int, default=5000, help="Port to listen on (default: 5000)"
    )
    parser.add_argument(
        "--host", default="127.0.0.1", help="Host to bind to (default: 127.0.0.1)"
    )
    parser.add_argument(
        "--debug", action="store_true", help="Enable Flask debug mode"
    )
    args = parser.parse_args()
    app.run(host=args.host, port=args.port, debug=args.debug)


if __name__ == "__main__":
    main()
