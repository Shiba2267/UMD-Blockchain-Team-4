"""G14 step 5: point-in-time snapshots of the Wikipedia album lists (1st and 15th of each month, 2025-09-01..today).
For each snapshot date T the last revision at or before T is fetched (MediaWiki API, rvstart/rvdir=older).
Used to estimate when an album first appeared on the list (an upper bound on when its release date was public).
Cache: data_ext/calendar/raw/wiki/snap_<page>_<T>.json ; index: raw/wiki_snapshot_index.csv"""
import datetime as dt
import pandas as pd
from g14_common import *

API = "https://en.wikipedia.org/w/api.php"
GAP = 3.0
PAGES = ["List of 2025 albums", "List of 2026 albums", "List of 2026 albums (January–June)", "List of 2026 albums (July–December)", "List of 2027 albums"]


def snap_dates(today=None):
    today = today or dt.date.today()
    out, d = [], dt.date(2025, 9, 1)
    while d <= today:
        out.append(d)
        d = d.replace(day=15) if d.day == 1 else (d.replace(day=1, month=d.month % 12 + 1, year=d.year + (d.month == 12)))
    return out


def fetch_snapshot(page, T):
    j, fc = cached_json("wiki", f"snap_{page}_{T}", API, {"action": "query", "prop": "revisions", "titles": page, "rvlimit": 1,
                                                          "rvstart": f"{T}T00:00:00Z", "rvdir": "older", "rvprop": "ids|timestamp|content",
                                                          "rvslots": "main", "format": "json", "formatversion": 2}, min_gap=GAP)
    if not j:
        return None
    pg = j["query"]["pages"][0]
    if pg.get("missing") or not pg.get("revisions"):
        return dict(page=page, snapshot=str(T), exists=False)
    rv = pg["revisions"][0]
    return dict(page=page, snapshot=str(T), exists=True, revid=rv["revid"], timestamp=rv["timestamp"], text=rv["slots"]["main"]["content"])


if __name__ == "__main__":
    rows = []
    for T in snap_dates():
        for p in PAGES:
            if p == "List of 2025 albums" and T > dt.date(2026, 2, 1):
                continue   # past releases only after this point
            s = fetch_snapshot(p, T)
            if s is None:
                print("FAIL", p, T, flush=True)
                rows.append(dict(page=p, snapshot=str(T), exists=None))
                continue
            rows.append({k: v for k, v in s.items() if k != "text"} | {"n_chars": len(s.get("text", ""))})
            print(T, p, s.get("revid"), s.get("timestamp"), len(s.get("text", "")), flush=True)
    pd.DataFrame(rows).to_csv(RAW / "wiki_snapshot_index.csv", index=False, encoding="utf-8")
    print("done")
