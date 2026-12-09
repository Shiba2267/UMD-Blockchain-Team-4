"""G04 step d: build the authoritative Spotify GLOBAL daily panel.
Input : interim/g04_cells_stage1.parquet (+ candidates, chart rows) from steps b/c, spotify/weekly_top200_global.parquet (G03),
        xwalk/song_track_ids.csv + xwalk/market_to_song.csv (G07), pm/event_master.csv (G01). No network.
Steps : 1 song keys; 2 flag kworb values that exceed a better official rank (kworb adds two track ids of one song);
        3 exact solves (kworb 7Day total, kworb Total differences, weekly chart total), iterated;
        4 approximate fill of the remaining days of weekly-chart songs (weekly remainder spread by interpolation);
        5 song-level view (max over the track ids of the named version);
        6 contender completeness per Polymarket spotify_global event; 7 weekly reconstruction check before / after.
Output: spotify/global_daily_patched.parquet (per track id), spotify/global_daily_song.parquet (per song),
        spotify/global_contender_completeness.csv, spotify/g04_tables/*.csv"""
import os, sys, json, warnings
warnings.simplefilter("ignore")
import pandas as pd, numpy as np
from g04_common import DX, OUT as OUT0, INT as INT0, REPO, START, HOLDOUT_AFTER, ntitle, nartist, week_thu, VARIANT, INT_V as INT, OUT_V as OUT, TAB_V as TAB

pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40); pd.set_option("display.max_colwidth", 60)
LOG = []


def say(*a):
    s = " ".join(str(x) for x in a)
    print(s, flush=True); LOG.append(s)


cells = pd.read_parquet(os.path.join(INT, "g04_cells_stage1.parquet"))
cand = pd.read_parquet(os.path.join(INT, "g04_candidates.parquet"))
ch = pd.read_parquet(os.path.join(INT0, "g04_obs_chart.parquet"))
meta = pd.read_parquet(os.path.join(INT, "g04_track_meta.parquet")).set_index("track_id")
full_days = set(pd.read_csv(os.path.join(INT, "g04_full_chart_days.csv")).date)
off7 = pd.read_parquet(os.path.join(INT, "g04_offchart.parquet"))
W = pd.read_parquet(os.path.join(OUT0, "weekly_top200_global.parquet"))
W["week"] = W.week_end_thursday.astype(str).str[:10]
W = W[(W.week >= "2025-09-25") & W.quality.isin(["direct", "derived_next_week", "track_page", "track_page_archived"])].copy()
xw = pd.read_csv(os.path.join(DX, "xwalk", "song_track_ids.csv"))
m2s = pd.read_csv(os.path.join(DX, "xwalk", "market_to_song.csv"))
m2s = m2s[m2s.family == "spotify_global"].copy()
ev = pd.read_csv(os.path.join(DX, "pm", "event_master.csv"))
ev = ev[ev.family == "spotify_global"].copy()

DATES = pd.date_range(START, cells.date.max()).strftime("%Y-%m-%d")
LAST = cells.date.max()
say("panel window", DATES[0], "..", LAST, "| stage-1 cells", len(cells))

# ------------------------------------------------------------------ 1 song keys
named = xw[xw.role == "named_version"].set_index("track_id").song_key.to_dict()
other = xw[xw.role == "other_version"].set_index("track_id").song_key.to_dict()
all_ids = sorted(set(cells.track_id) | set(W.track_id) | set(named) | set(other))
for a in W.alias_track_ids.dropna():
    all_ids = sorted(set(all_ids) | set(x for x in str(a).split(",") if len(x) == 22))
wmeta = W.sort_values("week").drop_duplicates("track_id", keep="last").set_index("track_id")[["title", "artist"]]


def tmeta(t):
    if t in meta.index:
        r = meta.loc[t]; return r.title, r.artist, r.featured
    if t in wmeta.index:
        r = wmeta.loc[t]; return r.title, r.artist, None
    return None, None, None


rows = []
for t in all_ids:
    ti, ar, fe = tmeta(t)
    if t in named:
        k, basis = named[t], "xwalk_named_version"
    elif t in other:
        k, basis = other[t] + "~other_version:" + (ntitle(ti).split("~")[1] if ti and "~" in ntitle(ti) else t[:6]), "xwalk_other_version"
    elif ti:
        k, basis = ntitle(ti) + "|" + nartist(ar), "title_artist"
    else:
        k, basis = "unknown|" + t, "no_metadata"
    rows.append(dict(track_id=t, song_key=k, key_basis=basis, title=ti, artist=ar, featured=fe))
SK = pd.DataFrame(rows).set_index("track_id")
# kworb keeps its own canonical track id for a song whose Spotify URI changed, so the official files and kworb can carry
# DIFFERENT ids for the same chart entry. Pair them by identical streams on the same day and give both the same song key.
_o = cand[cand.source == "official_spotify_charts"]
ALIAS = pd.DataFrame(columns=["kworb_track_id", "official_track_id", "n_days_equal", "first_date", "last_date"])
if len(_o):
    _os = set(zip(_o.date, _o.track_id))
    _k = cand[(cand.source != "official_spotify_charts") & (cand.tier == 1) & cand.date.isin(set(_o.date))].drop_duplicates(["date", "track_id", "streams"])
    _k = _k[[(d, t) not in _os for d, t in zip(_k.date, _k.track_id)]]
    _m = _k.merge(_o[["date", "streams", "track_id"]], on=["date", "streams"], suffixes=("", "_off"))
    ALIAS = _m.groupby(["track_id", "track_id_off"]).agg(n_days_equal=("date", "nunique"), first_date=("date", "min"), last_date=("date", "max")).reset_index()
    ALIAS = ALIAS.rename(columns={"track_id": "kworb_track_id", "track_id_off": "official_track_id"})
    ALIAS["kworb_song_key"] = ALIAS.kworb_track_id.map(SK.song_key); ALIAS["official_song_key_before"] = ALIAS.official_track_id.map(SK.song_key)
    ALIAS["title"] = ALIAS.official_track_id.map(SK.title); ALIAS["artist"] = ALIAS.official_track_id.map(SK.artist)
    ALIAS["rekeyed"] = False
    for i_, a_ in ALIAS.iterrows():
        if a_.kworb_song_key != a_.official_song_key_before and a_.official_track_id not in named and a_.official_track_id in SK.index:
            SK.at[a_.official_track_id, "song_key"] = a_.kworb_song_key; SK.at[a_.official_track_id, "key_basis"] = "alias_of_kworb_id_same_streams"
            ALIAS.at[i_, "rekeyed"] = True
    say("kworb id / official id alias pairs (same streams, same day, different id):", len(ALIAS), "| re-keyed to the kworb song key:", int(ALIAS.rekeyed.sum()))
