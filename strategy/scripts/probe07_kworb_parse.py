"""Parse kworb Spotify chart pages (daily/weekly, live or Wayback copies).
Usage: python probe07_kworb_parse.py <html> [<html> ...]
Importable: parse_kworb_chart(path) -> (meta, DataFrame)
"""
import re, sys, io
import pandas as pd
from bs4 import BeautifulSoup


def _num(s):
    s = (s or "").replace(",", "").replace("+", "").strip()
    if s in ("", "=", "NEW", "RE"):
        return None
    try:
        return float(s)
    except ValueError:
        return None


def parse_kworb_chart(path):
    raw = open(path, "rb").read().decode("utf-8", "replace")
    soup = BeautifulSoup(raw, "html.parser")
    pt = soup.find("span", class_="pagetitle")
    title = pt.get_text(" ", strip=True) if pt else ""
    m = re.search(r"(\d{4})/(\d{2})/(\d{2})", title)
    chart_date = "-".join(m.groups()) if m else None
    table = soup.find("table", id="spotifydaily") or soup.find("table", id="spotifyweekly") or soup.find("table", class_="sortable")
    heads = [th.get_text(" ", strip=True) for th in table.find("thead").find_all("th")]
    rows = []
    for tr in table.find("tbody").find_all("tr"):
        tds = tr.find_all("td")
        if len(tds) < 5:
            continue
        rec = {}
        for h, td in zip(heads, tds):
            rec[h] = td.get_text(" ", strip=True)
        links = tr.find_all("a")
        rec["artist_id"] = None
        rec["track_id"] = None
        for a in links:
            href = a.get("href", "")
            mm = re.search(r"track/([A-Za-z0-9]{22})", href)
            if mm:
                rec["track_id"] = mm.group(1)
            mm = re.search(r"artist/([A-Za-z0-9]{22})", href)
            if mm and rec["artist_id"] is None:
                rec["artist_id"] = mm.group(1)
        rows.append(rec)
    df = pd.DataFrame(rows)
    meta = {"title": title, "chart_date": chart_date, "headers": heads, "n": len(df)}
    return meta, df


if __name__ == "__main__":
    pd.set_option("display.width", 250)
    pd.set_option("display.max_columns", 30)
    for p in sys.argv[1:]:
        meta, df = parse_kworb_chart(p)
        print(p)
        print(meta)
        print(df.head(5).to_string())
        print(df.tail(2).to_string())
        print()
