"""G18 - daily chart snapshots with chart_date and fetched_at (forward only; none of these sources keeps history).

Each source writes data_ext/live/charts/<source>/<UTC fetch date>.parquet (appended if run again the same day with
--force) and caches the raw body in data_ext/live/raw/charts/<source>/.  One source failing never stops the others.
Finally shells out to scripts/gapfill/G02_daily_snapshot.py when that script exists.
"""
import datetime as dt
import io
import json
import re
import subprocess
import sys
from zoneinfo import ZoneInfo

import pandas as pd
from bs4 import BeautifulSoup

import publication as pub
from common import LIVE, RAW, STRATEGY, append_parquet, http, iso, load_state, log, save_raw, save_state, utcnow

CHARTS = LIVE / "charts"
G02_SCRIPT = STRATEGY / "scripts" / "gapfill" / "G02_daily_snapshot.py"
ET = ZoneInfo("America/New_York")


def _num(x):
    if x is None:
        return None
    x = str(x).replace(",", "").replace("+", "").strip()
    try:
        return float(x)
    except ValueError:
        return None


def _get(url, **kw):
    r = http("GET", url, **kw)
    if r.status_code != 200:
        raise RuntimeError(f"HTTP {r.status_code} for {url}")
    return r


def _split_artist_title(s):
    a, _, t = s.partition(" - ")
    return a.strip(), t.strip()


def _kworb_table(html, table_id=None):
    soup = BeautifulSoup(html, "lxml")
    table = soup.find("table", id=table_id) if table_id else soup.find("table")
    head = [th.get_text(strip=True) for th in table.find("tr").find_all("th")]
    out = []
    for tr in table.find_all("tr")[1:]:
        tds = tr.find_all("td")
        if len(tds) == len(head):
            out.append(dict(zip(head, [td.get_text(" ", strip=True) for td in tds])))
    return soup, out


# ------------------------------------------------------------------ sources: each returns (DataFrame, raw_bytes, ext)
def shazam(region):
    url = f"https://www.shazam.com/services/charts/csv/top-200/{region}"
    r = _get(url)
    txt = r.content.decode("utf-8-sig", errors="replace")
    lines = txt.splitlines()
    hdr = next(i for i, l in enumerate(lines) if l.startswith("Rank,"))
    title_line = " ".join(lines[:hdr])
    m = re.search(r"(\d{1,2} [A-Z][a-z]+ \d{4})", title_line)
    df = pd.read_csv(io.StringIO("\n".join(lines[hdr:])))
    df = df.rename(columns={"Rank": "rank", "Artist": "artist", "Title": "title"})
    df["chart_date"] = pd.to_datetime(m.group(1)).strftime("%Y-%m-%d") if m else str(utcnow().date())
    df["chart_date_quality"] = "csv_header_date" if m else "fetch_date_utc"
    df["chart_window"] = (re.search(r"\[(.*?)\]", title_line) or [None, None])[1]
    df["url"] = url
    return df, r.content, "csv"


def apple_rss(cc="us"):
    url = f"https://rss.applemarketingtools.com/api/v2/{cc}/music/most-played/100/songs.json"
    r = _get(url)
    feed = r.json()["feed"]
    upd = pd.to_datetime(feed.get("updated"), utc=True, errors="coerce")
    rows = [dict(rank=i + 1, title=x.get("name"), artist=x.get("artistName"), apple_id=x.get("id"),
                 release_date=x.get("releaseDate"), genres="|".join(g.get("name", "") for g in x.get("genres", [])))
            for i, x in enumerate(feed.get("results", []))]
    df = pd.DataFrame(rows)
    df["feed_updated_utc"] = upd.strftime("%Y-%m-%dT%H:%M:%SZ") if pd.notna(upd) else None
    # Apple's feed has no chart date; use the feed's own "updated" stamp converted to US Eastern
    df["chart_date"] = str(upd.tz_convert(ET).date()) if pd.notna(upd) else str(utcnow().date())
    df["chart_date_quality"] = "feed_updated_date_et" if pd.notna(upd) else "fetch_date_utc"
    df["url"] = url
    return df, r.content, "json"