ALIAS.to_csv(os.path.join(TAB, "track_id_aliases_kworb_vs_official.csv"), index=False)
key_of = SK.song_key.to_dict()
ids_of = SK.reset_index().groupby("song_key").track_id.apply(list).to_dict()
contender_keys = set(m2s.song_key.dropna())
say("track ids", len(SK), "| song keys", SK.song_key.nunique(), "| keys with >1 id", int((SK.groupby("song_key").size() > 1).sum()),
    "| contender songs (spotify_global)", len(contender_keys))

# ------------------------------------------------------------------ matrices
cells = cells[cells.date.isin(set(DATES))].copy()
V = cells.pivot(index="date", columns="track_id", values="streams").reindex(index=DATES).astype("float64")
for t in all_ids:
    if t not in V.columns:
        V[t] = np.nan


class _Vals:
    __slots__ = ("values",)

    def __init__(self, v):
        self.values = v


class _Loc:
    def __init__(self, m):
        self.m = m

    def __getitem__(self, k):
        return self.m.a[self.m.ri[k[0]], self.m.ci[k[1]]]

    def __setitem__(self, k, v):
        self.m.a[self.m.ri[k[0]], self.m.ci[k[1]]] = v


class Mat:
    """date x track_id float matrix with the few DataFrame accessors this script uses (pandas was 50x slower here)"""

    def __init__(self, df):
        self.a = df.to_numpy(dtype="float64", copy=True)
        self.index = list(df.index); self.columns = set(df.columns)
        self.ri = {d: i for i, d in enumerate(df.index)}; self.ci = {c: i for i, c in enumerate(df.columns)}
        self.loc = _Loc(self)

    def __getitem__(self, k):
        if isinstance(k, str):
            return _Vals(self.a[:, self.ci[k]])
        return _Vals(self.a[:, [self.ci[c] for c in k]])


V = Mat(V)
cell_info = cells.set_index(["date", "track_id"])
new_rows = {}        # (date, track_id) -> dict(streams, flag, method, source, quality)
repairs = {}         # (date, track_id) -> original kworb value
cut200 = cand[(cand["rank"] == 200)].drop_duplicates("date").set_index("date").streams.to_dict()
dix = {d: i for i, d in enumerate(DATES)}

# ------------------------------------------------------------------ 2 values above a better official rank
r = cells.dropna(subset=["rank"]).sort_values(["date", "rank"]).copy()
sus = []
for d, g in r.groupby("date"):
    s, rk = g.streams.values, g["rank"].values
    for i in range(1, len(g)):
        prev = s[max(0, i - 2):i][rk[max(0, i - 2):i] < rk[i]]
        if len(prev) and s[i] > prev.max():
            sus.append(g.index[i])
S = cells.loc[sus].copy()
S["is_official"] = S.source.eq("official_spotify_charts")
say("cells whose streams exceed the two nearest better-ranked cells:", len(S), "| of which official source:", int(S.is_official.sum()))
S = S[~S.is_official]
S["title"] = S.track_id.map(SK.title); S["artist"] = S.track_id.map(SK.artist)
S[["date", "track_id", "title", "artist", "rank", "streams", "source", "all_sources"]].to_csv(os.path.join(TAB, "suspect_kworb_merged_cells.csv"), index=False)
for _, x in S.iterrows():
    repairs[(x.date, x.track_id)] = int(x.streams)
    V.loc[x.date, x.track_id] = np.nan
if len(S):
    say(S[["date", "title", "artist", "rank", "streams", "source"]].to_string())


# ------------------------------------------------------------------ 3 exact solves
def setv(d, t, v, method, source, quality="ok"):
    V.loc[d, t] = float(v)
    new_rows[(d, t)] = dict(streams=int(v), flag="derived_exact", method=method, source=source, quality=quality)


def plausible(v, known):
    known = known[~np.isnan(known)]
    if v <= 0 or len(known) == 0:
        return False
    med = np.median(known)
    return 0.25 * med <= v <= 4 * med


chp = ch.sort_values(["chart_date", "capture_ts"]).drop_duplicates(["chart_date", "track_id"], keep="last")
stats = dict(d7_checked=0, d7_exact=0, d7_solved=0, d7_off=0, tot_checked=0, tot_exact=0, tot_solved=0, tot_off=0,
             wk_solved=0, wk_fail=0)
offchart = set(zip(off7.date, off7.track_id))

# a song-day is KNOWN off chart when (a) a complete Top 200 of that day exists and the song is not on it, or (b) at least
# one of the song's ids is proven off chart that day (D+7 page, 7Day/Total identity, track page '--' or no row, kworb 404)
# and no other id of the song has values within 14 days of it without being proven off chart as well
off_basis = dict(zip(zip(off7.date, off7.track_id), off7.basis))


