"""Audit liveFetcher snapshots: original (2026-11-15) vs our test rerun (2026-11-30 local / 12-01 UTC)."""
import json, sys, io
from pathlib import Path
import pandas as pd
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
REPO = Path(r"C:\Users\Sheam\Blockchain Project\UMD-Blockchain-Team-4")
OLD = REPO / "liveFetcher/charts/output"
NEW = REPO / "strategy/data_ext/livefetch_test/charts/output"
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30)

def load(root):
    out = {}
    for p in sorted(root.glob("*/*_latest.json")):
        d = json.loads(p.read_text(encoding="utf-8"))
        df = pd.DataFrame(d["rows"]); df["fetched_at"] = d["fetched_at"]
        out[f"{d['platform']}/{d['chart']}"] = df
    return out
old, new = load(OLD), load(NEW)
rows = []
for k in sorted(set(old) | set(new)):
    r = {"chart": k}
    for tag, src in (("old", old), ("new", new)):
        if k in src:
            df = src[k]
            r[f"{tag}_n"] = len(df); r[f"{tag}_fetched"] = df.fetched_at.iloc[0]
            r[f"{tag}_metric"] = df.metric_name.iloc[0]
            r[f"{tag}_metric_nn"] = int(df.metric.notna().sum())
            r[f"{tag}_url_nn"] = int(df.url.notna().sum())
            r[f"{tag}_rank_ok"] = bool((df["rank"].tolist() == list(range(1, len(df)+1))))
            r[f"{tag}_dup_rank"] = int(df["rank"].duplicated().sum())
            r[f"{tag}_blank_title"] = int((df.title == "").sum())
            r[f"{tag}_blank_art"] = int((df.artists == "").sum())
            r[f"{tag}_top1"] = f"{df.title.iloc[0]} - {df.artists.iloc[0]}"[:45]
    if k in old and k in new:
        a, b = old[k], new[k]
        ka = set(a.url.fillna(a.title + a.artists)); kb = set(b.url.fillna(b.title + b.artists))
        r["overlap_items"] = len(ka & kb)
        r["top10_overlap"] = len(set(a.head(10).url.fillna(a.title)) & set(b.head(10).url.fillna(b.title)))
    rows.append(r)
s = pd.DataFrame(rows)
print(s[["chart","old_n","new_n","old_fetched","new_fetched","old_metric","old_metric_nn","new_metric_nn","old_url_nn"]].to_string())
print(s[["chart","old_rank_ok","new_rank_ok","old_dup_rank","new_dup_rank","old_blank_title","old_blank_art","new_blank_art","overlap_items","top10_overlap"]].to_string())
print(s[["chart","old_top1","new_top1"]].to_string())

# history csv vs latest json consistency
for root, tag in ((OLD,"old"),(NEW,"new")):
    for p in sorted(root.glob("*/*_history.csv")):
        h = pd.read_csv(p, encoding="utf-8-sig")
        if h.fetched_at.nunique() != 1: print(tag, p.name, "snapshots:", h.fetched_at.nunique())
    print(tag, "history files all single-snapshot checked")

# Spotify specifics
for tag, src in (("old", old), ("new", new)):
    d, w = src["spotify/global_daily"], src["spotify/global_weekly"]
    print(f"\n[{tag}] spotify daily top5:"); print(d.head(5)[["rank","title","artists","metric"]].to_string())
    print(f"[{tag}] spotify weekly top5:"); print(w.head(5)[["rank","title","artists","metric"]].to_string())
    print("daily#1/#2 ratio", round(d.metric[0]/d.metric[1],3), "weekly#1/#2", round(w.metric[0]/w.metric[1],3),
          "weekly#1 / (7*daily#1)", round(w.metric[0]/(7*d.metric[0]),3))
    print("titles with ' - ' inside (partition risk):", int(d.title.str.contains(" - ").sum()), "multi-artist rows (comma):", int(d.artists.str.contains(",").sum()))
    print("url domain sample:", d.url.iloc[0])

# Join old spotify daily snapshot to repo spotify_daily.csv
sd = pd.read_csv(REPO / "YoutubeSpotify-data/spotify_daily.csv")
print("\nspotify_daily.csv cols:", list(sd.columns), "rows", len(sd), "date range", sd.iloc[:,0].min(), sd.iloc[:,0].max())
print(sd.head(3).to_string())