def itunes_rss(cc="us"):
    url = f"https://itunes.apple.com/{cc}/rss/topsongs/limit=100/json"
    r = _get(url)
    feed = r.json()["feed"]
    upd = pd.to_datetime((feed.get("updated") or {}).get("label"), utc=True, errors="coerce")
    rows = []
    for i, e in enumerate(feed.get("entry", [])):
        price = (e.get("im:price") or {}).get("attributes", {})
        rows.append(dict(
            rank=i + 1, title=(e.get("im:name") or {}).get("label"), artist=(e.get("im:artist") or {}).get("label"),
            itunes_id=((e.get("id") or {}).get("attributes") or {}).get("im:id"),
            album=((e.get("im:collection") or {}).get("im:name") or {}).get("label"),
            price=_num(price.get("amount")), currency=price.get("currency"),
            release_date=((e.get("im:releaseDate") or {}).get("label") or "")[:10] or None,
            genre=((e.get("category") or {}).get("attributes") or {}).get("label")))
    df = pd.DataFrame(rows)
    df["feed_updated_utc"] = upd.strftime("%Y-%m-%dT%H:%M:%SZ") if pd.notna(upd) else None
    df["chart_date"] = str(upd.tz_convert(ET).date()) if pd.notna(upd) else str(utcnow().date())
    df["chart_date_quality"] = "feed_updated_date_et" if pd.notna(upd) else "fetch_date_utc"
    df["url"] = url
    return df, r.content, "json"


def genius():
    url = "https://genius.com/api/songs/chart?time_period=day&chart_genre=all&per_page=50&page=1"
    r = _get(url, headers={"Accept": "application/json"})
    items = r.json()["response"]["chart_items"]
    rows = []
    for i, it in enumerate(items):
        s = it.get("item", {})
        st = s.get("stats") or {}
        rows.append(dict(rank=i + 1, title=s.get("title"), artist=s.get("artist_names"), genius_id=s.get("id"),
                         pageviews_total=st.get("pageviews"), concurrents=st.get("concurrents"), hot=st.get("hot")))
    df = pd.DataFrame(rows)
    df["chart_date"] = str(utcnow().date())
    df["chart_date_quality"] = "fetch_date_utc"  # rolling 24h chart, no date in the payload
    df["url"] = url
    return df, r.content, "json"


def kworb_radio():
    url = "https://kworb.net/radio/"
    r = _get(url)
    r.encoding = "utf-8"
    soup, rows = _kworb_table(r.text)
    txt = soup.get_text(" ")
    m = re.search(r"«\s*(\d{4})\s*»\s*/\s*«\s*(\d{1,2})\s*»\s*/\s*«\s*(\d{1,2})\s*»", txt)
    out = []
    for d in rows:
        if not d.get("Artist and Title"):
            continue  # blank separator row
        a, t = _split_artist_title(d.get("Artist and Title", ""))
        # rows below the separator have no position: songs tracked by kworb but outside the ranked list
        out.append(dict(rank=_num(d["Pos"]), is_ranked=d["Pos"].isdigit(), rank_change=d.get("P+"), artist=a, title=t,
                        days=_num(d.get("Days")),
                        peak=_num(d.get("Pk")), audience_millions=_num(d.get("Aud")),
                        audience_change=_num(d.get("Aud+")), formats=d.get("Formats"),
                        peak_audience=_num(d.get("PkAud")), itunes_rank=_num(d.get("iTunes")),
                        spotify_rank=_num(d.get("Spotify")), apple_music_rank=_num(d.get("Apple M")),
                        shazam_rank=_num(d.get("Shazam"))))
    df = pd.DataFrame(out)
    df["chart_date"] = f"{m.group(1)}-{int(m.group(2)):02d}-{int(m.group(3)):02d}" if m else str(utcnow().date())
    df["chart_date_quality"] = "page_date" if m else "fetch_date_utc"
    df["url"] = url
    return df, r.content, "html"


def kworb_simple(kind):
    """kworb US Apple Music / iTunes top songs: rank + 'Artist - Title', page shows only a time of day (ET)."""
    url = f"https://kworb.net/charts/{kind}/us.html"
    r = _get(url)
    r.encoding = "utf-8"
    soup, rows = _kworb_table(r.text)
    m = re.search(r"\|\s*(\d{1,2}:\d{2})\s*(E[SD]T)\s*\|", soup.get_text(" "))
    lm = pub._lm_iso(r.headers.get("Last-Modified"))
    out = []
    for d in rows:
        a, t = _split_artist_title(d.get("Artist - Title", ""))
        out.append(dict(rank=int(d["Pos"]), rank_change=d.get("P+"), artist=a, title=t))
    df = pd.DataFrame(out)
    base = pd.Timestamp(lm) if lm else pd.Timestamp(utcnow())
    df["chart_date"] = str(base.tz_convert(ET).date())
    df["chart_date_quality"] = "last_modified_date_et" if lm else "fetch_date_et"
    df["page_time_et"] = f"{m.group(1)} {m.group(2)}" if m else None
    df["last_modified_utc"] = lm
    df["url"] = url
    return df, r.content, "html"