def song_off(d, k):
    if d in full_days:
        return "full_top200_chart_without_song"
    ids = [t for t in ids_of.get(k, []) if t in V.columns]
    offs = [t for t in ids if (d, t) in offchart]
    if not offs:
        return ""
    i = dix.get(d)
    for t in ids:
        if t in offs or i is None:
            continue
        if not np.isnan(V[t].values[max(0, i - 14):i + 15]).all():
            return ""
    return "|".join(sorted({off_basis.get((d, t), "kworb_7day_or_total_identity") for t in offs}))


Vnp = None


def pass_7day(validate=False):
    n = 0
    for x in chp.dropna(subset=["d7"]).itertuples():
        i = dix.get(x.chart_date)
        if i is None or i < 6 or x.track_id not in V.columns:
            continue
        win = V[x.track_id].values[i - 6:i + 1]
        nn = int(np.isnan(win).sum())
        if nn == 0 and validate:
            stats["d7_checked"] += 1; stats["d7_exact"] += int(abs(np.nansum(win) - x.d7) < 0.5)
        elif nn == 1:
            j = int(np.where(np.isnan(win))[0][0]); d = DATES[i - 6 + j]
            v = x.d7 - np.nansum(win)
            if v == 0:
                if (d, x.track_id) not in offchart:
                    offchart.add((d, x.track_id)); stats["d7_off"] += 1
            elif plausible(v, win) and (d not in cut200 or d not in full_days or v <= cut200[d]) and (d, x.track_id) not in offchart:
                # a day absent from a full chart is off-chart and not part of 7Day, so only fill days that could be on chart
                if d in full_days:
                    continue
                setv(d, x.track_id, v, "kworb_7day_total_minus_6_days", f"kworb_daily_chart_{x.page_kind}:7Day@{x.chart_date}")
                stats["d7_solved"] += 1; n += 1
    return n


def pass_total(validate=False):
    n = 0
    for t, g in chp.dropna(subset=["total"]).groupby("track_id"):
        if t not in V.columns or len(g) < 2:
            continue
        col = V[t].values
        ds, tots, kinds = g.chart_date.values, g.total.values, g.page_kind.values
        for a in range(len(g) - 1):
            ia, ib = dix.get(ds[a]), dix.get(ds[a + 1])
            if ia is None or ib is None or ib - ia > 10:
                continue
            win = col[ia + 1:ib + 1]
            diff = tots[a + 1] - tots[a]
            nn = int(np.isnan(win).sum())
            if nn == 0 and validate:
                stats["tot_checked"] += 1; stats["tot_exact"] += int(abs(np.nansum(win) - diff) < 0.5)
            elif nn == 1:
                j = int(np.where(np.isnan(win))[0][0]); d = DATES[ia + 1 + j]
                v = diff - np.nansum(win)
                ctx = col[max(0, ia - 3):ib + 4]
                if v == 0:
                    if (d, t) not in offchart:
                        offchart.add((d, t)); stats["tot_off"] += 1
                elif plausible(v, ctx) and d not in full_days and (d, t) not in offchart:
                    setv(d, t, v, "kworb_total_difference_minus_known_days", f"kworb_daily_chart_{kinds[a+1]}:Total@{ds[a]}..{ds[a+1]}")
                    stats["tot_solved"] += 1; n += 1
    return n


W["song_key"] = W.track_id.map(key_of)
W["n_rows_song_week"] = W.groupby(["week", "song_key"]).track_id.transform("size")


def week_series(x):
    """(dates, ids used, values) for one weekly chart row: its own id(s); if the song has only this row in the week,
    the per-day max over all ids of the song (covers track-id switches)."""
    thu = pd.Timestamp(x.week)
    days = [(thu - pd.Timedelta(days=k)).strftime("%Y-%m-%d") for k in range(6, -1, -1)]
    ids = [x.track_id] + [a for a in str(x.alias_track_ids or "").split(",") if len(a) == 22]
    if x.n_rows_song_week == 1:
        ids = list(dict.fromkeys(ids + ids_of.get(x.song_key, [])))
    ids = [i for i in ids if i in V.columns]
    if any(d not in dix for d in days):
        return days, ids, None
    i0 = dix[days[0]]
    M = V[ids].values[i0:i0 + 7]
    return days, ids, M


def pass_weekly():
    n = 0
    for x in W.itertuples():
        days, ids, M = week_series(x)
        if M is None or not len(ids):
            continue
        with np.errstate(all="ignore"):
            vals = np.nanmax(M, axis=1) if M.shape[1] else np.full(7, np.nan)
        nn = int(np.isnan(vals).sum())
        if nn != 1:
            continue
        j = int(np.where(np.isnan(vals))[0][0]); d = days[j]
        v = float(x.streams) - np.nansum(vals)
        was_sus = (d, x.track_id) in repairs
        ok = v > 0
        if ok and d in full_days and d in cut200 and not was_sus and v > cut200[d] * 1.0005:
            ok = False          # the song is absent from a complete Top 200 that day, so it must be below the cut-off
        if ok and was_sus and v >= repairs[(d, x.track_id)]:
            ok = False
        if not ok:
            stats["wk_fail"] += 1
            fails.append(dict(week=x.week, track_id=x.track_id, title=x.title, date=d, solved=v, weekly=int(x.streams),
                              cut200=cut200.get(d), full_day=d in full_days))
            continue
        below = (d in full_days) or (bool(song_off(d, x.song_key)) and (d not in cut200 or v <= cut200[d] * 1.0005))
        q = "repaired_kworb_merged_ids" if was_sus else ("ok_below_top200_cutoff" if below else "ok")
        setv(d, x.track_id, v, "weekly_total_minus_6_days", f"g03_weekly:{x.source}@{x.week}", q)
        stats["wk_solved"] += 1; n += 1
    return n


fails = []
pass_7day(validate=True); pass_total(validate=True)
say("kworb 7Day column = sum of the 7 dailies where all 7 are known:", stats["d7_exact"], "/", stats["d7_checked"],
    "| Total-difference = sum of dailies between two captures:", stats["tot_exact"], "/", stats["tot_checked"])
