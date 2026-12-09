"""G07 step d: validate the crosswalk against independent chart truth and against the G02 label matcher.

Checks (holdout events, title date after 2026-11-13, are excluded from the winner checks):
 1. Spotify winners: for each resolved market with won=True, the kworb weekly chart row at the market's rank in the tracking week
    must carry one of the song's named track ids.
 2. Billboard winners: the Hot 100 row at the market's rank on the title Saturday must be one of the song's Billboard strings.
 3. G02 (contender_label_to_track_ids.csv) agreement, label by label.
 4. Uniqueness: one song per label, per track id, per Billboard string, per radio string, per Apple id.
Writes data_ext/xwalk/validation_winners.csv and validation_vs_g02.csv.
"""
import glob
import pandas as pd, numpy as np
from g07_common import DX, XW

sw = pd.read_csv(XW / "song_crosswalk.csv", dtype=str).fillna("")
mk = pd.read_csv(XW / "market_to_song.csv")
tk = pd.read_csv(XW / "song_track_ids.csv")
mm = pd.read_csv(DX / "pm" / "market_master.csv")
mk = mk.merge(mm[["market_id", "won"]], on="market_id")
mk["won_b"] = mk.won.astype(str).str.lower().eq("true")
named = tk[tk.role == "named_version"].groupby("song_key").track_id.agg(set).to_dict()
allv = tk.groupby("song_key").track_id.agg(set).to_dict()

# weekly Spotify truth: final G03 tables if present, else the interim chart rows
wk = []
for f in glob.glob(str(DX / "spotify" / "weekly_top200_*.parquet")):
    d = pd.read_parquet(f)
    if "region" not in d.columns:
        d["region"] = "global" if "global" in f else "us"
    wk.append(d)
wsrc = "spotify/weekly_top200_{global,us}.parquet"
if not wk:
    wk = [pd.read_parquet(DX / "spotify" / "interim" / "g03_chart_rows.parquet")]
    wsrc = "spotify/interim/g03_chart_rows.parquet"
wk = pd.concat(wk, ignore_index=True)
wcol = next(c for c in ("week_end_thursday", "chart_date", "week_end") if c in wk.columns)
wk["wk"] = pd.to_datetime(wk[wcol]).dt.strftime("%Y-%m-%d")
wk["region"] = wk.region.str.lower()
wk = wk.dropna(subset=["rank"]).drop_duplicates(["region", "wk", "rank"])
truth = wk.set_index(["region", "wk", "rank"])[["track_id", "title", "artist"]]
print("weekly truth from", wsrc, "| weeks:", wk.groupby("region").wk.nunique().to_dict())

bb = pd.read_parquet(DX / "billboard" / "hot100_weekly.parquet")
bb["cd"] = pd.to_datetime(bb.chart_date).dt.strftime("%Y-%m-%d")
bbt = bb.drop_duplicates(["cd", "rank"]).set_index(["cd", "rank"])[["title", "artist"]]
bbv = {r.song_key: set(r.billboard_variants.split(" || ")) for r in sw.itertuples()}

rows = []
w = mk[mk.won_b & ~mk.is_holdout.astype(bool)]
for r in w.itertuples():
    if r.family in ("spotify_global", "spotify_us"):
        k = ("global" if r.family == "spotify_global" else "us", str(r.tracking_week_thu)[:10], float(r.rank))
        if k not in truth.index:
            rows.append(dict(market_id=r.market_id, family=r.family, rank=r.rank, title_date=r.title_date, label=r.label, song_key=r.song_key,
                             truth="", result="no_truth_row"))
            continue
        t = truth.loc[k]
        ok = t.track_id in named.get(r.song_key, set())
        res = "match" if ok else ("match_other_version" if t.track_id in allv.get(r.song_key, set()) else "MISMATCH")
        rows.append(dict(market_id=r.market_id, family=r.family, rank=r.rank, title_date=r.title_date, label=r.label, song_key=r.song_key,
                         truth=f"{t.track_id} {t.artist} - {t.title}", result=res))
    else:
        k = (str(r.title_date)[:10], int(r.rank))
        if k not in bbt.index:
            rows.append(dict(market_id=r.market_id, family=r.family, rank=r.rank, title_date=r.title_date, label=r.label, song_key=r.song_key,
                             truth="", result="no_truth_row"))
            continue
        t = bbt.loc[k]
        ok = f"{t.title} ~ {t.artist}" in bbv.get(r.song_key, set())
        rows.append(dict(market_id=r.market_id, family=r.family, rank=r.rank, title_date=r.title_date, label=r.label, song_key=r.song_key,
                         truth=f"{t.artist} - {t.title}", result="match" if ok else "MISMATCH"))
