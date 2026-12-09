"""Sanity checks on spotify_daily.csv: internal consistency, holes at the top of the chart, source quality, US coverage."""
import sys
sys.path.insert(0, r"C:\Users\Sheam\Blockchain Project\UMD-Blockchain-Team-4\strategy\scripts")
import importlib
c = importlib.import_module("04_common")
import pandas as pd, numpy as np
pd.set_option("display.width", 260); pd.set_option("display.max_rows", 500); pd.set_option("display.max_columns", 40)
s = c.load_spotify().sort_values(["date", "rank"])
OUT = c.R + r"\strategy\data_ext"

print("== 1. internal consistency ==")
# rank ordering by streams
bad = s.groupby("date").apply(lambda g: (g.streams.diff().dropna() > 0).sum(), include_groups=False)
print("days where streams not non-increasing in rank:", (bad > 0).sum(), "violating rows:", int(bad.sum()))
# change_vs_prev_day vs own data (same track id) and (same song key)
p = s[["date", "track_id", "streams"]].copy(); p["date"] = p.date + pd.Timedelta(days=1)
j = s.merge(p, on=["date", "track_id"], how="left", suffixes=("", "_prev"))
has = j.change_vs_prev_day.notna()
print("change filled:", round(has.mean(), 4), "| prev row exists by track_id:", round(j.streams_prev.notna().mean(), 4))
both = j[has & j.streams_prev.notna()]
diff = (both.streams - both.streams_prev - both.change_vs_prev_day)
print("rows with both:", len(both), "exact match:", int((diff == 0).sum()), "mismatch:", int((diff != 0).sum()), "max abs diff:", diff.abs().max())
print("change filled but no prev row by track_id:", int((has & j.streams_prev.isna()).sum()), "| prev row exists but change blank:", int((~has & j.streams_prev.notna()).sum()))
x = j[has & j.streams_prev.isna()]
print("  -> of those, implied prev streams = streams-change; sources:", x.streams_source.value_counts().to_dict())
pc = (both.change_vs_prev_day / both.streams_prev * 100 - both.pct_change_vs_prev_day).abs()
print("pct_change consistent (abs err<0.06pp):", round((pc < 0.06).mean(), 4), "max err", round(pc.max(), 3))
# official rank
o = s[s.official_rank.notna()]
print("official_rank known:", round(len(o) / len(s), 3), "| rank==official on full days:", round((o[o.full_chart_day]["rank"] == o[o.full_chart_day].official_rank).mean(), 4),
      "| on non-full days:", round((o[~o.full_chart_day]["rank"] == o[~o.full_chart_day].official_rank).mean(), 4))
print("official_rank known share by full_chart_day:", s.groupby("full_chart_day").official_rank.apply(lambda v: v.notna().mean()).round(3).to_dict())
print("official_rank dup within day:", int(o.duplicated(["date", "official_rank"]).sum()))
# missing official slots in top 10 / 20: rows above are missing if official_rank > rank
o2 = o.assign(gap=o.official_rank - o["rank"])
for N in (3, 5, 10, 20, 50):
    t = o2[o2.official_rank <= N].groupby("date").gap.max()
    print(f"  days where some official top-{N} row has official_rank>rank (=> a higher song is missing that day): {(t > 0).sum()} of {len(t)} days with official ranks; max gap {t.max()}")
t = o2[o2.official_rank <= 10].groupby("date").gap.max(); print("  dates (top10):", [str(d.date()) for d in t[t > 0].index][:80])

print("\n== 2. holes: song is top-N on nearest present day before AND after, but absent on the day ==")
daily = s.groupby(["date", "song_key"], as_index=False).streams.max()
piv = daily.pivot(index="date", columns="song_key", values="streams")
rk = piv.rank(axis=1, ascending=False)
holes = []
dates = piv.index
for i in range(1, len(dates) - 1):
    for N in (1, 2, 3, 5, 10, 20):
        prev_top = set(rk.columns[rk.iloc[i - 1] <= N]); next_top = set(rk.columns[rk.iloc[i + 1] <= N])
        miss = [k for k in prev_top | next_top if np.isnan(piv.iloc[i][k]) and (not np.isnan(piv.iloc[i - 1][k]) or True)]
        # require presence somewhere within +-7 days on both sides to exclude real entries/exits
        for k in miss:
            before = piv[k].iloc[max(0, i - 7):i].notna().any(); after = piv[k].iloc[i + 1:i + 8].notna().any()
            if before and after:
                holes.append((dates[i], N, k))
H = pd.DataFrame(holes, columns=["date", "N", "song_key"]).drop_duplicates()
for N in (1, 2, 3, 5, 10, 20):
    h = H[H.N == N]
    print(f"top-{N}: hole song-days {len(h)}, days affected {h.date.nunique()}, songs {h.song_key.nunique()}")