USE_TOTAL = stats["tot_checked"] > 0 and stats["tot_exact"] / max(1, stats["tot_checked"]) > 0.995
USE_D7 = stats["d7_checked"] > 0 and stats["d7_exact"] / max(1, stats["d7_checked"]) > 0.995
for it in range(6):
    fails = []
    n = (pass_7day() if USE_D7 else 0) + (pass_total() if USE_TOTAL else 0) + pass_weekly()
    say(f"  solve iteration {it}: new cells {n}")
    if n == 0:
        break
say("exact solves:", {k: v for k, v in stats.items() if "solved" in k or "off" in k or "fail" in k})
pd.DataFrame(fails).to_csv(os.path.join(TAB, "weekly_solve_rejected.csv"), index=False)

# suspect cells that could not be repaired keep the kworb value, flagged
for (d, t), v0 in repairs.items():
    if np.isnan(V.loc[d, t]):
        V.loc[d, t] = v0
        new_rows[(d, t)] = dict(streams=v0, flag="observed", method="observed", source=cell_info.loc[(d, t)].source,
                                quality="suspect_exceeds_better_rank_possibly_two_ids_added")

# ------------------------------------------------------------------ 4 approximate fill (weekly remainder)
n_apx = 0
A0 = V.a.copy()              # exact / observed values only: reference songs for the market day factor
USE_DAY_FACTOR = os.environ.get("G04_NO_DAY_FACTOR", "") == ""


def day_factor(gi, L, R, own_cols, trend):
    """median over reference songs (values known on L, gi and R) of actual(gi) / log-linear interpolation between L and R.
    Captures the day-of-week / holiday shape that a song's own interpolation misses. References with a similar L->R trend
    (within 25%) are preferred when at least 10 exist."""
    vl, vr, vm = A0[L], A0[R], A0[gi]
    ok = ~(np.isnan(vl) | np.isnan(vr) | np.isnan(vm))
    ok[own_cols] = False
    if ok.sum() < 10:
        return 1.0, int(ok.sum())
    lv, lr = np.log(vl[ok]), np.log(vr[ok])
    ratio = vm[ok] / np.exp(lv + (gi - L) / (R - L) * (lr - lv))
    sim = np.abs((lr - lv) - trend) <= np.log(1.25)
    if sim.sum() >= 10:
        return float(np.median(ratio[sim])), int(sim.sum())
    return float(np.median(ratio)), int(ok.sum())

apx_rows = []
for x in W.itertuples():
    if not (x.rank <= 50 or x.song_key in contender_keys):
        continue
    days, ids, M = week_series(x)
    if M is None or not len(ids):
        continue
    with np.errstate(all="ignore"):
        vals = np.nanmax(M, axis=1)
    miss = np.where(np.isnan(vals))[0]
    if len(miss) < 2 or len(miss) > 6:
        continue
    R = float(x.streams) - np.nansum(vals)
    if R <= 0:
        continue
    # shape: log-linear interpolation on the song's own series (14 days either side), flat extrapolation
    i0 = dix[days[0]]
    lo, hi = max(0, i0 - 14), min(len(DATES), i0 + 21)
    with np.errstate(all="ignore"):
        ser = np.nanmax(V[ids].values[lo:hi], axis=1)
    idx = np.arange(lo, hi)
    kn = ~np.isnan(ser)
    shape = np.exp(np.interp(i0 + miss, idx[kn], np.log(ser[kn]))) if kn.sum() >= 1 else np.ones(len(miss))
    caps = np.array([cut200.get(days[j], np.inf) if (days[j] in full_days) else np.inf for j in miss])
    nref = []
    if USE_DAY_FACTOR and kn.sum() >= 2:
        kidx = idx[kn]; own_cols = [V.ci[i] for i in ids]
        fac = np.ones(len(miss))
        for q, m in enumerate(miss):
            gi = i0 + m
            lft, rgt = kidx[kidx < gi], kidx[kidx > gi]
            if len(lft) and len(rgt):
                L, Rr = int(lft[-1]), int(rgt[0])
                fac[q], n_ = day_factor(gi, L, Rr, own_cols, np.log(ser[Rr - lo]) - np.log(ser[L - lo]))
                nref.append(n_)
        shape = shape * fac
    est = shape / shape.sum() * R
    # respect the Top-200 cut-off on days where the song is known to be off the chart
    for _ in range(5):
        over = est > caps
        if not over.any() or over.all():
            break
        excess = (est[over] - caps[over]).sum(); est[over] = caps[over]
        est[~over] += excess * shape[~over] / shape[~over].sum()
    for j, v in zip(miss, est):
        d = days[j]
        V.loc[d, x.track_id] = float(round(v))
        new_rows[(d, x.track_id)] = dict(streams=int(round(v)), flag="derived_approx", method="weekly_remainder_spread_by_interpolation" + ("_x_market_day_factor" if nref else ""),
                                         source=f"g03_weekly:{x.source}@{x.week}",
                                         quality=f"approx_{len(miss)}_days_share_exact_weekly_remainder" +
                                                 ("_day_below_top200" if song_off(d, x.song_key) else ""))
        n_apx += 1
    apx_rows.append(dict(week=x.week, weekly_rank=x.rank, track_id=x.track_id, title=x.title, n_missing_days=len(miss),
                         remainder=int(R), days="|".join(days[j] for j in miss)))
pd.DataFrame(apx_rows).to_csv(os.path.join(TAB, "approx_filled_song_weeks.csv"), index=False)
say("approximate cells written (weekly rank <= 50 or contender, 2-6 missing days):", n_apx, "in", len(apx_rows), "song-weeks")

# ------------------------------------------------------------------ assemble per-id table
base = cells[["date", "track_id", "streams", "rank", "flag", "method", "source", "n_sources", "n_values", "all_sources", "capture_ts"]].copy()
base["quality"] = np.where(base.n_values > 1, "sources_disagree_highest_priority_kept", "ok")
base = base.set_index(["date", "track_id"])
NR = pd.DataFrame([dict(date=d, track_id=t, **v) for (d, t), v in new_rows.items()],
                  columns=["date", "track_id", "streams", "flag", "method", "source", "quality"]).set_index(["date", "track_id"])
