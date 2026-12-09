"""G07 refresh helper: backup the xwalk tables (mode before) and list new markets / labels / songs after a rebuild (mode after).
No outcomes or prices are read."""
import sys, shutil
import pandas as pd
from g07_common import DX, XW
sys.stdout.reconfigure(encoding="utf-8")
pd.set_option("display.width", 250); pd.set_option("display.max_colwidth", 70)
BK = XW / "work" / "backup_before_refresh_20261206"
mode = sys.argv[1]
if mode == "before":
    BK.mkdir(parents=True, exist_ok=True)
    for n in ("song_crosswalk.csv", "market_to_song.csv", "song_track_ids.csv", "validation_winners.csv", "validation_vs_g02.csv", "README.md"):
        shutil.copy2(XW / n, BK / n)
    (BK / "review_dump.txt").write_bytes((XW / "work" / "review_dump.txt").read_bytes())
    old = pd.read_csv(XW / "market_to_song.csv")
    mm = pd.read_csv(DX / "pm" / "market_master.csv")
    new = mm[~mm.market_id.isin(old.market_id)]
    print("old mapped markets", len(old), "| market_master", len(mm), "| new markets", len(new))
    print(new.groupby(["family", "rank", "title_date"]).size().to_string())
    nl = new[~new.label.isin(old.label)]
    print("new markets with a label never seen before:", len(nl), "| distinct labels", nl.label.nunique())
    print(nl.groupby("label").agg(n=("market_id", "size"), fams=("family", lambda s: ",".join(sorted(set(s))))).to_string())
else:
    old = pd.read_csv(BK / "market_to_song.csv"); mk = pd.read_csv(XW / "market_to_song.csv")
    osw = pd.read_csv(BK / "song_crosswalk.csv"); sw = pd.read_csv(XW / "song_crosswalk.csv")
    otk = pd.read_csv(BK / "song_track_ids.csv"); tk = pd.read_csv(XW / "song_track_ids.csv")
    mm = pd.read_csv(DX / "pm" / "market_master.csv")
    print("markets", len(old), "->", len(mk), "| market_master", len(mm), "| unmapped", int(mk.song_key.isna().sum()), "| missing from xwalk", int((~mm.market_id.isin(mk.market_id)).sum()))
    j = old[["market_id", "song_key", "spotify_track_ids", "quality"]].merge(mk[["market_id", "song_key", "spotify_track_ids", "quality"]], on="market_id", suffixes=("_o", "_n"))
    print("old markets: song_key changed", int((j.song_key_o != j.song_key_n).sum()), "| track ids changed", int((j.spotify_track_ids_o.fillna("") != j.spotify_track_ids_n.fillna("")).sum()),
          "| quality changed", int((j.quality_o != j.quality_n).sum()))
    ch = j[j.spotify_track_ids_o.fillna("") != j.spotify_track_ids_n.fillna("")]
    print(ch.drop_duplicates("song_key_n")[["song_key_n", "spotify_track_ids_o", "spotify_track_ids_n", "quality_o", "quality_n"]].to_string())
    print("songs", len(osw), "->", len(sw), "| new song keys:", sorted(set(sw.song_key) - set(osw.song_key)), "| dropped:", sorted(set(osw.song_key) - set(sw.song_key)))
    print("track ids", len(otk), "->", len(tk), "| new:", len(set(tk.track_id) - set(otk.track_id)), "| dropped:", len(set(otk.track_id) - set(tk.track_id)))
    print(tk[~tk.track_id.isin(otk.track_id)][["song_key", "track_id", "role", "spotify_title", "spotify_artist", "first_date_seen", "last_date_seen", "decision_basis"]].to_string())
    new = mk[~mk.market_id.isin(old.market_id)]
    print("NEW markets", len(new), "by quality", new.quality.value_counts().to_dict())
    g = new[new.family == "spotify_global"]
    print("NEW spotify_global markets", len(g), "| with song_key", int(g.song_key.notna().sum()), "| with spotify id", int(g.spotify_track_ids.fillna("").ne("").sum()))
    print(g[["market_id", "event_id", "rank", "title_date", "label", "song_key", "spotify_track_ids", "review_flag", "quality"]].to_string())
    o = new[new.family != "spotify_global"]
    print("NEW other-family markets without spotify id / not ok:")
    print(o[o.quality != "ok"][["market_id", "family", "rank", "title_date", "label", "song_key", "spotify_track_ids", "quality"]].to_string())
    print("new markets whose song_key is new:")
    print(new[~new.song_key.isin(osw.song_key)][["market_id", "family", "rank", "title_date", "label", "song_key", "spotify_track_ids", "quality"]].to_string())
