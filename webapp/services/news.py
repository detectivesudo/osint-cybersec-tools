#!/usr/bin/env python3

import re
import time
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from email.utils import parsedate_to_datetime

import requests

RSS_FEEDS: dict[str, list[dict[str, str]]] = {
    "top": [
        {"name": "BBC World", "url": "https://feeds.bbci.co.uk/news/world/rss.xml"},
        {"name": "NPR News", "url": "https://feeds.npr.org/1001/rss.xml"},
        {"name": "Reuters", "url": "https://www.reutersagency.com/feed/?taxonomy=best-sectors&post_type=best"},
    ],
    "tech": [
        {"name": "Ars Technica", "url": "https://feeds.arstechnica.com/arstechnica/index"},
        {"name": "Hacker News", "url": "https://hnrss.org/frontpage"},
        {"name": "The Verge", "url": "https://www.theverge.com/rss/index.xml"},
    ],
    "science": [
        {"name": "Nature", "url": "https://www.nature.com/nature.rss"},
        {"name": "Science Daily", "url": "https://www.sciencedaily.com/rss/all.xml"},
        {"name": "Phys.org", "url": "https://phys.org/rss-feed/"},
    ],
    "business": [
        {"name": "CNBC", "url": "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=100003114"},
        {"name": "MarketWatch", "url": "https://feeds.content.dowjones.io/public/rss/mw_topstories"},
        {"name": "Financial Times", "url": "https://www.ft.com/rss/home/uk"},
    ],
}

CATEGORY_LABELS = {
    "top": "Top Stories",
    "tech": "Technology",
    "science": "Science",
    "business": "Business",
}

_cache: dict[str, tuple[float, list[dict]]] = {}

ATOM_NS = "{http://www.w3.org/2005/Atom}"
TAG_STRIP_RE = re.compile(r"<[^>]+>")


def _parse_feed(feed_info: dict[str, str], max_items: int = 5) -> list[dict]:
    try:
        resp = requests.get(feed_info["url"], timeout=10, headers={
            "User-Agent": "DailyDispatch/1.0",
        })
        resp.raise_for_status()
        root = ET.fromstring(resp.content)
        articles: list[dict] = []

        # RSS 2.0 format
        for item in root.iter("item"):
            if len(articles) >= max_items:
                break
            articles.append(_parse_rss_item(item, feed_info["name"]))

        # Atom format
        if not articles:
            for entry in root.iter(f"{ATOM_NS}entry"):
                if len(articles) >= max_items:
                    break
                articles.append(_parse_atom_entry(entry, feed_info["name"]))

        return articles
    except Exception:
        return []


def _parse_rss_item(item: ET.Element, source: str) -> dict:
    title = _text(item, "title") or "Untitled"
    link = _text(item, "link") or "#"
    description = _text(item, "description") or ""
    pub_date = _text(item, "pubDate") or ""

    summary = TAG_STRIP_RE.sub("", description).strip()[:200]
    published = _format_rfc2822_date(pub_date)

    return {
        "title": title,
        "link": link,
        "source": source,
        "summary": summary,
        "published": published,
    }


def _parse_atom_entry(entry: ET.Element, source: str) -> dict:
    title = _text(entry, f"{ATOM_NS}title") or "Untitled"

    link_el = entry.find(f"{ATOM_NS}link[@rel='alternate']")
    if link_el is None:
        link_el = entry.find(f"{ATOM_NS}link")
    link = link_el.get("href", "#") if link_el is not None else "#"

    summary_el = entry.find(f"{ATOM_NS}summary")
    if summary_el is None:
        summary_el = entry.find(f"{ATOM_NS}content")
    summary_raw = summary_el.text if summary_el is not None and summary_el.text else ""
    summary = TAG_STRIP_RE.sub("", summary_raw).strip()[:200]

    updated = _text(entry, f"{ATOM_NS}updated") or _text(entry, f"{ATOM_NS}published") or ""
    published = _format_iso_date(updated)

    return {
        "title": title,
        "link": link,
        "source": source,
        "summary": summary,
        "published": published,
    }


def _text(parent: ET.Element, tag: str) -> str:
    el = parent.find(tag)
    return el.text.strip() if el is not None and el.text else ""


def _format_rfc2822_date(date_str: str) -> str:
    if not date_str:
        return ""
    try:
        dt = parsedate_to_datetime(date_str)
        return dt.strftime("%b %d, %I:%M %p")
    except Exception:
        return ""


def _format_iso_date(date_str: str) -> str:
    if not date_str:
        return ""
    try:
        dt = datetime.fromisoformat(date_str.replace("Z", "+00:00"))
        return dt.strftime("%b %d, %I:%M %p")
    except Exception:
        return ""


def fetch_category(
    category: str, max_items: int = 5, cache_minutes: int = 30
) -> list[dict]:
    now = time.time()
    if category in _cache:
        cached_time, cached_articles = _cache[category]
        if now - cached_time < cache_minutes * 60:
            return cached_articles

    feeds = RSS_FEEDS.get(category, [])
    all_articles: list[dict] = []

    with ThreadPoolExecutor(max_workers=len(feeds)) as executor:
        futures = {
            executor.submit(_parse_feed, feed, max_items): feed
            for feed in feeds
        }
        for future in as_completed(futures):
            all_articles.extend(future.result())

    seen_titles: set[str] = set()
    unique: list[dict] = []
    for article in all_articles:
        title_lower = article["title"].lower().strip()
        if title_lower not in seen_titles:
            seen_titles.add(title_lower)
            unique.append(article)

    result = unique[:max_items]
    _cache[category] = (now, result)
    return result


def fetch_all_news(cache_minutes: int = 30) -> dict[str, list[dict]]:
    categories = list(RSS_FEEDS.keys())
    results: dict[str, list[dict]] = {}

    with ThreadPoolExecutor(max_workers=len(categories)) as executor:
        futures = {
            executor.submit(fetch_category, cat, 5, cache_minutes): cat
            for cat in categories
        }
        for future in as_completed(futures):
            cat = futures[future]
            results[cat] = future.result()

    return results