upd = NR[NR.index.isin(base.index)]
for k in ("streams", "flag", "method", "source", "quality"):
    base.loc[upd.index, k] = upd[k].values
add = NR[~NR.index.isin(base.index)].copy()
add["n_sources"] = 1; add["n_values"] = 1; add["all_sources"] = add.source; add["capture_ts"] = ""; add["rank"] = np.nan
base = pd.concat([base, add[base.columns]])
P = base.reset_index().rename(columns={"date": "stream_date", "rank": "official_rank", "n_values": "n_distinct_values"})
P["streams_kworb_published"] = [repairs.get((d, t), np.nan) if q == "repaired_kworb_merged_ids" else np.nan
                                for d, t, q in zip(P.stream_date, P.track_id, P.quality)]
P.loc[P.quality == "repaired_kworb_merged_ids", "flag"] = "derived_exact"
P["song_key"] = P.track_id.map(key_of)
P["title"] = P.track_id.map(SK.title); P["artist"] = P.track_id.map(SK.artist); P["featured"] = P.track_id.map(SK.featured)
P["week_end_thursday"] = pd.to_datetime(P.stream_date).map(week_thu).dt.strftime("%Y-%m-%d")
P["is_holdout_week"] = P.week_end_thursday > HOLDOUT_AFTER
P["is_pm_contender_song"] = P.song_key.isin(contender_keys)
P["streams"] = P.streams.astype("int64")
P["_fp"] = P.flag.map({"official": 0, "observed": 1, "derived_exact": 2, "derived_approx": 3}).fillna(9)
P = P.sort_values(["stream_date", "song_key", "streams", "_fp"], ascending=[True, True, False, True])
P["rk"] = P.groupby(["stream_date", "song_key"]).cumcount() + 1
P["is_song_primary"] = P.rk == 1
P["n_track_ids_song_day"] = P.groupby(["stream_date", "song_key"]).track_id.transform("size")
P = P.drop(columns=["rk", "_fp"]).sort_values(["stream_date", "streams"], ascending=[True, False])
P["rank_in_panel"] = P.groupby("stream_date").streams.rank(method="first", ascending=False).astype(int)
P["day_has_full_top200"] = P.stream_date.isin(full_days)
P["official_rank"] = P.official_rank.astype("Int64"); P["n_sources"] = P.n_sources.astype("Int64")
P["n_distinct_values"] = P.n_distinct_values.astype("Int64"); P["streams_kworb_published"] = P.streams_kworb_published.astype("Int64")
cols = ["stream_date", "week_end_thursday", "track_id", "song_key", "title", "artist", "featured", "streams", "official_rank",
        "rank_in_panel", "flag", "method", "source", "quality", "n_sources", "n_distinct_values", "all_sources",
        "streams_kworb_published", "is_song_primary", "n_track_ids_song_day", "is_pm_contender_song", "day_has_full_top200",
        "is_holdout_week", "capture_ts"]
P = P[cols].reset_index(drop=True)
P.to_parquet(os.path.join(OUT, "global_daily_patched.parquet"), index=False)
say("global_daily_patched.parquet rows", len(P), "| ids", P.track_id.nunique(), "| songs", P.song_key.nunique(),
    "| dates", P.stream_date.min(), "..", P.stream_date.max())
say("flags:", P.flag.value_counts().to_dict())
say("quality:", P.quality.value_counts().to_dict())
say("source family of kept value:", P.source.str.split(":").str[0].value_counts().to_dict())

# ------------------------------------------------------------------ 5 song-level view
# aliases (re-issue ids carrying the identical value) must not be summed: sum distinct values only
sg = P.groupby(["stream_date", "song_key"])
S1 = P[P.is_song_primary].drop(columns=["is_song_primary"]).rename(columns={"track_id": "primary_track_id"})
_sd = P.drop_duplicates(["stream_date", "song_key", "streams"]).groupby(["stream_date", "song_key"]).streams.sum()
S1 = S1.merge(_sd.rename("streams_sum_distinct_ids").reset_index(), on=["stream_date", "song_key"])
S1 = S1.merge(sg.track_id.agg("|".join).rename("track_ids_day").reset_index(), on=["stream_date", "song_key"])
# explicit rows for missing contender days inside their tracking weeks
ev["thu"] = ev.tracking_week_thu.astype(str).str[:10]
need = []
for e in ev.itertuples():
    mk = m2s[m2s.event_id == e.event_id]
    thu = pd.Timestamp(e.thu)
    for k in mk.song_key.dropna().unique():
        for j in range(6, -1, -1):
            need.append(((thu - pd.Timedelta(days=j)).strftime("%Y-%m-%d"), k))
