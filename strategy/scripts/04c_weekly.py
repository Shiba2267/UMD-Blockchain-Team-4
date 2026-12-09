"""Weekly reconstruction of Spotify Global chart from daily sums and comparison with Polymarket outcomes."""
import sys
sys.path.insert(0, r"C:\Users\Sheam\Blockchain Project\UMD-Blockchain-Team-4\strategy\scripts")
import importlib
c = importlib.import_module("04_common")
import pandas as pd, numpy as np
pd.set_option("display.width", 260); pd.set_option("display.max_rows", 500); pd.set_option("display.max_columns", 40)
FAM = sys.argv[1] if len(sys.argv) > 1 else "spotify_global"
COL = "streams" if FAM == "spotify_global" else "us_streams"
s = c.load_spotify()
OUT = c.R + r"\strategy\data_ext"

# ---- overlap rows (two track ids, same song, same day)
if FAM == "spotify_global":
    d = s[s.duplicated(["date", "song_key"], keep=False)]
    x = d[d.song_key.str.startswith("expectations")].sort_values(["date", "rank"])[["date", "rank", "official_rank", "streams", "streams_source", "track_id"]]
    print("expectations overlap rows:\n", x.head(12).to_string())

s = s.dropna(subset=[COL])
daily = s.groupby(["date", "song_key"], as_index=False)[COL].sum().rename(columns={COL: "v"})
piv = daily.pivot(index="date", columns="song_key", values="v").sort_index()
alld = pd.date_range("2025-10-01", "2026-11-07")
piv = piv.reindex(alld)
base = {k: k.split("|")[0].split("~")[0] + "|" + k.split("|")[1] for k in piv.columns}


def week_sum(end_thu, ndays=7, start_shift=0):
    w = piv.loc[end_thu - pd.Timedelta(days=6) + pd.Timedelta(days=start_shift): end_thu + pd.Timedelta(days=start_shift)]
    return w


m = c.match_markets(c.load_markets(FAM), c.load_spotify())
m["close_date"] = pd.to_datetime(m.close_time_utc).dt.normalize()
ev = m.groupby(["rank", "event_id"]).agg(title=("event_title", "first"), title_date=("title_date", "first"), week_end_date=("week_end_date", "first"),
                                         open=("open_time_utc", "min"), closed=("closed", "min"), real=("volume_shares", lambda v: (v > 0).sum())).reset_index()
win = m[m.won == 1].set_index("event_id")[["label", "song_key", "close_time_utc"]]
ev = ev.join(win, on="event_id")
ev["title_dow"] = ev.title_date.dt.day_name()
ev["wed_dow"] = pd.to_datetime(ev.week_end_date).dt.day_name()
print(ev.groupby(["title_dow", "wed_dow"]).size())
# anchor: last Thursday on or before title date
ev["thu"] = ev.title_date.map(lambda d: d - pd.Timedelta(days=(d.dayofweek - 3) % 7))
ev["open_minus_weekstart_h"] = (pd.to_datetime(ev.open) - (ev.thu - pd.Timedelta(days=6))).dt.total_seconds() / 3600
ev["close_minus_weekend_h"] = (pd.to_datetime(ev.close_time_utc) - (ev.thu + pd.Timedelta(days=1))).dt.total_seconds() / 3600


def resolve(key, w):
    """if label is unqualified and sibling versions exist (remix etc.), keep the key as is (report separately)."""
    return key


def rank_of(key, tot):
    if key not in tot.index or np.isnan(tot.get(key, np.nan)):
        return np.nan
    return int((tot > tot[key]).sum() + 1)


# ---- empirical alignment test: shift window by o days relative to [thu-6, thu]
print("\n== ALIGNMENT TEST (", FAM, ") share of events where true winner has reconstructed rank == market rank, by window shift (days) ==")
closed = ev[(ev.closed == 1) & ev.song_key.notna()]
res = []
for o in range(-14, 9):
    hit = {1: [], 2: []}
    for r in closed.itertuples():
        e = r.thu + pd.Timedelta(days=o)
        if e > piv.index.max() or e - pd.Timedelta(days=6) < piv.index.min():
            continue
        tot = piv.loc[e - pd.Timedelta(days=6): e].sum(min_count=1)
        hit[r.rank].append(rank_of(r.song_key, tot) == r.rank)
    res.append((o, len(hit[1]), np.mean(hit[1]) if hit[1] else np.nan, len(hit[2]), np.mean(hit[2]) if hit[2] else np.nan))
