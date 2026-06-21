#!/usr/bin/env python3

import datetime
import json
import random
from pathlib import Path

import requests

DATA_DIR = Path(__file__).resolve().parent.parent / "data"

CONTENT_TYPES = ["joke", "quote", "fact"]


def get_content(date: datetime.date | None = None) -> dict:
    if date is None:
        date = datetime.date.today()

    content_type = CONTENT_TYPES[date.toordinal() % 3]
    fetchers = {
        "joke": _fetch_joke,
        "quote": _fetch_quote,
        "fact": _fetch_fact,
    }
    try:
        return fetchers[content_type]()
    except Exception:
        return _fallback(content_type, date)


def _fetch_joke() -> dict:
    resp = requests.get(
        "https://icanhazdadjoke.com/",
        headers={"Accept": "application/json"},
        timeout=5,
    )
    resp.raise_for_status()
    data = resp.json()
    return {"type": "joke", "content": data["joke"]}


def _fetch_quote() -> dict:
    resp = requests.get("https://zenquotes.io/api/today", timeout=5)
    resp.raise_for_status()
    data = resp.json()
    if data and isinstance(data, list):
        return {
            "type": "quote",
            "content": data[0].get("q", ""),
            "author": data[0].get("a", "Unknown"),
        }
    raise ValueError("Empty quote response")


def _fetch_fact() -> dict:
    resp = requests.get(
        "https://uselessfacts.jsph.pl/api/v2/facts/today?language=en",
        timeout=5,
    )
    resp.raise_for_status()
    data = resp.json()
    return {"type": "fact", "content": data.get("text", "")}


def _fallback(content_type: str, date: datetime.date) -> dict:
    file_map = {
        "joke": "jokes.json",
        "quote": "quotes.json",
        "fact": "facts.json",
    }
    filepath = DATA_DIR / file_map[content_type]
    try:
        with open(filepath) as f:
            items = json.load(f)
        item = items[date.toordinal() % len(items)]

        if content_type == "joke":
            if "setup" in item and "punchline" in item:
                return {
                    "type": "joke",
                    "content": f"{item['setup']} {item['punchline']}",
                }
            return {"type": "joke", "content": item.get("joke", "")}
        elif content_type == "quote":
            return {
                "type": "quote",
                "content": item.get("text", ""),
                "author": item.get("author", "Unknown"),
            }
        else:
            return {"type": "fact", "content": item.get("fact", "")}
    except Exception:
        defaults = {
            "joke": {"type": "joke", "content": "Why do programmers prefer dark mode? Because light attracts bugs."},
            "quote": {"type": "quote", "content": "The only way to do great work is to love what you do.", "author": "Steve Jobs"},
            "fact": {"type": "fact", "content": "Honey never spoils. Archaeologists have found 3,000-year-old honey in Egyptian tombs that was still edible."},
        }
        return defaults[content_type]