need = pd.DataFrame(sorted(set(need)), columns=["stream_date", "song_key"])
have = set(zip(S1.stream_date, S1.song_key))
miss = need[[(d, k) not in have for d, k in zip(need.stream_date, need.song_key)]].copy()
miss["not_yet_published"] = miss.stream_date > LAST
miss["off_chart_basis"] = [song_off(d, k) for d, k in zip(miss.stream_date, miss.song_key)]
miss["known_off_chart"] = miss.off_chart_basis != ""
miss["upper_bound_streams"] = [cut200.get(d) if oc else np.nan for d, oc in zip(miss.stream_date, miss.known_off_chart)]
xk = xw[xw.role == "named_version"].drop_duplicates("song_key").set_index("song_key")
miss["primary_track_id"] = miss.song_key.map(xk.track_id)
miss["title"] = miss.song_key.map(xk.spotify_title); miss["artist"] = miss.song_key.map(xk.spotify_artist)
miss["flag"] = "missing"
miss["method"] = np.where(miss.not_yet_published, "not_yet_published", np.where(miss.known_off_chart, "outside_daily_top200", "no_source"))
miss["quality"] = np.where(miss.not_yet_published, "future_day", np.where(miss.known_off_chart, "below_top200_cutoff_see_upper_bound", "unknown"))
miss["source"] = "none"
miss["week_end_thursday"] = pd.to_datetime(miss.stream_date).map(week_thu).dt.strftime("%Y-%m-%d")
miss["is_holdout_week"] = miss.week_end_thursday > HOLDOUT_AFTER
miss["is_pm_contender_song"] = True
miss["day_has_full_top200"] = miss.stream_date.isin(full_days)
S1["upper_bound_streams"] = np.nan; S1["known_off_chart"] = False; S1["not_yet_published"] = False; S1["off_chart_basis"] = ""
SV = pd.concat([S1, miss], ignore_index=True)
SV["streams"] = SV.streams.astype("Int64"); SV["upper_bound_streams"] = SV.upper_bound_streams.astype("Int64")
SV["streams_sum_distinct_ids"] = SV.streams_sum_distinct_ids.astype("Int64")
SV = SV.sort_values(["stream_date", "streams"], ascending=[True, False], na_position="last").reset_index(drop=True)
scols = ["stream_date", "week_end_thursday", "song_key", "title", "artist", "featured", "primary_track_id", "streams",
         "official_rank", "flag", "method", "source", "quality", "n_track_ids_song_day", "track_ids_day", "streams_sum_distinct_ids",
         "streams_kworb_published", "upper_bound_streams", "known_off_chart", "off_chart_basis", "not_yet_published", "is_pm_contender_song",
         "day_has_full_top200", "is_holdout_week"]
SV = SV[scols]
SV.to_parquet(os.path.join(OUT, "global_daily_song.parquet"), index=False)
say("global_daily_song.parquet rows", len(SV), "| flags:", SV.flag.value_counts().to_dict())

# ------------------------------------------------------------------ 6 contender completeness
sv = SV.set_index(["stream_date", "song_key"])
wk = W.sort_values("rank").drop_duplicates(["week", "song_key"]).set_index(["week", "song_key"])
rows = []
for e in ev.sort_values(["title_date", "rank"]).itertuples():
    thu = pd.Timestamp(e.thu)
    days = [(thu - pd.Timedelta(days=j)).strftime("%Y-%m-%d") for j in range(6, -1, -1)]
    void = not str(e.status).startswith(("resolved", "open"))
    for mk in m2s[m2s.event_id == e.event_id].itertuples():
        k = mk.song_key
        fl, vals, md = [], [], []
        for d in days:
            if isinstance(k, str) and (d, k) in sv.index:
                r_ = sv.loc[(d, k)]
                f = r_.flag
                if f == "missing":
                    f = "not_yet_published" if r_.not_yet_published else ("missing_off_chart" if r_.known_off_chart else "missing_unknown")
                fl.append(f); vals.append(r_.streams if pd.notna(r_.streams) else np.nan)
            else:
                fl.append("not_yet_published" if d > LAST else "missing_unknown"); vals.append(np.nan)
        c = pd.Series(fl).value_counts().to_dict()
        wrow = wk.loc[(e.thu, k)] if (isinstance(k, str) and (e.thu, k) in wk.index) else None
        n_have = sum(c.get(x, 0) for x in ("official", "observed", "derived_exact", "derived_approx"))
        ssum = float(np.nansum(vals)) if n_have else np.nan
        n_due = 7 - c.get("not_yet_published", 0)
        rows.append(dict(
            event_id=e.event_id, market_rank=e.rank, event_title=e.event_title, title_date=str(e.title_date)[:10],
            tracking_week_fri=days[0], tracking_week_thu=days[-1], event_status=e.status, is_void_event=void,
            is_holdout=bool(e.is_holdout), market_id=mk.market_id, label=mk.label, song_key=k,
            spotify_track_ids=mk.spotify_track_ids, n_days_due=n_due,
            n_official=c.get("official", 0), n_observed=c.get("observed", 0), n_derived_exact=c.get("derived_exact", 0), n_derived_approx=c.get("derived_approx", 0),
            n_derived_approx_below_top200=sum(1 for d in days if isinstance(k, str) and (d, k) in sv.index
                                              and str(sv.loc[(d, k)].quality).endswith("_day_below_top200")),
            n_missing_off_chart=c.get("missing_off_chart", 0), n_missing_unknown=c.get("missing_unknown", 0),
            n_not_yet_published=c.get("not_yet_published", 0),
            n_present=n_have, complete=(n_have == n_due),
            complete_exact=(c.get("official", 0) + c.get("observed", 0) + c.get("derived_exact", 0) == n_due),
            missing_dates="|".join(d for d, f in zip(days, fl) if f.startswith("missing")),
            day_flags="|".join(("a" if (f == "derived_approx" and str(sv.loc[(d, k)].quality).endswith("_day_below_top200")) else
                                {"official": "S", "observed": "O", "derived_exact": "E", "derived_approx": "A", "missing_off_chart": "x",
                                 "missing_unknown": "?", "not_yet_published": "-"}[f]) for f, d in zip(fl, days)),
            sum_daily_present=ssum,
            weekly_chart_rank=(int(wrow["rank"]) if wrow is not None and pd.notna(wrow["rank"]) else np.nan),
            weekly_chart_streams=(int(wrow.streams) if wrow is not None else np.nan),
            in_weekly_top200=wrow is not None,
            source="spotify/global_daily_song.parquet + spotify/weekly_top200_global.parquet",
        ))
