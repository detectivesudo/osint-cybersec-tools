#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
import urllib.parse
from concurrent.futures import ThreadPoolExecutor, as_completed

try:
    import requests
except ImportError:
    sys.exit("Error: requests not installed. Run: pip install requests")

# name -> (url template, body marker meaning "absent" or None to rely on status code).
# Platforms that answer 200 for any username (SPAs like Spotify/Twitch) are excluded.
PLATFORMS = {
    "GitHub":       ("https://github.com/{u}", None),
    "GitLab":       ("https://gitlab.com/{u}", None),
    "Reddit":       ("https://www.reddit.com/user/{u}", None),
    "HackerNews":   ("https://news.ycombinator.com/user?id={u}", "No such user."),
    "Dev.to":       ("https://dev.to/{u}", None),
    "Mastodon":     ("https://mastodon.social/@{u}", None),
    "Keybase":      ("https://keybase.io/{u}", None),
    "Replit":       ("https://replit.com/@{u}", None),
    "Pastebin":     ("https://pastebin.com/u/{u}", None),
    "CodePen":      ("https://codepen.io/{u}", None),
    "Gravatar":     ("https://gravatar.com/{u}", None),
    "Steam":        ("https://steamcommunity.com/id/{u}", "The specified profile could not be found."),
    "Lichess":      ("https://lichess.org/@/{u}", None),
    "Chess.com":    ("https://www.chess.com/member/{u}", None),
    "Kaggle":       ("https://www.kaggle.com/{u}", None),
    "Npmjs":        ("https://www.npmjs.com/~{u}", None),
    "Sourcehut":    ("https://sr.ht/~{u}", None),
}

FOUND_CODES = {200, 201}
NOT_FOUND_CODES = {404, 410}


def check_platform(platform: str, url: str, marker: str | None, timeout: float) -> dict:
    try:
        resp = requests.get(url, timeout=timeout, allow_redirects=True,
                            headers={"User-Agent": "Mozilla/5.0"})
        if resp.status_code in NOT_FOUND_CODES or (marker and marker in resp.text):
            status = "not_found"
        elif resp.status_code in FOUND_CODES:
            status = "found"
        else:
            status = f"unknown ({resp.status_code})"
    except requests.Timeout:
        status = "timeout"
    except requests.ConnectionError:
        status = "error"
    except Exception as e:
        status = f"error ({e})"

    return {"platform": platform, "url": url, "status": status}


def main():
    parser = argparse.ArgumentParser(description="Search for a username across multiple platforms.")
    parser.add_argument("username", help="Username to search for")
    parser.add_argument("--timeout", type=float, default=5.0, metavar="SECS", help="Per-request timeout (default: 5)")
    parser.add_argument("--threads", type=int, default=10, metavar="N", help="Concurrent threads (default: 10)")
    parser.add_argument("--output", metavar="FILE", help="Write results as JSON to FILE")
    args = parser.parse_args()

    u = args.username
    print(f"Searching for username: {u}\n")

    quoted = urllib.parse.quote(u, safe="")

    results = []
    with ThreadPoolExecutor(max_workers=args.threads) as executor:
        futures = {
            executor.submit(check_platform, platform, url.format(u=quoted), marker, args.timeout): platform
            for platform, (url, marker) in PLATFORMS.items()
        }
        for future in as_completed(futures):
            r = future.result()
            results.append(r)
            mark = "[+]" if r["status"] == "found" else "[-]" if r["status"] == "not_found" else "[?]"
            print(f"{mark} {r['platform']:15s} {r['status']:20s} {r['url']}")

    found = [r for r in results if r["status"] == "found"]
    print(f"\n{len(found)}/{len(results)} platforms matched.")

    if args.output:
        with open(args.output, "w") as f:
            json.dump({"username": u, "results": results}, f, indent=2)
        print(f"Results saved to {args.output}")


if __name__ == "__main__":
    main()
