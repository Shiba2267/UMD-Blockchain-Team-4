"""Parse a kworb Spotify track page: weekly and daily tables, per-country 'pos (streams)' cells.
Usage: python probe07_kworb_track.py <html> [...]
parse_kworb_track(path) -> dict(title, artists, weekly=DataFrame, daily=DataFrame)  (long format: date,country,pos,streams)
"""
import re, sys
import pandas as pd
from bs4 import BeautifulSoup

CELL = re.compile(r"^\s*(\d+)\s*(?:\(\s*([\d,]+)\s*\))?\s*$")


def _table_long(table):
    rows = table.find_all("tr")
    heads = [c.get_text(" ", strip=True) for c in rows[0].find_all(["th", "td"])]
    out = []
    for tr in rows[1:]:
        cells = [c.get_text(" ", strip=True) for c in tr.find_all(["td", "th"])]
        if not cells or not re.match(r"\d{4}/\d{2}/\d{2}", cells[0]):
            continue
        d = cells[0].replace("/", "-")
        for h, c in zip(heads[1:], cells[1:]):
            m = CELL.match(c)
            if m:
                out.append({"date": d, "country": h, "pos": int(m.group(1)),
                            "streams": int(m.group(2).replace(",", "")) if m.group(2) else None})
    return pd.DataFrame(out)


def parse_kworb_track(path):
    raw = open(path, "rb").read().decode("utf-8", "replace")
    soup = BeautifulSoup(raw, "html.parser")
    res = {"title": soup.title.get_text(strip=True) if soup.title else ""}
    # weekly / daily tables live in divs toggled by the Weekly/Daily links
    for key in ("weekly", "daily"):
        div = soup.find("div", class_=key) or soup.find("div", id=key)
        res[key] = _table_long(div.find("table")) if div and div.find("table") else pd.DataFrame()
    if res["weekly"].empty and res["daily"].empty:
        tabs = soup.find_all("table")
        res["tables_found"] = len(tabs)
        for k, t in zip(("weekly", "daily"), tabs):
            res[k] = _table_long(t)
    return res


if __name__ == "__main__":
    pd.set_option("display.width", 250)
    for p in sys.argv[1:]:
        r = parse_kworb_track(p)
        print(p, "|", r["title"], "| tables_found", r.get("tables_found"))
        for k in ("weekly", "daily"):
            df = r[k]
            if df.empty:
                print(" ", k, "EMPTY"); continue
            for c in ("Global", "US"):
                s = df[df.country == c]
                if s.empty:
                    print(" ", k, c, "none"); continue
                dd = pd.to_datetime(s.date)
                gaps = dd.diff().dt.days.value_counts().to_dict()
                print(f"  {k} {c}: n={len(s)} first={s.date.min()} last={s.date.max()} with_streams={s.streams.notna().sum()} date_gaps={gaps}")
                print("    tail:", s.tail(3)[["date", "pos", "streams"]].values.tolist())
