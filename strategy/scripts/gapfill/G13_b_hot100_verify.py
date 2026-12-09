"""G13 (Hot 100 part) verification of data_ext/billboard/hot100_weekly.parquet
 (1) vs billboard.com chart pages for the dates given on the command line (default: the two latest chart dates);
     raw HTML cached in data_ext/billboard/raw/bbcom/hot100_<date>.html
 (2) vs Polymarket winners in audit/tables_00/events_mapping.csv, NON-HOLDOUT events only (title date <= 2026-11-13).
Outputs: data_ext/billboard/verify_vs_billboardcom.csv, data_ext/billboard/verify_vs_polymarket.csv
"""
import os, re, sys, time, unicodedata
import requests, pandas as pd
from bs4 import BeautifulSoup

ST = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT = os.path.join(ST, "data_ext", "billboard"); RAW = os.path.join(OUT, "raw", "bbcom"); os.makedirs(RAW, exist_ok=True)
H = {"User-Agent": "Mozilla/5.0 research-script"}
HOLDOUT_AFTER = pd.Timestamp("2026-11-13")


def norm(x):
    x = unicodedata.normalize("NFKD", str(x))
    x = "".join(c for c in x if not unicodedata.combining(c)).lower().replace("�", "")
    x = re.sub(r"\(.*?\)", " ", x)
    return re.sub(r"[^a-z0-9]", "", x)


def fetch(date):
    fp = os.path.join(RAW, f"hot100_{date}.html")
    if os.path.exists(fp) and os.path.getsize(fp) > 50000:
        return fp
    w = 5
    for i in range(5):
        try:
            r = requests.get(f"https://www.billboard.com/charts/hot-100/{date}/", headers=H, timeout=60)
            if r.status_code == 200 and len(r.content) > 50000:
                open(fp, "wb").write(r.content); time.sleep(3); return fp
            print("status", r.status_code, len(r.content), flush=True)
        except Exception as e:
            print("err", repr(e)[:100], flush=True)
        time.sleep(w); w *= 2
    return None


def parse(fp):
    s = BeautifulSoup(open(fp, "rb").read().decode("utf-8", "replace"), "html.parser")
    m = re.search(r"Week of ([A-Z][a-z]+ \d+, \d{4})", s.get_text(" ", strip=True))
    rows = []
    for i, c in enumerate(s.select("div.o-chart-results-list-row-container"), 1):
        t = c.select_one("h3#title-of-a-story")
        rows.append(dict(rank=i, bb_title=t.get_text(strip=True), bb_artist=t.find_next("span").get_text(strip=True)))
    return (pd.to_datetime(m.group(1)) if m else None), pd.DataFrame(rows)


df = pd.read_parquet(os.path.join(OUT, "hot100_weekly.parquet"))
dates = sys.argv[1:] or [d.strftime("%Y-%m-%d") for d in sorted(df[df.source.str.startswith("github")].chart_date.unique())[-2:]]   # latest two MIRROR weeks
res = []
for d in dates:
    fp = fetch(d)
    if fp is None:
        print(d, "billboard.com FETCH FAILED"); continue
    page_date, bb = parse(fp)
    mine = df[df.chart_date == d][["rank", "title", "artist"]]
    j = mine.merge(bb, on="rank", how="outer")
    j["chart_date"] = d; j["page_week_of"] = page_date
    j["title_match"] = j.title.map(norm) == j.bb_title.map(norm)
    j["artist_match"] = j.artist.map(norm) == j.bb_artist.map(norm)
    print(f"{d}: billboard.com page 'Week of' = {page_date.date() if page_date is not None else None}; rows parsed {len(bb)}; "
          f"title match {int(j.title_match.sum())}/{len(j)}; artist match {int(j.artist_match.sum())}/{len(j)}")
    bad = j[~j.title_match]
    if len(bad): print(bad.to_string())
    res.append(j)
if res:
    pd.concat(res).to_csv(os.path.join(OUT, "verify_vs_billboardcom.csv"), index=False)

# (2) Polymarket winners, non-holdout
ev = pd.read_csv(os.path.join(ST, "audit", "tables_00", "events_mapping.csv"))
ev = ev[ev.family.str.contains("billboard")].copy()
ev["title_date"] = pd.to_datetime(ev.title_date)
n_all = len(ev); n_hold = int((ev.title_date > HOLDOUT_AFTER).sum())
ev = ev[(ev.title_date <= HOLDOUT_AFTER)]
print(f"Billboard events in mapping: {n_all}; holdout (title date > 2026-11-13, not checked): {n_hold}; non-holdout: {len(ev)}; resolved: {int((ev.resolved == True).sum())}")
ev = ev[ev.resolved == True].rename(columns={"title": "event_title"})
top = df[df["rank"] <= 2][["chart_date", "rank", "title", "artist"]]
j = ev.merge(top, left_on=["title_date", "rank"], right_on=["chart_date", "rank"], how="left")
j["is_other"] = j.win_other.astype(str).str.lower().eq("true")
j["match"] = j.win_song.map(norm) == j.title.map(norm)
j["status"] = j.apply(lambda r: "chart_week_missing" if pd.isna(r.title) else ("other_won" if r.is_other else ("match" if r.match else "MISMATCH")), axis=1)
print(j.status.value_counts().to_dict())
print(j[j.status != "match"][["event_title", "title", "title_date", "rank", "win_label", "artist", "status"]].to_string())
j.to_csv(os.path.join(OUT, "verify_vs_polymarket.csv"), index=False)
