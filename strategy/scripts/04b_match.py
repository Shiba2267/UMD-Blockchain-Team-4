import sys
sys.path.insert(0, r"C:\Users\Sheam\Blockchain Project\UMD-Blockchain-Team-4\strategy\scripts")
import importlib
c = importlib.import_module("04_common")
import pandas as pd, numpy as np
pd.set_option("display.width", 250); pd.set_option("display.max_rows", 500); pd.set_option("display.max_columns", 40)
s = c.load_spotify()
k = s.groupby("song_key").agg(ntid=("track_id", "nunique"), ntit=("title", "nunique"), mx=("streams", "max"))
print("song_keys", len(k), "track_ids", s.track_id.nunique(), "keys with >1 tid", (k.ntid > 1).sum(), "keys w >1 title", (k.ntit > 1).sum())
d = s[s.duplicated(["date", "song_key"], keep=False)].sort_values(["date", "song_key"])
print("rows same day same key", len(d), "keys", d.song_key.nunique(), "days", d.date.nunique())
print(d.groupby("song_key").agg(n=("date", "size"), a=("date", "min"), b=("date", "max"), tids=("track_id", "nunique"), minrank=("rank", "min")).to_string())
print(d[d["rank"] <= 20][["date", "rank", "artist", "title", "streams", "streams_source", "track_id", "official_rank"]].head(40).to_string())
sw = s[s.song_key.isin(k[k.ntid > 1].index)].groupby(["song_key", "track_id"]).agg(a=("date", "min"), b=("date", "max"), n=("date", "size")).reset_index()
print("keys w multi tid that reached >=5M/day:")
print(sw[sw.song_key.isin(k[(k.ntid > 1) & (k.mx >= 5e6)].index)].to_string())
for fam in ["spotify_global", "spotify_us"]:
    m = c.match_markets(c.load_markets(fam), s)
    real = m[m.volume_shares > 0]
    print(fam, "real markets", len(real), "match rate", round(real.song_key.notna().mean(), 4), "vol-weighted",
          round(real[real.song_key.notna()].volume_shares.sum() / real.volume_shares.sum(), 4))
    print(real.match_type.value_counts())
    print(real[real.match_type != "exact"].groupby(["label", "match_type", "song_key"], dropna=False).agg(
        n=("market_id", "size"), first=("week_end_date", "min"), won=("won", "sum"), vol=("volume_shares", "sum")).to_string())
    print("unique real labels", real.label.nunique(), "unique songs matched", real.song_key.nunique())
    lab = real.dropna(subset=["song_key"]).groupby("song_key").label.unique()
    print("keys with >1 label spelling", (lab.map(len) > 1).sum())
    w = m[(m.won == 1)]
    print("winners unmatched:", w[w.song_key.isna()][["rank", "week_end_date", "label", "volume_shares"]].to_string())
    if fam == "spotify_global":
        flag = set(s[s.polymarket_contender].song_key); mk = set(real.song_key.dropna())
        print("flagged keys", len(flag), "matched keys", len(mk), "matched not flagged", sorted(mk - flag), "flagged not matched(global)", sorted(flag - mk))
        print("matched keys with >1 track_id:", int((k.loc[list(mk)].ntid > 1).sum()), "of", len(mk))
    m.to_csv(c.R + rf"\strategy\data_ext\04_{fam}_market_songkey.csv", index=False)
