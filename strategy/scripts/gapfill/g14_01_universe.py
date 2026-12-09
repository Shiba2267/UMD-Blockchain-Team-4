"""G14 step 1: song universe = Polymarket contenders (repo markets + 09 gap fill + fresh Gamma open events)
   + Spotify Global daily top-10 songs + Hot 100 top-10 songs, since 2025-10.
Output: data_ext/calendar/song_universe.csv (one row per song key)."""
import json, re, sys, datetime as dt
import pandas as pd, numpy as np
from g14_common import *

TODAY = dt.date.today().isoformat()


# ---- Polymarket: fresh Gamma discovery of open events (cached per day) ----
def classify(t, desc=""):
    m = re.match(r"Billboard Hot 100 #([12]) Song Week of", t)
    if m:
        return "billboard_hot100", int(m.group(1))
    m = re.match(r"#([12]) .*song.*this week\?", t)
    if m and "Spotify" in (t + (desc or "")):
        return ("spotify_us" if re.search(r"\bUS\b", t) else "spotify_global"), int(m.group(1))
    return None


gam_rows = []
off = 0
while True:
    j, fc = cached_json("gamma", f"events_open_{TODAY}_off{off}", "https://gamma-api.polymarket.com/events",
                        {"tag_id": 100, "closed": "false", "limit": 50, "offset": off, "order": "id", "ascending": "true"}, min_gap=0.5)
    if not j:
        break
    for e in j:
        c = classify(e.get("title", ""), e.get("description"))
        if not c:
            continue
        for m in e.get("markets", []):
            gam_rows.append(dict(family=c[0], rank=c[1], event_id=str(e["id"]), event_title=e["title"], market_id=str(m["id"]),
                                 label=m.get("groupItemTitle"), volume_shares=float(m["volume"]) if m.get("volume") is not None else np.nan,
                                 src="gamma_open_" + TODAY))
    if len(j) < 50:
        break
    off += 50
G = pd.DataFrame(gam_rows)
print("gamma open song events:", G.event_id.nunique() if len(G) else 0, "markets", len(G))
if len(G):
    print(G.drop_duplicates("event_id")[["event_id", "event_title"]].to_string(index=False))

M0 = pd.read_csv(REPO / "polymarket-history/data/markets.csv", dtype={"event_id": str, "market_id": str}, encoding="utf-8")
M0 = M0[["family", "rank", "event_id", "event_title", "market_id", "label", "volume_shares"]].assign(src="repo_markets")
M1 = pd.read_parquet(ST / "data_ext/probe_polymarket/gap_fill/markets.parquet")
M1 = M1[["family", "rank", "event_id", "event_title", "market_id", "label", "volume_shares"]].astype({"event_id": str, "market_id": str}).assign(src="gap_fill_09")
PM = pd.concat([M0, M1, G], ignore_index=True).drop_duplicates("market_id", keep="first")
PM = PM[PM.label.notna()]
PM = PM[~PM.label.str.match(r"^Song [A-Z0-9]+$") & ~PM.label.str.strip().str.lower().eq("other")].copy()
print("PM sources:", PM.src.value_counts().to_dict())

MOJI = {"AD�LA": "ADÉLA", "ADELA": "ADÉLA", "Choosin� Texas": "Choosin' Texas", "LA CANCI�N": "LA CANCIÓN",
        "Tit� Me Pregunt�": "Tití Me Preguntó", "Malcom Todd": "Malcolm Todd", "Pink Pantheress": "PinkPantheress", "Beyonce": "Beyoncé"}
SWAPPED = {"Drake & Don Toliver - Solar Eclipse": ("Solar Eclipse", "Drake & Don Toliver")}
TITLE_ALIAS = {"i hate that i made you love me": "hate that i made you love me", "Wonderwall Remastered": "Wonderwall"}


def parse_label(lab):
    lab = lab.strip()
    for a, b in MOJI.items():
        lab = lab.replace(a, b)
    if lab in SWAPPED:
        return SWAPPED[lab]
    if " - " in lab:
        s, a = lab.rsplit(" - ", 1)
    elif " by " in lab:
        s, a = lab.rsplit(" by ", 1)
    else:
        s, a = lab, ""
    s = TITLE_ALIAS.get(s.strip(), s.strip())
    return s, a.strip()


PM[["song", "artist"]] = PM.label.apply(lambda x: pd.Series(parse_label(x)))
PM["key"] = PM.song.map(tkey) + "|" + PM.artist.map(akey)

