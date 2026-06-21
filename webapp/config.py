#!/usr/bin/env python3

import os
from dataclasses import dataclass, field


@dataclass
class Config:
    SECRET_KEY: str = field(
        default_factory=lambda: os.environ.get("FLASK_SECRET_KEY", "")
    )
    GOOGLE_CLIENT_ID: str = field(
        default_factory=lambda: os.environ.get("GOOGLE_CLIENT_ID", "")
    )
    GOOGLE_CLIENT_SECRET: str = field(
        default_factory=lambda: os.environ.get("GOOGLE_CLIENT_SECRET", "")
    )
    GOOGLE_REDIRECT_URI: str = field(
        default_factory=lambda: os.environ.get(
            "GOOGLE_REDIRECT_URI", "http://localhost:5000/auth/google/callback"
        )
    )
    CALDAV_URL: str = field(
        default_factory=lambda: os.environ.get("CALDAV_URL", "")
    )
    CALDAV_USERNAME: str = field(
        default_factory=lambda: os.environ.get("CALDAV_USERNAME", "")
    )
    CALDAV_PASSWORD: str = field(
        default_factory=lambda: os.environ.get("CALDAV_PASSWORD", "")
    )
    ICS_FEEDS: list[str] = field(default_factory=list)
    NEWS_CACHE_MINUTES: int = 30
    TIMEZONE: str = "America/New_York"

    def __post_init__(self) -> None:
        ics_raw = os.environ.get("ICS_FEEDS", "")
        if ics_raw:
            self.ICS_FEEDS = [u.strip() for u in ics_raw.split(",") if u.strip()]
        self.NEWS_CACHE_MINUTES = int(
            os.environ.get("NEWS_CACHE_MINUTES", "30")
        )
        self.TIMEZONE = os.environ.get("TIMEZONE", "America/New_York")

    @property
    def google_configured(self) -> bool:
        return bool(self.GOOGLE_CLIENT_ID and self.GOOGLE_CLIENT_SECRET)

    @property
    def caldav_configured(self) -> bool:
        return bool(self.CALDAV_URL and self.CALDAV_USERNAME and self.CALDAV_PASSWORD)

    @property
    def ics_configured(self) -> bool:
        return bool(self.ICS_FEEDS)
