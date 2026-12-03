#!/usr/bin/env python3
"""
One GitHub Actions run: check the page once a minute for ~4 minutes,
then exit (the workflow starts again every 5 minutes).
Alerts go to ntfy.sh (free push notifications to your phone).
Standard library only.
"""

import html
import os
import re
import sys
import time
import urllib.request
from datetime import datetime

URL = os.environ["WATCH_URL"]
KEYWORD = os.environ.get("WATCH_KEYWORD", "Available seats")
TOPIC = os.environ["NTFY_TOPIC"]
CHECKS = int(os.environ.get("CHECKS_PER_RUN", "5"))
GAP_SECONDS = int(os.environ.get("GAP_SECONDS", "60"))


def log(msg):
    print(f"[{datetime.utcnow().strftime('%H:%M:%S')} UTC] {msg}", flush=True)


def page_text():
    req = urllib.request.Request(
        URL,
        headers={
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                          "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36",
            "Cache-Control": "no-cache",
        },
    )
    with urllib.request.urlopen(req, timeout=20) as r:
        raw = r.read().decode(r.headers.get_content_charset() or "utf-8", "replace")
    raw = re.sub(r"(?is)<(script|style).*?>.*?</\1>", " ", raw)
    raw = re.sub(r"(?s)<[^>]+>", " ", raw)
    raw = html.unescape(raw).replace("\xa0", " ")
    return re.sub(r"\s+", " ", raw).strip().lower()


def alert(message, title="Seats alert", priority="high"):
    req = urllib.request.Request(
        f"https://ntfy.sh/{TOPIC}",
        data=message.encode("utf-8"),
        headers={"Title": title, "Priority": priority, "Tags": "tada"},
    )
    with urllib.request.urlopen(req, timeout=20) as r:
        r.read()


def main():
    needle = re.sub(r"\s+", " ", KEYWORD).strip().lower()
    errors = 0
    for i in range(CHECKS):
        try:
            if needle in page_text():
                log("FOUND - sending alert")
                alert(f"'{KEYWORD}' is on the page now! Open it fast.\n(Link is in your own bookmarks.)")
                return  # alert once per run; next run will alert again if still there
            log("not found")
        except Exception as e:
            errors += 1
            log(f"check failed: {e}")
        if i < CHECKS - 1:
            time.sleep(GAP_SECONDS)
    if errors == CHECKS:
        sys.exit("every check in this run failed")


if __name__ == "__main__":
    main()
