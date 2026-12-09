"""G12 (b): Spotify weekly history (Global + US) of holiday tracks from kworb track pages.
 1. live kworb chart pages (global/us daily + weekly) -> data_ext/holiday/raw/kworb_live/<page>_<YYYYMMDD>.html (one fetch per day)
 2. candidate track ids = every row on any chart page we hold (live, probe_spotify/wb Wayback captures of 2025-26, holiday/raw/wb
    captures of 2023-24 / 2024-25) whose title matches the curated holiday list (g12_holiday_list.py). Track ids are taken from the
    chart pages themselves (audit rule: never from spotify_daily.csv). A song can have several ids (versions / re-releases).
 3. kworb.net/spotify/track/<id>.html for each candidate -> data_ext/holiday/raw/kworb_track/<id>.html (cached; >= 2.6 s spacing)
 4. parse weekly + daily tables -> data_ext/holiday/spotify_weekly_holiday_tracks.csv (+ spotify_daily31_holiday_tracks.csv,
    the rolling 31-day daily table of each page) and holiday_track_ids.csv
Usage: python g12_b_kworb_holiday_tracks.py [--no-fetch]
"""
import os, sys, re, glob, time, datetime as dt
import requests, pandas as pd
from bs4 import BeautifulSoup
sys.path.insert(0, os.path.dirname(__file__))
from g12_holiday_list import holiday_song

ST = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT = os.path.join(ST, "data_ext", "holiday"); RAW = os.path.join(OUT, "raw")
LIVE = os.path.join(RAW, "kworb_live"); TR = os.path.join(RAW, "kworb_track")
for d in (LIVE, TR): os.makedirs(d, exist_ok=True)
H = {"User-Agent": "Mozilla/5.0 research-script"}
GAP = 2.6; _last = [0.0]
NOFETCH = "--no-fetch" in sys.argv


def kget(url):
    w = 10
    for i in range(5):
        dtm = time.time() - _last[0]
        if dtm < GAP: time.sleep(GAP - dtm)
        try:
            r = requests.get(url, headers=H, timeout=60); _last[0] = time.time()
            if r.status_code == 200 and len(r.content) > 2000: return r
            if r.status_code == 404: return None
            print("status", r.status_code, url, flush=True)
        except Exception as e:
            _last[0] = time.time(); print("err", repr(e)[:100], flush=True)
        time.sleep(w); w *= 2
    raise SystemExit("kworb keeps refusing: " + url)


def decode(b):
    try: return b.decode("utf-8")
    except UnicodeDecodeError: return b.decode("cp1252", "replace")


def chart_rows(path):
    """rows of a kworb chart page: pos, artist, title, track_id (None when the row has no track link)"""
    soup = BeautifulSoup(decode(open(path, "rb").read()), "html.parser")
    pt = soup.find("span", class_="pagetitle"); title = pt.get_text(" ", strip=True) if pt else ""
    m = re.search(r"(\d{4})/(\d{2})/(\d{2})", title)
    table = soup.find("table", id="spotifydaily") or soup.find("table", id="spotifyweekly") or soup.find("table", class_="sortable")
    out = []
    if table is None or table.find("tbody") is None: return None, out
    for tr in table.find("tbody").find_all("tr"):
        tds = tr.find_all("td")
        if len(tds) < 5: continue
        cell = tr.find("td", class_="text") or tds[2]
        txt = cell.get_text(" ", strip=True); tid = None; artist = None; song = None
        links = cell.find_all("a")
        for a in links:
            mm = re.search(r"track/([A-Za-z0-9]{22})", a.get("href", ""))
            if mm: tid = mm.group(1); song = a.get_text(" ", strip=True)
        if " - " in txt:
            artist, rest = txt.split(" - ", 1); song = song or rest
        try: pos = int(tds[0].get_text(strip=True))
        except ValueError: pos = None
        out.append(dict(pos=pos, artist=artist, title=song, track_id=tid))
    return ("-".join(m.groups()) if m else None), out


