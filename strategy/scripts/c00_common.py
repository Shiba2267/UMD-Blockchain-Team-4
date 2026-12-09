"""Critic (00) shared helpers - independent re-implementation, not importing analysts' code."""
import pandas as pd, numpy as np, re, unicodedata, os
REPO = r"C:\Users\Sheam\Blockchain Project\UMD-Blockchain-Team-4"
ST = os.path.join(REPO, "strategy")
MONTHS = "January February March April May June July August September October November December".split()

def _asc(x):
    x = unicodedata.normalize("NFKD", str(x))
    return "".join(c for c in x if not unicodedata.combining(c)).lower().replace("\ufffd", "").replace("’", "'")

def ntitle(x):
    x = _asc(x)
    x = re.sub(r"\(.*?\)|\[.*?\]", " ", x)
    x = re.sub(r"\b(feat|ft|featuring)\b\.?.*$", " ", x)
    rem = "remix" in x
    x = re.sub(r" - .*$", " ", x)
    x = re.sub(r"[^a-z0-9]", "", x)
    return x + ("~remix" if rem else "")

def nartist(x):
    x = _asc(x)
    x = re.split(r",|&| and | ft\.? | feat\.? | x | with |:|;", x)[0]
    return re.sub(r"[^a-z0-9]", "", x)

def load_markets():
    m = pd.read_csv(os.path.join(REPO, "polymarket-history", "data", "markets.csv"), encoding="utf-8")
    m["is_slot"] = m.label.str.match(r"^Song [A-Z0-9]+$")
    m["is_other"] = m.label.str.strip().str.lower().eq("other")
    m["named"] = ~m.is_slot & ~m.is_other
    def tdate(r):
        mm = re.search(r"(?:\(|Week of )([A-Z][a-z]+ \d+)", r.event_title)
        if not mm: return pd.NaT
        y = pd.Timestamp(r.week_end_date)
        best = None
        for yr in (y.year - 1, y.year, y.year + 1):
            try: d = pd.to_datetime(f"{mm.group(1)} {yr}")
            except Exception: continue
            if best is None or abs((d - y).days) < abs((best - y).days): best = d
        return best
    ev = m.drop_duplicates("event_id").copy()
    ev["title_date"] = ev.apply(tdate, axis=1)
    m = m.merge(ev[["event_id", "title_date"]], on="event_id")
    m["close_ts"] = pd.to_datetime(m.close_time_utc, utc=True)
    m["open_ts"] = pd.to_datetime(m.open_time_utc, utc=True)
    return m

def load_prices():
    p = pd.read_parquet(os.path.join(ST, "data_ext", "derived", "prices_all.parquet"), columns=["ts", "market_id", "yes_price", "family"])
    return p.sort_values(["market_id", "ts"]).reset_index(drop=True)

def last_thu_on_or_before(d):
    d = pd.Timestamp(d).normalize()
    return d - pd.Timedelta(days=(d.weekday() - 3) % 7)

def events_table(m):
    """one row per event with winner, t_res (winner close), tracking Thursday by several rules"""
    rows = []
    for eid, g in m.groupby("event_id"):
        w = g[g.won == 1]
        r = dict(event_id=eid, family=g.family.iloc[0], rank=g["rank"].iloc[0], title=g.event_title.iloc[0],
                 title_date=g.title_date.iloc[0], week_end_date=pd.Timestamp(g.week_end_date.iloc[0]),
                 resolved=len(w) == 1)
        if len(w) == 1:
            r.update(win_label=w.label.iloc[0], win_song=w.song.iloc[0], win_artist=w.artist.iloc[0],
                     win_market=w.market_id.iloc[0], t_res=w.close_ts.iloc[0], win_other=bool(w.is_other.iloc[0]))
        rows.append(r)
    e = pd.DataFrame(rows)
    e["thu_A"] = e.title_date.map(last_thu_on_or_before)                 # 04: on/before title date
    e["thu_B"] = e.week_end_date.map(last_thu_on_or_before)              # 05: on/before week_end_date
    cd = e.t_res.dt.tz_localize(None).dt.normalize()
    e["thu_C"] = (cd - pd.Timedelta(days=1)).map(lambda d: last_thu_on_or_before(d) if pd.notna(d) else pd.NaT)  # 07: strictly before close date
    return e

def to_epoch(x):
    """Series/array of datetimes (tz-aware or naive UTC) -> int epoch seconds, robust to pandas datetime resolution."""
    x = pd.Series(pd.to_datetime(x, utc=True))
    return ((x - pd.Timestamp("1970-01-01", tz="UTC")) // pd.Timedelta(seconds=1)).values
