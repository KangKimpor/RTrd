"""Download free XAUUSD 1-minute bars from HistData.com, one month per file.

HistData serves bid prices only, with timestamps in EST *without* daylight
saving (UTC-5 all year). This script converts them to UTC epoch seconds and
writes backtest/data/XAUUSD_M1_<YYYYMM>.csv with columns time,open,high,low,close.

Usage:  python backtest/fetch_histdata.py 2025-12 2026-11
"""
import csv
import http.cookiejar
import io
import re
import sys
import time
import urllib.parse
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import Path

PAGE = "https://www.histdata.com/download-free-forex-historical-data/?/ascii/1-minute-bar-quotes/xauusd/{y}/{m}"
POST = "https://www.histdata.com/get.php"
OUT = Path(__file__).resolve().parent / "data"
EST_OFFSET = 5 * 3600  # HistData: EST, no DST


def months(first, last):
    y, m = map(int, first.split("-"))
    ly, lm = map(int, last.split("-"))
    while (y, m) <= (ly, lm):
        yield y, m
        m += 1
        if m == 13:
            y, m = y + 1, 1


def fetch_month(opener, y, m):
    page_url = PAGE.format(y=y, m=m)
    html = opener.open(urllib.request.Request(page_url, headers={"User-Agent": "Mozilla/5.0"}), timeout=60).read().decode("utf-8", "replace")
    fields = dict(re.findall(r'name="(tk|date|datemonth|platform|timeframe|fxpair)" id="\w+" value="([^"]*)"', html))
    if "tk" not in fields:
        raise RuntimeError("no download token on %s" % page_url)
    body = urllib.parse.urlencode(fields).encode()
    req = urllib.request.Request(POST, data=body, headers={"User-Agent": "Mozilla/5.0", "Referer": page_url,
                                                           "Content-Type": "application/x-www-form-urlencoded"})
    blob = opener.open(req, timeout=120).read()
    zf = zipfile.ZipFile(io.BytesIO(blob))
    name = next(n for n in zf.namelist() if n.lower().endswith(".csv"))
    rows = []
    for line in zf.read(name).decode("ascii", "replace").splitlines():
        p = line.strip().split(";")
        if len(p) < 5:
            continue
        dt = datetime.strptime(p[0], "%Y%m%d %H%M%S").replace(tzinfo=timezone.utc)
        t = int(dt.timestamp()) + EST_OFFSET
        rows.append((t, p[1], p[2], p[3], p[4]))
    return rows


def main(first, last):
    OUT.mkdir(parents=True, exist_ok=True)
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    for y, m in months(first, last):
        path = OUT / ("XAUUSD_M1_%04d%02d.csv" % (y, m))
        if path.exists() and path.stat().st_size > 0:
            print("have", path.name)
            continue
        rows = fetch_month(opener, y, m)
        with open(path, "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["time", "open", "high", "low", "close"])
            w.writerows(rows)
        print("saved", path.name, len(rows), "bars")
        time.sleep(1.0)  # be polite


if __name__ == "__main__":
    main(*(sys.argv[1:3] if len(sys.argv) >= 3 else ("2025-12", "2026-11")))