# taker USD per market from the tape (repo events) and the gap-fill trades
tape = pd.read_parquet(ST / "data_ext/tape_enriched_roles.parquet", columns=["market_id", "usd", "taker"])
v0 = tape[tape.taker].groupby("market_id").usd.sum()
v0.index = v0.index.astype(str)
g = pd.read_parquet(ST / "data_ext/probe_polymarket/gap_fill/trades_all_rows.parquet")
gm = pd.read_parquet(ST / "data_ext/probe_polymarket/gap_fill/markets.parquet")[["market_id", "condition_id"]].astype(str)
g = g[g.is_taker].merge(gm, on="condition_id")
g["usd"] = g["size"] * g["price"]
v1 = g.groupby("market_id").usd.sum()
vol = pd.concat([v0, v1[~v1.index.isin(v0.index)]])
PM["taker_usd"] = PM.market_id.map(vol).fillna(0.0)


def agg_pm(d):
    return pd.Series(dict(pm_song=d.song.value_counts().index[0], pm_artist=d.artist.value_counts().index[0],
                          pm_labels=" || ".join(sorted(d.label.str.strip().unique())), pm_n_markets=len(d), pm_n_events=d.event_id.nunique(),
                          pm_families=",".join(sorted(d.family.unique())), pm_taker_usd=round(d.taker_usd.sum(), 2),
                          pm_volume_shares=round(d.volume_shares.fillna(0).sum(), 2),
                          pm_first_title=d.event_title.iloc[0]))


P = PM.groupby("key").apply(agg_pm, include_groups=False).reset_index()
print("Polymarket named markets", len(PM), "events", PM.event_id.nunique(), "distinct songs", len(P))

# ---- Spotify Global daily top 10 ----
sp = pd.read_csv(REPO / "YoutubeSpotify-data/spotify_daily.csv", encoding="utf-8-sig", parse_dates=["date"])
sp["key"] = sp.title.map(tkey) + "|" + sp.artist.map(akey)
allsp = sp.groupby("key").agg(sp_title=("title", "first"), sp_artist=("artist", "first"), sp_featured=("featured", "first"),
                              sp_track_ids=("track_id", lambda x: ",".join(sorted(set(x.dropna())))), sp_first_date=("date", "min"),
                              sp_best_rank=("rank", "min"), sp_days=("date", "nunique"), sp_max_streams=("streams", "max")).reset_index()
top = sp[sp["rank"] <= 10].groupby("key").agg(sp_top10_days=("date", "nunique"), sp_first_top10=("date", "min")).reset_index()
print("Spotify Global top-10 songs (rank<=10):", len(top), "| file dates", sp.date.min().date(), sp.date.max().date())

# ---- Hot 100 top 10 ----
h = pd.read_csv(ST / "data_ext/probe_billboard/hot100_weekly_2025-10_to_2026-11.csv")
h["key"] = h.song.map(tkey) + "|" + h.artist.map(akey)
allh = h.groupby("key").agg(bb_song=("song", "first"), bb_artist=("artist", "first"), bb_peak=("this_week", "min"),
                            bb_first_chart_date=("chart_date", "min"), bb_weeks_in_file=("chart_date", "nunique")).reset_index()
htop = h[h.this_week <= 10].groupby("key").agg(bb_top10_weeks=("chart_date", "nunique"), bb_first_top10=("chart_date", "min")).reset_index()
print("Hot 100 top-10 songs:", len(htop), "| chart dates", h.chart_date.min(), h.chart_date.max())

keys = sorted(set(P.key) | set(top.key) | set(htop.key))
U = pd.DataFrame({"key": keys}).merge(P, on="key", how="left").merge(allsp, on="key", how="left").merge(top, on="key", how="left") \
    .merge(allh, on="key", how="left").merge(htop, on="key", how="left")
U["in_polymarket"] = U.pm_n_markets.notna()
U["in_spotify_top10"] = U.sp_top10_days.notna()
U["in_hot100_top10"] = U.bb_top10_weeks.notna()
U["title"] = U.sp_title.fillna(U.pm_song).fillna(U.bb_song)
U["artist_full"] = U.sp_artist.fillna(U.pm_artist).fillna(U.bb_artist)
U["primary_artist"] = U.artist_full.map(primary_artist)
U["pm_taker_usd"] = U.pm_taker_usd.fillna(0)
U = U.sort_values(["pm_taker_usd", "key"], ascending=[False, True]).reset_index(drop=True)
U["pm_volume_rank"] = np.where(U.in_polymarket, U.pm_taker_usd.rank(ascending=False, method="first"), np.nan)
U.to_csv(CAL / "song_universe.csv", index=False, encoding="utf-8")
print("universe:", len(U), "| pm", int(U.in_polymarket.sum()), "sp10", int(U.in_spotify_top10.sum()), "bb10", int(U.in_hot100_top10.sum()))
pd.set_option("display.width", 250)
print(U[["key", "title", "primary_artist", "pm_taker_usd", "in_polymarket", "in_spotify_top10", "in_hot100_top10"]].to_string())