def kworb_apple_worldwide():
    url = "https://kworb.net/apple_songs/"
    r = _get(url)
    r.encoding = "utf-8"
    soup, rows = _kworb_table(r.text)
    m = re.search(r"Apple Music Song Chart - (\d{4})/(\d{2})/(\d{2})", soup.get_text(" "))
    out = []
    for d in rows:
        a, t = _split_artist_title(d.get("Artist and Title", ""))
        out.append(dict(rank=int(d["Pos"]), rank_change=d.get("P+"), artist=a, title=t, days=_num(d.get("Days")),
                        peak=_num(d.get("Pk")), points=_num(d.get("Pts")), points_change=_num(d.get("Pts+")),
                        total_points_millions=_num(d.get("TPts")), us_rank=_num(d.get("US")), uk_rank=_num(d.get("UK")),
                        jp_rank=_num(d.get("JP")), de_rank=_num(d.get("DE"))))
    df = pd.DataFrame(out)
    df["chart_date"] = f"{m.group(1)}-{m.group(2)}-{m.group(3)}" if m else str(utcnow().date())
    df["chart_date_quality"] = "page_date" if m else "fetch_date_utc"
    df["url"] = url
    return df, r.content, "html"


def kworb_spotify(page):
    """Point-in-time copy of a kworb Spotify chart page (all 200 rows with streams)."""
    url = pub.KWORB_URL.format(page)
    r = _get(url)
    r.encoding = "utf-8"
    cd, rows = pub.parse_kworb_spotify(r.text)
    if not cd or not rows:
        raise RuntimeError("could not parse kworb spotify page")
    weekly = "weekly" in page
    out = []
    for d in rows:
        o = dict(rank=int(d["Pos"]), rank_change=d.get("P+"), artist=d["artist"], title=d["title"],
                 track_id=d["track_id"], periods_on_chart=_num(d.get("Wks" if weekly else "Days")),
                 peak=_num(d.get("Pk")), streams=_num(d.get("Streams")), streams_change=_num(d.get("Streams+")),
                 total_streams=_num(d.get("Total")))
        if not weekly:
            o.update(streams_7day=_num(d.get("7Day")), streams_7day_change=_num(d.get("7Day+")))
        out.append(o)
    df = pd.DataFrame(out)
    df["chart_date"] = cd
    df["chart_date_quality"] = "page_header_date"
    df["last_modified_utc"] = pub._lm_iso(r.headers.get("Last-Modified"))
    df["url"] = url
    return df, r.content, "html"


def spotify_embed(name):
    pid, rec = pub.EMBED_PLAYLISTS[name]
    url = pub.EMBED_URL.format(pid)
    r = _get(url)
    r.encoding = "utf-8"
    e = pub.parse_embed(r.text)
    df = pd.DataFrame(e["tracks"])
    if df.empty:
        raise RuntimeError("embed page has no tracks")
    df["track_id"] = df.track_uri.str.replace("spotify:track:", "", regex=False)
    df["playlist_last_updated_utc"] = e["last_updated"]
    cd = pub.embed_chart_date(e["last_updated"], rec)
    df["chart_date"] = cd or str(utcnow().date())
    df["chart_date_quality"] = "derived_from_last_updated" if cd else "fetch_date_utc"
    df["url"] = url
    return df, r.content, "html"


def spotify_public_weekly():
    r = _get(pub.SPOTIFY_PUBLIC, headers={"Accept": "application/json"})
    rows = []
    for c in r.json().get("chartEntryViewResponses", []):
        meta = c["displayChart"]["chartMetadata"]
        if meta.get("entityType") != "TRACK":
            continue
        for e in c.get("entries", []):
            ce, md = e.get("chartEntryData", {}), e.get("trackMetadata", {})
            rows.append(dict(rank=ce.get("currentRank"), previous_rank=ce.get("previousRank"),
                             entry_status=ce.get("entryStatus"), title=md.get("trackName"),
                             artist=", ".join(a.get("name", "") for a in md.get("artists", [])),
                             track_id=(md.get("trackUri") or "").replace("spotify:track:", ""),
                             chart_alias=meta.get("alias"), chart_date=c["displayChart"].get("date")))
    df = pd.DataFrame(rows)
    if df.empty:
        raise RuntimeError("no track chart in public endpoint")
    df["chart_date_quality"] = "api_date_field"
    df["url"] = pub.SPOTIFY_PUBLIC
    return df, r.content, "json"


