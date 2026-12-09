"""G03 shared helpers: polite cached HTTP for kworb.net and web.archive.org, kworb weekly chart parser."""
import os, re, time, random, requests
import pandas as pd
from bs4 import BeautifulSoup

HERE = os.path.dirname(os.path.abspath(__file__))
STRAT = os.path.normpath(os.path.join(HERE, "..", ".."))
OUT = os.path.join(STRAT, "data_ext", "spotify")
RAW = os.path.join(OUT, "raw")
PROBE = os.path.join(STRAT, "data_ext", "probe_spotify")
UA = {"User-Agent": "Mozilla/5.0 research-script"}
MIN_GAP = {"web.archive.org": 6.5, "kworb.net": 2.6}
_last = {}
REGIONS = {"global": "global_weekly", "us": "us_weekly"}


class HostRefusing(Exception):
    pass


def polite_get(url, timeout=90, max_tries=7, ok_min_len=200):
    host = re.sub(r"^https?://([^/]+)/.*$", r"\1", url)
    gap = MIN_GAP.get(host, 2.0)
    back = 20.0
    last_err = None
    for attempt in range(max_tries):
        wait = _last.get(host, 0) + gap - time.time()
        if wait > 0:
            time.sleep(wait)
        try:
            r = requests.get(url, headers=UA, timeout=timeout)
            _last[host] = time.time()
            if r.status_code == 200 and len(r.content) >= ok_min_len:
                return r
            if r.status_code == 404:
                return r
            last_err = f"status {r.status_code} len {len(r.content)}"
        except Exception as e:
            _last[host] = time.time()
            last_err = repr(e)[:120]
        print(f"   retry {attempt+1}/{max_tries} {url[-80:]} : {last_err}; sleep {back:.0f}s", flush=True)
        time.sleep(back + random.random() * 3)
        back = min(back * 2, 600)
    raise HostRefusing(f"{host} keeps refusing: {last_err} ({url})")


def _num(s):
    s = (s or "").replace(",", "").replace("+", "").strip()
    if s in ("", "=", "NEW", "RE", "--"):
        return None
    try:
        return float(s)
    except ValueError:
        return None


def fix_mojibake(s):
    if s and ("Ã" in s or "â€" in s or "Â" in s):
        try:
            return s.encode("cp1252").decode("utf-8")
        except Exception:
            return s
    return s


def parse_weekly(path):
    """-> (meta, DataFrame[rank, rank_change, track_id, artist_id, artist, title, weeks, peak, streams, streams_change, total])"""
    raw = open(path, "rb").read().decode("utf-8", "replace")
    soup = BeautifulSoup(raw, "lxml")
    pt = soup.find("span", class_="pagetitle")
    ptitle = pt.get_text(" ", strip=True) if pt else ""
    m = re.search(r"(\d{4})/(\d{2})/(\d{2})", ptitle)
    week = "-".join(m.groups()) if m else None
    table = soup.find("table", id="spotifyweekly") or soup.find("table", class_="sortable")
    if table is None or table.find("thead") is None:
        return {"page_title": ptitle, "week": week, "n": 0, "headers": []}, pd.DataFrame()
    heads = [th.get_text(" ", strip=True) for th in table.find("thead").find_all("th")]
    rows = []
    for tr in table.find("tbody").find_all("tr"):
        tds = tr.find_all("td")
        if len(tds) < 5:
            continue
        rec = dict(zip(heads, [td.get_text(" ", strip=True) for td in tds]))
        tid = aid = None
        artists, title = [], None
        for a in tr.find_all("a"):
            href = a.get("href", "")
            mm = re.search(r"track/([A-Za-z0-9]{22})", href)
            if mm:
                tid = mm.group(1); title = a.get_text(" ", strip=True)
            mm = re.search(r"artist/([A-Za-z0-9]{22})", href)
            if mm:
                artists.append(a.get_text(" ", strip=True))
                if aid is None:
                    aid = mm.group(1)
        full = rec.get("Artist and Title", "")
        if title is None and " - " in full:
            title = full.split(" - ", 1)[1]
        if not artists and " - " in full:
            artists = [full.split(" - ", 1)[0]]
        rows.append({
            "rank": _num(rec.get("Pos")), "rank_change_txt": rec.get("P+"),
            "track_id": tid, "artist_id": aid,
            "artist": fix_mojibake(artists[0] if artists else None),
            "title": fix_mojibake(title), "artist_title_raw": fix_mojibake(full),
            "weeks_on_chart": _num(rec.get("Wks")), "peak": _num(rec.get("Pk")),
            "streams": _num(rec.get("Streams")), "streams_change": _num(rec.get("Streams+")),
            "total_streams": _num(rec.get("Total")),
        })
    df = pd.DataFrame(rows)
    return {"page_title": ptitle, "week": week, "n": len(df), "headers": heads}, df
