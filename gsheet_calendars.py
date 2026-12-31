"""
Loads the trusted-Lu.ma-calendars list from Vasily's "Luma event calendars"
tab in the Events Displayed Google Sheet.

Each row: Calendar URL, Name, Active.
Only rows with Active=TRUE are returned.

The pipeline calls fetch_trusted_calendars() once per run; failures degrade
gracefully (returns []) so a broken sheet never breaks the cron.
"""

import csv
import io
import os
from urllib.request import Request, urlopen

# Published CSV URL for the "Luma event calendars" tab in Events Displayed.
CALENDARS_CSV_URL = (
    "https://docs.google.com/spreadsheets/d/e/"
    "2PACX-1vRgBnOdC0765qudSXA4qyIccS5qXCF-RgUC2cApxm_3GNtpRboID3aG-MIYwI8ypVXZuFJcZ0wkJzgZ/"
    "pub?gid=788362596&single=true&output=csv"
)

# Preferred source: the Rare Founders admin board feed (set LUMA_CALENDARS_URL,
# e.g. https://www.rarefounders.com/api/luma-calendars.csv), used by default. If it
# fails, or returns no active rows, the Google Sheet above is used instead.
UA = "luma-london-scraper/1.0 (calendar-list-loader)"


def _download(url: str) -> str:
    req = Request(url, headers={"User-Agent": UA})
    with urlopen(req, timeout=20) as resp:
        return resp.read().decode("utf-8")


def _parse(text: str) -> list[dict]:
    """Return [{url, name}, ...] for every row where Active=TRUE.

    Robust to header capitalisation ("Active" vs "Active (TRUE/FALSE)"),
    trailing whitespace and empty rows.
    """
    reader = csv.DictReader(io.StringIO(text))

    def get_col(row, *names):
        for k in row.keys():
            if k and k.strip().lower() in {n.lower() for n in names}:
                return (row[k] or "").strip()
        return ""

    out: list[dict] = []
    for row in reader:
        active = get_col(row, "Active", "Active (TRUE/FALSE)").upper()
        if active not in ("TRUE", "YES", "1"):
            continue
        url = get_col(row, "Calendar URL", "URL")
        name = get_col(row, "Name", "Calendar Name")
        if url:
            out.append({"url": url, "name": name or url})
    return out


def fetch_trusted_calendars() -> list[dict]:
    primary = (os.environ.get("LUMA_CALENDARS_URL", "").strip()
               or "https://www.rarefounders.com/api/luma-calendars.csv")
    if primary:
        try:
            cals = _parse(_download(primary))
            if cals:
                print(f"Loaded {len(cals)} calendars from LUMA_CALENDARS_URL.")
                return cals
            print("WARN: LUMA_CALENDARS_URL returned no active rows; using the Google Sheet.")
        except Exception as e:
            print(f"WARN: LUMA_CALENDARS_URL failed ({e}); using the Google Sheet.")
    try:
        cals = _parse(_download(CALENDARS_CSV_URL))
    except Exception as e:
        print(f"WARN: couldn't fetch trusted calendars sheet: {e}")
        return []
    print(f"Loaded {len(cals)} calendars from the Google Sheet.")
    return cals


if __name__ == "__main__":
    import json
    cals = fetch_trusted_calendars()
    print(json.dumps(cals, indent=2))
    print(f"\n{len(cals)} active calendars.")
