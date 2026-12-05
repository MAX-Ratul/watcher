#!/usr/bin/env python3
"""
One GitHub Actions run: check the page once a minute for ~4 minutes, then exit
(the workflow starts again every 5 minutes).

Alerts via ntfy.sh ONLY when a table row for the chosen test format
(default: CENT@HOME) shows the status text (default: AVAILABLE SEATS).
Standard library only.
"""

import os
import re
import sys
import time
import urllib.request
from datetime import datetime
from html.parser import HTMLParser

URL = os.environ["WATCH_URL"]
KEYWORD = os.environ.get("WATCH_KEYWORD", "AVAILABLE SEATS")   # status text
ROW_FORMAT = os.environ.get("WATCH_FORMAT", "CENT@HOME")       # which rows count
TOPIC = os.environ["NTFY_TOPIC"]
CHECKS = int(os.environ.get("CHECKS_PER_RUN", "5"))
GAP_SECONDS = int(os.environ.get("GAP_SECONDS", "60"))


def log(msg):
    print(f"[{datetime.utcnow().strftime('%H:%M:%S')} UTC] {msg}", flush=True)


def clean(text):
    return re.sub(r"\s+", " ", text.replace("\xa0", " ")).strip()


class RowParser(HTMLParser):
    """Collects every table row as a list of cell texts."""

    def __init__(self):
        super().__init__()
        self.rows = []
        self._row = None
        self._cell = None
        self._skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self._skip += 1
        elif tag == "tr":
            self._row = []
        elif tag in ("td", "th") and self._row is not None:
            self._cell = []

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self._skip = max(0, self._skip - 1)
        elif tag in ("td", "th") and self._row is not None and self._cell is not None:
            self._row.append(clean("".join(self._cell)))
            self._cell = None
        elif tag == "tr" and self._row is not None:
            if self._row:
                self.rows.append(self._row)
            self._row = None

    def handle_data(self, data):
        if self._cell is not None and not self._skip:
            self._cell.append(data)


def fetch_html():
    req = urllib.request.Request(
        URL,
        headers={
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                          "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36",
            "Cache-Control": "no-cache",
        },
    )
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read().decode(r.headers.get_content_charset() or "utf-8", "replace")


def analyse(html_text):
    """Returns (total_rows, rows_for_format, open_rows)."""
    parser = RowParser()
    parser.feed(html_text)
    fmt = ROW_FORMAT.lower()
    key = clean(KEYWORD).lower()
    mine = [r for r in parser.rows if any(fmt in c.lower() for c in r)]
    open_rows = [r for r in mine if key in " ".join(r).lower()]
    return len(parser.rows), mine, open_rows


def alert(message, title):
    req = urllib.request.Request(
        f"https://ntfy.sh/{TOPIC}",
        data=message.encode("utf-8"),
        headers={"Title": title, "Priority": "high", "Tags": "tada"},
    )
    with urllib.request.urlopen(req, timeout=20) as r:
        r.read()


def describe(row):
    # Show the row without the long status text, e.g.
    # CENT@HOME | Politecnico di Milano | LOMBARDIA | MILANO | 11/12/2026 | 50 | 17/12/2026
    return " | ".join(c for c in row if clean(KEYWORD).lower() not in c.lower())


def main():
    errors = 0
    for i in range(CHECKS):
        try:
            total, mine, open_rows = analyse(fetch_html())
            if open_rows:
                log(f"FOUND {len(open_rows)} open {ROW_FORMAT} row(s) - sending alert")
                body = "\n".join(describe(r) for r in open_rows[:8])
                alert(body, f"{ROW_FORMAT}: seats available!")
                return  # one alert per run; next run alerts again if still open
            if total == 0:
                log("no table rows found at all (wrong address, or the page is built by JavaScript?)")
            else:
                log(f"{len(mine)} {ROW_FORMAT} row(s) on page, none with '{KEYWORD}'")
        except Exception as e:
            errors += 1
            log(f"check failed: {e}")
        if i < CHECKS - 1:
            time.sleep(GAP_SECONDS)
    if errors == CHECKS:
        sys.exit("every check in this run failed")


if __name__ == "__main__":
    main()
