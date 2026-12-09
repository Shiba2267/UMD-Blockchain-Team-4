"""G15 parse: cached kworb radio archive pages -> data_ext/billboard/radio_daily.parquet (+ radio_daily_pages.csv, one row per day).
No network. Run after g15_radio_fetch.py."""
import sys, os, re, glob, hashlib, unicodedata, datetime as dt
import pandas as pd, numpy as np
from bs4 import BeautifulSoup
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
S = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
B = os.path.join(S, "data_ext", "billboard"); RAW = os.path.join(B, "raw", "kworb_radio")
EXPECT = ["Pos", "P+", "Artist and Title", "Days", "Pk", "(x?)", "Aud", "Aud+", "Formats", "PkAud", "iTunes", "Spotify", "Apple M", "Shazam"]


def _asc(x):
    x = unicodedata.normalize("NFKD", str(x))
    return "".join(c for c in x if not unicodedata.combining(c)).lower().replace("�", "").replace("’", "'")


def ntitle(x):  # same rule as scripts/c00_common.py ntitle
    x = _asc(x); x = re.sub(r"\(.*?\)|\[.*?\]", " ", x); x = re.sub(r"\b(feat|ft|featuring)\b\.?.*$", " ", x)
    rem = "remix" in x; x = re.sub(r" - .*$", " ", x); x = re.sub(r"[^a-z0-9]", "", x)
    return x + ("~remix" if rem else "")


def nartist(x):  # same rule as scripts/c00_common.py nartist
    x = _asc(x); x = re.split(r",|&| and | ft\.? | feat\.? | x | with |:|;", x)[0]
    return re.sub(r"[^a-z0-9]", "", x)


def num(s):
    s = s.replace(",", "").replace("+", "").strip()
    try: return float(s)
    except ValueError: return np.nan


def minrank(s):
    v = [int(x) for x in re.findall(r"\d+", s)]
    return min(v) if v else np.nan


rows = []; pages = []
for p in sorted(glob.glob(os.path.join(RAW, "2*.html"))):
    day = os.path.basename(p)[:8]; date = dt.datetime.strptime(day, "%Y%m%d").date()
    raw = open(p, "rb").read(); h = raw.decode("utf-8", errors="replace")
    s = BeautifulSoup(h, "lxml"); t = s.find("table", id="overallai") or s.find("table")
    pg = dict(date=date, file=os.path.basename(p), bytes=len(raw), n_rows=0, n_ranked=0, header_ok=False, page_title_date="")
    tt = s.find("span", class_="pagetitle")
    if tt:
        # the title shows year / month / day as plain text between the navigation arrows
        m = re.findall(r"\b(\d{4})\b.*?/\s*.*?\b(\d{2})\b.*?/\s*.*?\b(\d{2})\b", tt.get_text(" ", strip=True).replace("«", " ").replace("»", " "))
        if m: pg["page_title_date"] = "-".join(m[0])
    if t is None: pages.append(pg); continue
    hdr = [th.get_text(strip=True) for th in t.find("thead").find_all("th")]
    pg["header_ok"] = hdr == EXPECT
    ix = {c: i for i, c in enumerate(hdr)}
    def g(td, c): return td[ix[c]].get_text(" ", strip=True) if c in ix and ix[c] < len(td) else ""
    k = 0; sig = []
    for tr in t.find("tbody").find_all("tr"):
        td = tr.find_all("td")
        if len(td) < 8: continue
        at = re.sub(r"\s+", " ", g(td, "Artist and Title")).strip()
        if not at: continue  # blank separator row between the ranked top 100 and the unranked tail
        k += 1
        a, _, ti = at.partition(" - ")
        if not ti: a, ti = "", at
        pos = num(g(td, "Pos")); x = re.search(r"\d+", g(td, "(x?)"))
        it = g(td, "iTunes")
        r = dict(date=date, row_order=k, pos=pos, pos_change=g(td, "P+"), artist_title_raw=at, artist=a, title=ti,
                 title_key=ntitle(ti), artist_key=nartist(a), days_on_chart=num(g(td, "Days")), peak_pos=num(g(td, "Pk")),
                 days_at_peak=float(x.group(0)) if x else np.nan,
                 audience_m=num(g(td, "Aud")), audience_change_m=num(g(td, "Aud+")), n_formats=num(g(td, "Formats")),
                 peak_audience_m=num(g(td, "PkAud")), itunes_rank_raw=it, itunes_rank=minrank(it),
                 spotify_rank=minrank(g(td, "Spotify")), apple_music_rank=minrank(g(td, "Apple M")), shazam_rank=minrank(g(td, "Shazam")),
                 in_ranked_list=not np.isnan(pos))
        rows.append(r); sig.append((at, r["audience_m"]))
    pg["n_rows"] = k; pg["n_ranked"] = sum(1 for r in rows[-k:] if r["in_ranked_list"]) if k else 0
    pg["content_sig"] = hashlib.md5(repr(sig).encode()).hexdigest()
    pages.append(pg)