h5 = H[H.N == 5]
rows_per_day = s.groupby("date").size()
print("rows/day on top-5-hole days: median", rows_per_day.reindex(h5.date.unique()).median(), "| full_chart_day share:", s.drop_duplicates("date").set_index("date").full_chart_day.reindex(h5.date.unique()).mean())
print(h5.groupby("song_key").date.agg(["count", "min", "max"]).sort_values("count", ascending=False).head(25).to_string())
print("top-5 hole days list:", sorted({str(d.date()) for d in h5.date}))
# all gaps of songs that are ever top-10: gap run lengths
ever10 = rk.columns[(rk <= 10).any()]
runs = []
for k in ever10:
    v = piv[k].notna().values
    idx = np.where(v)[0]
    if len(idx) < 2: continue
    g = np.diff(idx) - 1
    runs += [(k, int(x)) for x in g if x > 0]
runs = pd.DataFrame(runs, columns=["k", "gap"])
print("internal gaps for songs ever top-10 (n songs %d): n gaps %d ; gap length dist:" % (len(ever10), len(runs)), runs.gap.describe().round(1).to_dict())
print("  gap<=4 days:", int((runs.gap <= 4).sum()), " (note: a gap can also be a genuine drop out of the Top 200)")

print("\n== 3. source quality: local smoothness of log streams, |log v_t - mean(log v_t-1, log v_t+1)| for songs present 3 consecutive days ==")
lp = np.log(piv)
dev = (lp - (lp.shift(1) + lp.shift(-1)) / 2).stack().rename("dev").reset_index()
src = s.sort_values("streams", ascending=False).drop_duplicates(["date", "song_key"])[["date", "song_key", "streams_source", "rank"]]
dev = dev.merge(src, on=["date", "song_key"])
print(dev.groupby("streams_source").dev.agg(n="size", mean_abs=lambda v: v.abs().mean(), p50=lambda v: v.abs().median(), p95=lambda v: v.abs().quantile(.95), p99=lambda v: v.abs().quantile(.99), mx=lambda v: v.abs().max()).round(4).to_string())
print("top-20 only:")
print(dev[dev["rank"] <= 20].groupby("streams_source").dev.agg(n="size", mean_abs=lambda v: v.abs().mean(), p95=lambda v: v.abs().quantile(.95), mx=lambda v: v.abs().max()).round(4).to_string())
print("largest deviations (possible bad derived values):")
print(dev.reindex(dev.dev.abs().sort_values(ascending=False).index).head(15).to_string())
print("source mix by full_chart_day:\n", pd.crosstab(s.streams_source, s.full_chart_day).to_string())
# 7-day identity check: derived_prev_week relies on chart 'change vs a week ago'. check weekly continuity
print("\n== 4. US coverage ==")
u = s[s.us_streams.notna()]
print("rows with us_streams:", len(u), round(len(u) / len(s), 4), "| us_rank present w/o streams:", int((s.us_rank.notna() & s.us_streams.isna()).sum()))
ud = u.groupby("date").agg(n=("us_rank", "size"), minr=("us_rank", "min"), maxr=("us_rank", "max"), top10=("us_rank", lambda v: (v <= 10).sum()), top5=("us_rank", lambda v: (v <= 5).sum()), top3=("us_rank", lambda v: (v <= 3).sum()))
ud = ud.reindex(pd.date_range(s.date.min(), s.date.max())).fillna(0)
print("days with any US rows:", int((ud.n > 0).sum()), "of", len(ud), "| US rows/day:", ud.n.describe().round(1).to_dict())
print("days with US #1 present:", int((ud.minr == 1).sum()), "| days with all of US top-3 present:", int((ud.top3 >= 3).sum()), "| all top-5:", int((ud.top5 >= 5).sum()), "| all top-10:", int((ud.top10 >= 10).sum()))
ud["m"] = ud.index.to_period("M")
print(ud.groupby("m").agg(days=("n", "size"), med_rows=("n", "median"), us1_days=("minr", lambda v: (v == 1).sum()), top3_days=("top3", lambda v: (v >= 3).sum()), top10_days=("top10", lambda v: (v >= 10).sum())).to_string())
print("us_rank dup in day:", int(u.duplicated(["date", "us_rank"]).sum()), "| max us_rank:", u.us_rank.max(), "| us_streams<=global streams:", round((u.us_streams <= u.streams).mean(), 4))
print("US share of global streams (us/global) quantiles:", (u.us_streams / u.streams).quantile([.05, .25, .5, .75, .95]).round(3).to_dict())
print("us rows by polymarket_contender:", u.polymarket_contender.value_counts().to_dict(), "| by source:", u.streams_source.value_counts().to_dict())
# songs big in US but not in Global Top 200 can never be here
print("us_rank values present on days with US#1 present, share of ranks 1..10 covered:", round((ud[ud.minr == 1].top10 / 10).mean(), 3))