CELL = re.compile(r"^\s*(\d+)\s*(?:\(\s*([\d,]+)\s*\))?\s*$")
def track_tables(path):
    soup = BeautifulSoup(decode(open(path, "rb").read()), "html.parser")
    res = {"page_title": soup.title.get_text(strip=True) if soup.title else ""}
    def long(table):
        rows = table.find_all("tr"); heads = [c.get_text(" ", strip=True) for c in rows[0].find_all(["th", "td"])]; o = []
        for tr in rows[1:]:
            cells = [c.get_text(" ", strip=True) for c in tr.find_all(["td", "th"])]
            if not cells or not re.match(r"\d{4}/\d{2}/\d{2}", cells[0]): continue
            for h, c in zip(heads[1:], cells[1:]):
                if h not in ("Global", "US"): continue
                m = CELL.match(c)
                if m: o.append(dict(date=cells[0].replace("/", "-"), region=h, rank=int(m.group(1)),
                                    streams=int(m.group(2).replace(",", "")) if m.group(2) else None))
        return pd.DataFrame(o)
    for key in ("weekly", "daily"):
        div = soup.find("div", class_=key) or soup.find("div", id=key)
        res[key] = long(div.find("table")) if div and div.find("table") else pd.DataFrame()
    return res


def main():
    today = dt.date.today().strftime("%Y%m%d")
    if not NOFETCH:
        for p in ("global_daily", "us_daily", "global_weekly", "us_weekly"):
            fp = os.path.join(LIVE, f"{p}_{today}.html")
            if not os.path.exists(fp):
                r = kget(f"https://kworb.net/spotify/country/{p}.html")
                open(fp, "wb").write(r.content)
    pages = (glob.glob(os.path.join(LIVE, "*.html")) + glob.glob(os.path.join(RAW, "wb", "*", "*.html"))
             + glob.glob(os.path.join(ST, "data_ext", "probe_spotify", "wb", "*", "*.html"))
             + glob.glob(os.path.join(ST, "data_ext", "probe_spotify", "kworb_*_daily.html")) + glob.glob(os.path.join(ST, "data_ext", "probe_spotify", "kworb_*_weekly.html")))
    cand = []
    for fp in pages:
        try: cdate, rows = chart_rows(fp)
        except Exception as e:
            print("parse fail", fp, repr(e)[:80]); continue
        pg = os.path.basename(os.path.dirname(fp)) if "wb" in fp else os.path.basename(fp)
        for r in rows:
            if not r["title"] or not r["track_id"]: continue
            hs = holiday_song(r["title"], r["artist"] or "")
            # *_weekly_totals pages (all-time lists) are scanned for track ids only: their row position is not a chart rank -> 999
            if hs: cand.append(dict(track_id=r["track_id"], artist=r["artist"], title=r["title"], holiday_song=hs, pos=(999 if "totals" in os.path.basename(fp) else r["pos"]),
                                    page=pg, page_chart_date=cdate))
    c = pd.DataFrame(cand)
    print("chart pages scanned", len(pages), "holiday rows", len(c))
    ids = c.groupby("track_id").agg(artist=("artist", "first"), title=("title", "first"), holiday_song=("holiday_song", "first"),
                                    best_pos_seen=("pos", "min"), n_page_rows=("pos", "size"),
                                    first_page_date=("page_chart_date", "min"), last_page_date=("page_chart_date", "max")).reset_index()
    ids = ids.sort_values(["best_pos_seen", "track_id"]).reset_index(drop=True)
    print("candidate track ids", len(ids), "distinct songs", ids.holiday_song.nunique())
    wk, dl = [], []; st = []
    for i, r in ids.iterrows():
        fp = os.path.join(TR, r.track_id + ".html"); status = "cached"
        if not os.path.exists(fp):
            if NOFETCH: st.append("not_fetched"); continue
            resp = kget(f"https://kworb.net/spotify/track/{r.track_id}.html")
            if resp is None: st.append("404"); open(fp + ".404", "w").write(""); continue
            open(fp, "wb").write(resp.content); status = "fetched"
            if i % 20 == 0: print("fetched", i, "/", len(ids), flush=True)
        t = track_tables(fp)
        for key, acc in (("weekly", wk), ("daily", dl)):
            d = t[key]
            if len(d):
                d = d.assign(track_id=r.track_id, artist=r.artist, title=r.title, holiday_song=r.holiday_song); acc.append(d)
        st.append(status + f"|weekly_rows={len(t['weekly'])}|daily_rows={len(t['daily'])}")
    ids["track_page"] = st
    ids["source"] = "kworb chart pages (live + Wayback)"
    ids.to_csv(os.path.join(OUT, "holiday_track_ids.csv"), index=False)
    mtime = lambda tid: dt.datetime.fromtimestamp(os.path.getmtime(os.path.join(TR, tid + ".html"))).strftime("%Y-%m-%d")
    W = pd.concat(wk, ignore_index=True)
    W["chart_date"] = pd.to_datetime(W.date)                   # kworb weekly row date = Thursday ending the Fri-Thu chart week
    W["week_start"] = W.chart_date - pd.Timedelta(days=6)
    W["season"] = (W.chart_date - pd.Timedelta(days=200)).dt.year      # Jul..Jun season label = year of the November
    W["source"] = "kworb.net/spotify/track/<track_id>.html weekly table"
    W["fetched_date"] = W.track_id.map(mtime)
    W["quality"] = W.streams.map(lambda x: "ok" if pd.notna(x) else "rank_only_no_streams")
    W.loc[W.chart_date.dt.dayofweek == 6, "quality"] = W.quality + "|old_chart_week_ending_sunday"
    W["streams"] = W.streams.astype("Int64")
    W = W[["chart_date", "week_start", "season", "region", "holiday_song", "artist", "title", "track_id", "rank", "streams", "source",
           "fetched_date", "quality"]].sort_values(["region", "chart_date", "rank"]).reset_index(drop=True)
    # kworb keeps one page per Spotify track id; when Spotify re-issued a recording under a new id both pages carry the same chart rows.
    # Keep all rows, flag the repeats so counts per week are not doubled (first id in holiday_track_ids order is the unflagged one).
    order = {t: i for i, t in enumerate(ids.track_id)}
    W = W.assign(_o=W.track_id.map(order)).sort_values(["region", "chart_date", "rank", "_o"]).reset_index(drop=True)
    dupm = W.duplicated(["region", "chart_date", "rank"], keep="first")
    same = W.duplicated(["region", "chart_date", "rank", "streams"], keep="first")
    print("weekly rows repeating a (region, week, rank) already held under another track id:", int(dupm.sum()), "| with identical streams:", int((dupm & same).sum()))
    W.loc[dupm, "quality"] = W.quality + "|duplicate_chart_row_other_track_id"
    W = W.drop(columns="_o")
    print("weekday of weekly dates:", W.chart_date.dt.day_name().value_counts().to_dict())
    W.to_csv(os.path.join(OUT, "spotify_weekly_holiday_tracks.csv"), index=False, date_format="%Y-%m-%d")
    D = pd.concat(dl, ignore_index=True)
    D["stream_date"] = pd.to_datetime(D.date); D["source"] = "kworb.net/spotify/track/<track_id>.html daily table (rolling 31 days)"
    D["fetched_date"] = D.track_id.map(mtime); D["quality"] = D.streams.map(lambda x: "ok" if pd.notna(x) else "rank_only_no_streams")
    D["streams"] = D.streams.astype("Int64")
    D = D[["stream_date", "region", "holiday_song", "artist", "title", "track_id", "rank", "streams", "source", "fetched_date", "quality"]].sort_values(["region", "stream_date", "rank"])
    dd = D.duplicated(["region", "stream_date", "rank"], keep="first") & D["rank"].notna()
    D.loc[dd, "quality"] = D.quality + "|duplicate_chart_row_other_track_id"
    D.to_csv(os.path.join(OUT, "spotify_daily31_holiday_tracks.csv"), index=False, date_format="%Y-%m-%d")
    print("weekly rows", len(W), "tracks", W.track_id.nunique(), "songs", W.holiday_song.nunique(), W.chart_date.min().date(), W.chart_date.max().date())
    print(W.groupby(["region", "season"]).agg(rows=("rank", "size"), tracks=("track_id", "nunique"), weeks=("chart_date", "nunique"),
                                              first=("chart_date", "min"), last=("chart_date", "max"), with_streams=("streams", "count")).to_string())
    print("daily31 rows", len(D), D.stream_date.min().date(), D.stream_date.max().date())


if __name__ == "__main__":
    main()