CT = pd.DataFrame(rows)
CT["sum_minus_weekly"] = np.where(CT.complete & CT.in_weekly_top200, CT.sum_daily_present - CT.weekly_chart_streams, np.nan)
CT["quality"] = np.where(CT.is_void_event, "void_event",
                 np.where(CT.complete_exact, "complete_exact",
                 np.where(CT.complete & (CT.n_derived_approx == CT.n_derived_approx_below_top200), "complete_approx_only_on_days_below_top200",
                 np.where(CT.complete, "complete_with_approx_days",
                 np.where((CT.n_missing_unknown == 0) & ~CT.in_weekly_top200, "incomplete_song_outside_weekly_top200",
                 np.where(CT.n_missing_unknown == 0, "incomplete_off_chart_days_only", "incomplete_unknown_days"))))))
CT.to_csv(os.path.join(OUT, "global_contender_completeness.csv"), index=False)
nv = CT[~CT.is_void_event]
say("\nCONTENDER COMPLETENESS (spotify_global): events", CT.event_id.nunique(), "| non-void events", nv.event_id.nunique(),
    "| contender-weeks", len(CT), "| non-void", len(nv))
say("non-void contender-weeks by quality:", nv.quality.value_counts().to_dict())
say("non-void, by holdout:", nv.groupby("is_holdout").quality.value_counts().unstack(fill_value=0).to_string())
say("cells (non-void, due days):", {k: int(nv[k].sum()) for k in ["n_days_due", "n_official", "n_observed", "n_derived_exact", "n_derived_approx",
                                                                   "n_derived_approx_below_top200", "n_missing_off_chart", "n_missing_unknown"]})
evq = nv.groupby("event_id").agg(n=("complete", "size"), n_complete=("complete", "sum"), n_exact=("complete_exact", "sum"),
                                 n_unknown=("n_missing_unknown", lambda s: int((s > 0).sum())))
say("non-void events with every contender complete:", int((evq.n == evq.n_complete).sum()), "/", len(evq),
    "| complete with exact cells only:", int((evq.n == evq.n_exact).sum()), "| events with a contender that has unknown days:", int((evq.n_unknown > 0).sum()))
inc = nv[~nv.complete]
inc.to_csv(os.path.join(TAB, "contender_weeks_incomplete.csv"), index=False)
say("incomplete contender-weeks:", len(inc), "| of which song is in that week's weekly top 200:", int(inc.in_weekly_top200.sum()),
    "| with weekly rank <= 10:", int((inc.weekly_chart_rank <= 10).sum()))
if len(inc):
    say(inc[["title_date", "market_rank", "label", "day_flags", "weekly_chart_rank", "quality"]].to_string())

# ------------------------------------------------------------------ 7 weekly reconstruction check, before / after
team = pd.read_csv(os.path.join(REPO, "YoutubeSpotify-data", "spotify_daily.csv"))
g02 = pd.read_parquet(os.path.join(OUT0, "daily_recent_global_us.parquet"))
g02 = g02[g02.region == "Global"].assign(date=lambda x: x.stream_date.astype(str).str[:10])
B = pd.concat([team[["date", "track_id", "streams"]], g02[["date", "track_id", "streams"]]]).drop_duplicates(["date", "track_id"])
VB = Mat(B.pivot(index="date", columns="track_id", values="streams").reindex(index=DATES).astype("float64"))
PF = dict(zip(zip(P.stream_date, P.track_id), P.flag))


def recon(Vx, label):
    out = []
    dix_r = {d: i for i, d in enumerate(Vx.index)}
    for x in W[(W.week >= "2025-10-09") & (W.week <= LAST)].itertuples():
        thu = pd.Timestamp(x.week)
        days = [(thu - pd.Timedelta(days=k)).strftime("%Y-%m-%d") for k in range(6, -1, -1)]
        ids = [x.track_id] + [a for a in str(x.alias_track_ids or "").split(",") if len(a) == 22]
        if x.n_rows_song_week == 1:
            ids = list(dict.fromkeys(ids + ids_of.get(x.song_key, [])))
        ids = [i for i in ids if i in Vx.columns]
        if not ids:
            out.append(dict(week=x.week, rank=x.rank, track_id=x.track_id, title=x.title, weekly=int(x.streams), n_days=0, sum7=np.nan)); continue
        if days[0] not in dix_r or days[-1] not in dix_r:
            continue
        i0 = dix_r[days[0]]
        M = Vx[ids].values[i0:i0 + 7]
        with np.errstate(all="ignore"):
            vals = np.nanmax(M, axis=1)
        nd = int((~np.isnan(vals)).sum())
        rec = dict(week=x.week, rank=x.rank, track_id=x.track_id, title=x.title, weekly=int(x.streams), n_days=nd,
                   sum7=float(np.nansum(vals)) if nd == 7 else np.nan)
        if label == "after":
            fl = []
            for j, d in enumerate(days):
                best = None
                for ii, i in enumerate(ids):
                    if (d, i) in PF and M[j, ii] == vals[j]:
                        best = PF[(d, i)]; break
                fl.append(best)
            rec["n_official"] = sum(f == "official" for f in fl)
            rec["n_observed"] = sum(f == "observed" for f in fl)
            rec["n_derived_exact"] = sum(f == "derived_exact" for f in fl)
            rec["n_derived_approx"] = sum(f == "derived_approx" for f in fl)
        out.append(rec)
    R = pd.DataFrame(out)
    R["diff"] = R.sum7 - R.weekly; R["rel"] = R["diff"] / R.weekly
    R["is_holdout_week"] = R.week > HOLDOUT_AFTER
    return R


RB, RA = recon(VB, "before"), recon(V, "after")
RA.to_csv(os.path.join(TAB, "weekly_recon_after_repair.csv"), index=False)
RB.to_csv(os.path.join(TAB, "weekly_recon_before_repair.csv"), index=False)