v = pd.DataFrame(rows)
v["source"] = np.where(v.family.eq("billboard_hot100"), "billboard/hot100_weekly.parquet", wsrc)
v.to_csv(XW / "validation_winners.csv", index=False, encoding="utf-8-sig")
print("\n1-2. named winners, non-holdout:", len(v))
print(v.groupby(["family", "result"]).size().unstack(fill_value=0).to_string())
bad = v[~v.result.eq("match")]
if len(bad):
    print(bad[["family", "rank", "title_date", "label", "truth", "result"]].to_string())

# 3. G02
g2p = DX / "spotify" / "g02_tables" / "contender_label_to_track_ids.csv"
if g2p.exists():
    g2 = pd.read_csv(g2p)
    lab2key = mk.drop_duplicates("label").set_index("label").song_key.to_dict()
    out = []
    for lab, g in g2.groupby("label"):
        key = lab2key.get(lab)
        ids2 = set(g.track_id.dropna())
        mine_n, mine_all = named.get(key, set()), allv.get(key, set())
        out.append(dict(label=lab, song_key=key, g02_ids="|".join(sorted(ids2)), g07_named_ids="|".join(sorted(mine_n)),
                        g02_ids_in_g07_named=len(ids2 & mine_n), g02_ids_g07_other_version="|".join(sorted((ids2 & mine_all) - mine_n)),
                        g02_ids_not_in_g07="|".join(sorted(ids2 - mine_all)), g07_named_not_in_g02="|".join(sorted(mine_n - ids2)),
                        label_in_market_master=key is not None))
    o = pd.DataFrame(out)
    o.to_csv(XW / "validation_vs_g02.csv", index=False, encoding="utf-8-sig")
    print(f"\n3. G02 labels: {len(o)} | in market_master: {int(o.label_in_market_master.sum())} | G02 had no id: {int((o.g02_ids == '').sum())}"
          f" | every G02 id is a G07 named id: {int(((o.g02_ids != '') & (o.g02_ids_not_in_g07 == '') & (o.g02_ids_g07_other_version == '')).sum())}"
          f" | G02 id is a G07 other-version: {int((o.g02_ids_g07_other_version != '').sum())} | G02 id unknown to G07: {int((o.g02_ids_not_in_g07 != '').sum())}"
          f" | G07 adds ids G02 lacks: {int((o.g07_named_not_in_g02 != '').sum())}")
    print(o[(o.g02_ids_g07_other_version != "") | (o.g02_ids_not_in_g07 != "") | ~o.label_in_market_master][
        ["label", "g02_ids_g07_other_version", "g02_ids_not_in_g07", "label_in_market_master"]].to_string())

# 4. uniqueness
print("\n4. uniqueness")
print("  labels -> >1 song:", int((mk.groupby("label").song_key.nunique() > 1).sum()), "| markets unmapped:", int(mk.song_key.isna().sum()),
      "| markets:", len(mk), "of", len(mm), "in market_master")
print("  track ids in >1 song:", int(tk.track_id.duplicated().sum()))
for col, sep in (("billboard_variants", " || "), ("kworb_radio_name_variants", " || "), ("apple_ids", "|")):
    s = sw[["song_key", col]].assign(x=sw[col].str.split(sep, regex=False)).explode("x")
    s = s[s.x != ""]
    print(f"  {col}: {len(s)} strings, in >1 song: {int(s.x.duplicated().sum())}")
print("  song_key unique:", sw.song_key.is_unique, "| songs:", len(sw))