d = pd.DataFrame(rows); pgs = pd.DataFrame(pages).sort_values("date").reset_index(drop=True)
pgs["identical_to_prev_day"] = pgs.content_sig.eq(pgs.content_sig.shift(1)) & pgs.n_rows.gt(0)
pgs["title_date_matches"] = pgs.page_title_date == pgs.date.astype(str)
# expected calendar
start = pgs.date.min()
_e = [dt.datetime.strptime(os.path.basename(x)[:8], "%Y%m%d").date() for x in glob.glob(os.path.join(RAW, "_empty_at_source", "2*.html"))]
end = max([pgs.date.max()] + _e)
cal = pd.DataFrame({"date": [x.date() for x in pd.date_range(start, end)]})
pgs = cal.merge(pgs, on="date", how="left"); pgs["page_cached"] = pgs.file.notna()
m404 = os.path.join(RAW, "_missing_404.txt")
k404 = set(open(m404).read().split()) if os.path.exists(m404) else set()
pgs["http_404"] = pgs.date.map(lambda x: x.strftime("%Y%m%d") in k404)
pgs["empty_at_source"] = pgs.date.map(lambda x: os.path.exists(os.path.join(RAW, "_empty_at_source", x.strftime("%Y%m%d") + ".html")))
pgs["page_status"] = np.where(pgs.page_cached, "ok", np.where(pgs.empty_at_source, "empty_at_source", np.where(pgs.http_404, "http_404", "not_fetched")))

for c in ["pos", "days_on_chart", "peak_pos", "days_at_peak", "n_formats", "itunes_rank", "spotify_rank", "apple_music_rank", "shazam_rank"]:
    d[c] = d[c].astype("Int64")
d["date"] = pd.to_datetime(d.date)
# audience-change consistency vs the previous cached day (same raw name)
prev = d[["date", "artist_title_raw", "audience_m"]].copy(); prev["date"] = prev.date + pd.Timedelta(days=1)
d = d.merge(prev.rename(columns={"audience_m": "audience_prev_day_m"}), on=["date", "artist_title_raw"], how="left")
d["audience_change_check"] = (d.audience_m - d.audience_prev_day_m - d.audience_change_m).round(2)
# Billboard week keys (calendar only): date in tracking week Fri..Thu -> chart Saturday = that Thursday + 9
dd = d.date
thu = dd + pd.to_timedelta((3 - dd.dt.day_of_week) % 7, unit="D")
d["bb_tracking_week_thu"] = thu; d["bb_chart_date"] = thu + pd.Timedelta(days=9)
stale = set(pd.to_datetime(pgs[pgs.identical_to_prev_day.fillna(False)].date))
dup = d.duplicated(["date", "artist_title_raw"], keep=False)
q = np.where(d.date.isin(stale), "page_identical_to_prev_day", np.where(dup, "duplicate_name_same_day", np.where(~d.in_ranked_list, "unranked_row", "ok")))
d["quality"] = q
d["source"] = "kworb.net/radio/archives/" + d.date.dt.strftime("%Y%m%d") + ".html"
cols = ["date", "bb_tracking_week_thu", "bb_chart_date", "pos", "in_ranked_list", "row_order", "artist", "title", "artist_title_raw", "title_key", "artist_key",
        "audience_m", "audience_change_m", "audience_prev_day_m", "audience_change_check", "peak_audience_m", "n_formats", "pos_change", "days_on_chart", "peak_pos", "days_at_peak",
        "itunes_rank", "itunes_rank_raw", "spotify_rank", "apple_music_rank", "shazam_rank", "source", "quality"]
d = d[cols].sort_values(["date", "row_order"]).reset_index(drop=True)
d.to_parquet(os.path.join(B, "radio_daily.parquet"), index=False)
pgs.drop(columns=["content_sig"]).to_csv(os.path.join(B, "radio_daily_pages.csv"), index=False)

print("rows", len(d), "| days with rows", d.date.nunique(), "| calendar days", len(pgs), "|", start, "..", end)
print("page status:", pgs.page_status.value_counts().to_dict())
print("days without data:", [(str(x.date), x.page_status) for x in pgs[~pgs.page_cached].itertuples()][:60])
print("days http 404:", int(pgs.http_404.sum()), "| header not as expected:", int((pgs.page_cached & ~pgs.header_ok.fillna(False).astype(bool)).sum()),
      "| identical to prev day:", [str(x) for x in pgs[pgs.identical_to_prev_day.fillna(False).astype(bool)].date],
      "| page title date mismatch:", [str(x) for x in pgs[pgs.page_cached & ~pgs.title_date_matches.fillna(False).astype(bool)].date][:20])
print("rows per day: min/median/max", pgs.n_rows.min(), pgs.n_rows.median(), pgs.n_rows.max(), "| ranked per day min/median/max", pgs.n_ranked.min(), pgs.n_ranked.median(), pgs.n_ranked.max())
print("quality:", d.quality.value_counts().to_dict())
print("non-null share:", {c: round(float(d[c].notna().mean()), 3) for c in ["pos", "audience_m", "audience_change_m", "itunes_rank", "spotify_rank", "apple_music_rank", "shazam_rank"]})
ck = d.audience_change_check.dropna(); print("audience_change_check: n", len(ck), "| |diff|<=0.011 share", round(float((ck.abs() <= 0.011).mean()), 4))
print("distinct songs (raw names):", d.artist_title_raw.nunique())