def summ(R, name):
    res = []
    for lab, sel in (("#1", R["rank"] == 1), ("#2", R["rank"] == 2), ("top 10", R["rank"] <= 10), ("top 50", R["rank"] <= 50), ("top 200", R["rank"] <= 200)):
        g = R[sel]; c7 = g[g.n_days == 7]
        res.append(dict(panel=name, ranks=lab, song_weeks=len(g), with_7_days=len(c7), exact=int((c7["diff"].abs() < 0.5).sum()),
                        within_0_01pct=int((c7.rel.abs() <= 1e-4).sum()), within_1pct=int((c7.rel.abs() <= 1e-2).sum()),
                        max_abs_rel=float(c7.rel.abs().max()) if len(c7) else np.nan))
    return pd.DataFrame(res)


n_weeks = RA.week.nunique()
SM = pd.concat([summ(RB, "before (team csv + G02)"), summ(RA, "after (patched)")])
SM.to_csv(os.path.join(TAB, "weekly_recon_summary.csv"), index=False)
say(f"\nWEEKLY RECONSTRUCTION CHECK, {n_weeks} chart weeks {RA.week.min()} .. {RA.week.max()} (sum of 7 dailies vs weekly chart streams)")
say(SM.to_string(index=False))
# rows built only from observed/derived_exact cells that still disagree
obs_only = RA[(RA.n_days == 7) & (RA.get("n_derived_approx", 0) == 0)]
# weekly-solved cells make their own week exact by construction: report the independent subset too
ind = RA[(RA.n_days == 7) & (RA.n_observed + RA.n_official == 7)]
say("independent subset (all 7 days official or observed, no solved cell):", len(ind), "song-weeks | exact", int((ind["diff"].abs() < 0.5).sum()),
    "| within 0.01%", int((ind.rel.abs() <= 1e-4).sum()), "| within 1%", int((ind.rel.abs() <= 1e-2).sum()))
bad = RA[(RA.n_days == 7) & (RA.rel.abs() > 1e-4)].sort_values("rel", key=abs, ascending=False)
bad.to_csv(os.path.join(TAB, "weekly_recon_mismatches_after.csv"), index=False)
say("song-weeks with 7 days and |rel diff| > 0.01% after repair:", len(bad), "| in top 10:", int((bad["rank"] <= 10).sum()))
say(bad.head(25).to_string())
# winner reconstruction: does the largest 7-day sum among weekly rows with 7 days equal the chart #1 / #2 ?
def winners(R):
    ok1 = ok2 = n = 0
    for wk_, g in R.groupby("week"):
        g = g[g.n_days == 7].sort_values("sum7", ascending=False)
        t1 = R[(R.week == wk_) & (R["rank"] == 1)].track_id.iloc[0]; t2 = R[(R.week == wk_) & (R["rank"] == 2)].track_id.iloc[0]
        n += 1
        ok1 += int(len(g) > 0 and g.track_id.iloc[0] == t1); ok2 += int(len(g) > 1 and g.track_id.iloc[1] == t2)
    return n, ok1, ok2
for nm, R in (("before", RB), ("after", RA)):
    n, a, b = winners(R)
    say(f"weekly #1 / #2 reproduced from complete 7-day sums, {nm}: #1 {a}/{n}, #2 {b}/{n}")
r1 = RA[RA["rank"] <= 2].sort_values(["week", "rank"])
r1.to_csv(os.path.join(TAB, "weekly_recon_top2_after.csv"), index=False)

# Christmas week detail
lc = P[(P.song_key == "lastchristmas|wham") & (P.stream_date >= "2025-12-19") & (P.stream_date <= "2025-12-25")]
say("\nLast Christmas (Wham!), week ending 2025-12-25:")
say(lc[["stream_date", "track_id", "title", "streams", "official_rank", "flag", "method", "source", "quality", "streams_kworb_published"]].to_string())
x = RA[(RA.week == "2025-12-25") & (RA["rank"] <= 2)]
say(x.to_string())
json.dump(dict(log=LOG), open(os.path.join(TAB, "g04_build_log.json"), "w"), indent=1)
open(os.path.join(OUT0, "logs", "g04_d_build%s.log" % ("_" + VARIANT if VARIANT else "")), "w", encoding="utf-8").write("\n".join(LOG))

# ------------------------------------------------------------------ 8 (validation variant only) song-level off-chart rule vs official
if VARIANT == "noofficial" and os.path.exists(os.path.join(OUT0, "global_daily_patched.parquet")):
    PM = pd.read_parquet(os.path.join(OUT0, "global_daily_patched.parquet"), columns=["stream_date", "song_key", "track_id", "flag"])
    PM = PM[PM.flag == "official"]
    odays_ = set(PM.stream_date)
    on_key = set(zip(PM.stream_date, PM.song_key)); on_id = set(zip(PM.stream_date, PM.track_id))
    havev = set(zip(S1.stream_date, S1.song_key))
    chk = []
    seen = set()
    for (d, t) in offchart:
        if d not in odays_ or d not in dix:
            continue
        k = key_of.get(t)
        if k is None or (d, k) in seen or (d, k) in havev:
            continue
        seen.add((d, k))
        saved = d in full_days
        if saved:
            full_days.discard(d)          # test the track-page evidence alone, not the full-chart shortcut
        b = song_off(d, k)
        if saved:
            full_days.add(d)
        if b:
            chk.append(dict(stream_date=d, song_key=k, basis=b,
                            on_official=((d, k) in on_key) or any((d, i) in on_id for i in ids_of.get(k, []))))
    CH = pd.DataFrame(chk)
    CH.to_csv(os.path.join(TAB, "offchart_song_rule_check.csv"), index=False)
    if len(CH):
        say("\nsong-level off-chart rule (track-page evidence only) on official days, all songs without a value in this panel:",
            len(CH), "song-days | song actually on the official chart:", int(CH.on_official.sum()))
        say(CH.groupby("basis").agg(n=("on_official", "size"), wrong=("on_official", "sum")).to_string())
        open(os.path.join(OUT0, "logs", "g04_d_build_noofficial.log"), "w", encoding="utf-8").write("\n".join(LOG))