print(pd.DataFrame(res, columns=["shift_days", "n_rank1", "acc_rank1", "n_rank2", "acc_rank2"]).round(3).to_string(index=False))

# ---- per-event reconstruction at shift 0
rows = []
for r in ev.itertuples():
    e = r.thu
    w = piv.loc[e - pd.Timedelta(days=6): e]
    ndays_data = int(w.notna().any(axis=1).sum()) if len(w) else 0
    tot = w.sum(min_count=1).dropna().sort_values(ascending=False)
    cnt = w.notna().sum()
    rec = {"rank": r.rank, "event_id": r.event_id, "thu": e.date(), "title": r.title[-16:], "real": r.real, "closed": r.closed, "true": r.label, "true_key": r.song_key,
           "days_in_data": ndays_data}
    if len(tot) >= 3:
        rec.update(r1=tot.index[0], r1_days=int(cnt[tot.index[0]]), r2=tot.index[1], r2_days=int(cnt[tot.index[1]]), r3=tot.index[2],
                   w1=tot.iloc[0], w2=tot.iloc[1], w3=tot.iloc[2],
                   true_recon_rank=rank_of(r.song_key, tot) if isinstance(r.song_key, str) else np.nan,
                   true_days=int(cnt.get(r.song_key, 0)) if isinstance(r.song_key, str) else np.nan,
                   true_w=tot.get(r.song_key, np.nan) if isinstance(r.song_key, str) else np.nan)
    rows.append(rec)
E = pd.DataFrame(rows)
E["hit"] = E.true_recon_rank == E["rank"]
E["m12"] = (E.w1 - E.w2) / E.w1
E["m23"] = (E.w2 - E.w3) / E.w2
E.to_csv(OUT + rf"\04_{FAM}_event_reconstruction.csv", index=False)
show = E[["rank", "thu", "real", "closed", "true", "r1", "r1_days", "r2", "r2_days", "true_recon_rank", "true_days", "m12", "m23", "hit"]].copy()
show["true"] = show["true"].astype(str).str[:34]; show["r1"] = show.r1.astype(str).str[:30]; show["r2"] = show.r2.astype(str).str[:30]
print(show.round(3).to_string())
cl = E[(E.closed == 1)]
for rk in (1, 2):
    a = cl[cl["rank"] == rk]
    lab = a[a.true_key.notna()]
    print(f"\nrank {rk}: closed events {len(a)}, winner matched to a song {len(lab)}, of which in data window {lab.w1.notna().sum()}, hit {int(lab.hit.sum())} -> acc {lab.hit.mean():.3f}"
          f" ; complete 7-day winners only: {lab[lab.true_days == 7].hit.mean():.3f} (n={len(lab[lab.true_days == 7])})")
    print("misses:\n", lab[~lab.hit][["thu", "true", "true_recon_rank", "true_days", "r1", "r1_days", "r2", "r2_days", "m12", "m23"]].to_string())
print("\n'Other' winners / unmatched:", cl[cl.true_key.isna()][["rank", "thu", "true", "r1", "r2", "real"]].to_string())

# ---- coverage of contenders within tracking weeks
real = m[(m.volume_shares > 0) & m.song_key.notna()].merge(ev[["event_id", "thu"]], on="event_id")
cov = []
for r in real.itertuples():
    w = piv.loc[r.thu - pd.Timedelta(days=6): r.thu]
    n = int(w[r.song_key].notna().sum()) if r.song_key in w.columns else 0
    cov.append((r.market_id, r.rank, r.thu, r.label, r.won, r.last_yes_price, r.volume_shares, n, len(w)))
cov = pd.DataFrame(cov, columns=["market_id", "rank", "thu", "label", "won", "last", "vol", "days_present", "days_window"])
cov.to_csv(OUT + rf"\04_{FAM}_contender_week_coverage.csv", index=False)
full = cov[cov.days_window == 7]
print("\ncontender-week coverage (real matched markets, weeks fully inside data):", len(full))
print(full.days_present.value_counts().sort_index().to_string())
print("share with all 7 days:", round((full.days_present == 7).mean(), 3), " share with 0 days:", round((full.days_present == 0).mean(), 3))
print("vol-weighted share 7 days:", round(full[full.days_present == 7].vol.sum() / full.vol.sum(), 3))
print("markets with window outside data (week ends after data end):", (cov.days_window < 7).sum(), cov[cov.days_window < 7].thu.unique())