def billboard_hot100():
    r = _get(pub.BILLBOARD_URL)
    r.encoding = "utf-8"
    cd, rows = pub.parse_billboard(r.text)
    if not cd or not rows:
        raise RuntimeError("could not parse billboard page")
    df = pd.DataFrame(rows)
    for c in ("last_week", "peak", "weeks"):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["chart_date"] = cd
    df["chart_date_quality"] = "page_week_of"
    df["url"] = pub.BILLBOARD_URL
    return df, r.content, "html"


SOURCES = {
    "shazam_us": lambda: shazam("united-states"),
    "shazam_world": lambda: shazam("world"),
    "apple_rss_us": lambda: apple_rss("us"),
    "itunes_rss_us": lambda: itunes_rss("us"),
    "genius_chart": genius,
    "kworb_radio": kworb_radio,
    "kworb_apple_us": lambda: kworb_simple("apple_s"),
    "kworb_itunes_us": lambda: kworb_simple("itunes"),
    "kworb_apple_worldwide": kworb_apple_worldwide,
    "kworb_spotify_global_daily": lambda: kworb_spotify("global_daily"),
    "kworb_spotify_us_daily": lambda: kworb_spotify("us_daily"),
    "kworb_spotify_global_weekly": lambda: kworb_spotify("global_weekly"),
    "kworb_spotify_us_weekly": lambda: kworb_spotify("us_weekly"),
    "spotify_embed_top50_global_daily": lambda: spotify_embed("top50_global_daily"),
    "spotify_embed_top50_usa_daily": lambda: spotify_embed("top50_usa_daily"),
    "spotify_embed_top_songs_global_weekly": lambda: spotify_embed("top_songs_global_weekly"),
    "spotify_embed_top_songs_usa_weekly": lambda: spotify_embed("top_songs_usa_weekly"),
    "spotify_public_weekly": spotify_public_weekly,
    "billboard_hot100": billboard_hot100,
}
LEAD_COLS = ["chart_date", "chart_date_quality", "fetched_at_utc", "source", "rank", "title", "artist"]


def run_g02():
    """Shell out to the teammate's G02 daily snapshot script if it exists."""
    if not G02_SCRIPT.exists():
        log.info("daily: %s not present, skipped", G02_SCRIPT.name)
        return "absent"
    try:
        p = subprocess.run([sys.executable, str(G02_SCRIPT)], capture_output=True, text=True, timeout=3 * 3600,
                           cwd=str(G02_SCRIPT.parent), encoding="utf-8", errors="replace")
        tail = (p.stdout or "").strip().splitlines()[-5:] + (p.stderr or "").strip().splitlines()[-5:]
        log.log(20 if p.returncode == 0 else 40, "daily: G02_daily_snapshot.py exit %d | %s", p.returncode, " | ".join(tail))
        return f"exit {p.returncode}"
    except Exception as e:
        log.error("daily: G02_daily_snapshot.py failed to run: %r", e)
        return "error"


def collect(force=False, only=None, with_g02=True):
    """Run every daily source not yet collected today (UTC). Returns {source: rows or 'ERR ...' or 'skipped'}."""
    st = load_state("daily_state.json")
    today = str(utcnow().date())
    res = {}
    for name, fn in SOURCES.items():
        if only and name not in only:
            continue
        if not force and st.get(name, {}).get("date") == today:
            res[name] = "skipped (already collected today)"
            continue
        try:
            df, raw, ext = fn()
            if df is None or df.empty:
                raise RuntimeError("0 rows parsed")
            now = utcnow()
            df["fetched_at_utc"] = iso(now)
            df["source"] = name
            df = df[LEAD_COLS + [c for c in df.columns if c not in LEAD_COLS]]
            save_raw(f"charts/{name}", f"{now:%Y%m%dT%H%M%SZ}.{ext}", raw)
            append_parquet(CHARTS / name / f"{today}.parquet", df)
            st[name] = dict(date=today, fetched_at_utc=iso(now), rows=int(len(df)), chart_date=str(df.chart_date.iloc[0]))
            save_state("daily_state.json", st)
            res[name] = int(len(df))
            log.info("daily: %s chart_date=%s rows=%d", name, df.chart_date.iloc[0], len(df))
        except Exception as e:
            res[name] = f"ERR {e!r}"[:300]
            log.error("daily: %s failed: %r", name, e)
    if with_g02 and not only:
        if force or st.get("_g02", {}).get("date") != today:
            status = run_g02()
            res["G02_daily_snapshot"] = status
            if status == "exit 0":
                st["_g02"] = dict(date=today, status=status)
                save_state("daily_state.json", st)
        else:
            res["G02_daily_snapshot"] = "skipped (already run today)"
    return res
