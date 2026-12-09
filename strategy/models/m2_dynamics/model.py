"""m2_dynamics - song-dynamics probability model (hypothesis H4: decay curves predict crossovers).

Public entry point:  predict(event_ids, holdout_unlock=None, approx_policy="keep") -> DataFrame of grid rows with
p_model.  Every parameter is either fixed a priori (constants below) or estimated walk-forward from stream data of
weeks that ended before the event's tracking Friday AND not later than TRAIN_END (so a later call on holdout events
uses pools frozen on the training weeks; only the event's own features use newer data).

Per contender the model picks a regime and a projection engine for the part of the week that is not yet known:

  engine I   "wow"       incumbent / post-debut (week 2, weeks 3-4) / catalyst songs with 14 clean prior days:
                         remaining days = same weekdays of the previous week x recent week-over-week ratio, corrected
                         by a week-common factor, a regime shift, and a shrinkage slope on the ratio (analog weeks).
  engine II  "debut"     song that first charted inside this tracking week: run-rate x empirical debut decay
                         multipliers of earlier debuts (same days-since-debut, same horizon; Friday debuts if Friday).
  engine III "seasonal"  holiday songs in Nov-Jan (and non-holiday songs in the Christmas / New Year weeks):
                         level x (days-to-Christmas curve + weekday effect) fitted on prior seasons only.
  engine IV  "runrate"   everything else with a recent value (re-entries, holes): last value x analog run-rate ratio.
  prior      "newrel"    listed song with no chart history before any in-week print: debut-week total relative to
                         last week's #1, from weekly history 2023+ and earlier listed releases.
  "offchart"             listed song below the daily Top 200.

Weekly totals are simulated jointly (week-common factors shared), ranked, and turned into P(#1) and P(#2) for
every listed song; unlisted songs, a late chart and a model-error floor go to "Other".
"""
from __future__ import annotations

import re
import sys
import unicodedata
from pathlib import Path

import warnings

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore", message="Mean of empty slice")

ROOT = Path(__file__).resolve().parents[2]          # .../strategy
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backtest import data, pit, grid as grid_mod   # noqa: E402

MODEL_NAME = "m2_dynamics"
KEYS = ["event_id", "market_id", "feed", "days_known"]

# ----------------------------------------------------------------------------------------------------------
# constants fixed a priori (never tuned on the backtest)
# ----------------------------------------------------------------------------------------------------------
TRAIN_END = pd.Timestamp("2026-11-12")      # last training tracking Thursday: pools / label-based rates stop here
N_SIMS = 20000
UNIVERSE_TOP = 25                           # unlisted songs simulated: top by recent daily streams
POOL_RANK_INC = 60                          # songs used for week-common factors
POOL_RANK_RES = 40                          # songs used for residual pools
SHRINK_BUCKET = 5.0                         # regime shift shrinkage n / (n + 5)
SHRINK_CAT = 10.0
MIN_RES = 30                                # minimum residual pool, else borrow incumbents x inflation
INFL = {"inc": 1.0, "wk34": 1.25, "wk2": 1.5}
INFL_RUNRATE_IMPUTED = 1.3                  # engine IV used because of a hole / re-entry
INFL_CAT = 1.25
TREND_MAX = 0.25                            # |log wow ratio - chart median| above this: wow baseline not used
P_MISMATCH, SD_MISMATCH = 0.03, 0.015       # weekly chart total != sum of dailies (audit: 1 of 51 weeks, 2.1%)
LATE_PRIOR = (0.5, 49.5)                    # Beta prior for a late chart ("Other" by rule), mean 1%
LAMBDA0, LAMBDA_PER_DAY = 0.004, 0.003      # model-error floor: 0.4% + 0.3% per unknown day, spread evenly
PRIOR_BLEND_N0 = 8.0
PHANTOM_THIN = 0.5                          # share of "best new entry" weeks assumed unlisted
SEAS_SIG_C_FLOOR, SEAS_SIG_I_FLOOR, SEAS_INFL = 0.04, 0.015, 1.5
HOLIDAY_SEASON = ((11, 1), (1, 8))          # holiday songs use the seasonal engine in this window (tracking Friday)
XMAS_WINDOW = ((12, 17), (1, 8))            # non-holiday songs: seasonal engine; weeks excluded from analog pools
CAT_TYPES = {"album_release_friday", "album_release_other_day", "album_release_itunes_only", "deluxe_edition_drop",
             "remix_or_alt_version_drop", "live_album_release", "soundtrack_release", "film_series_release",
             "super_bowl_halftime", "artist_death", "single_promotion"}
KNOTS_H = np.array([-55, -48, -41, -34, -29, -26, -25, -24, -23, -21, -17, -13, -9, -6, -4, -3, -2, -1, 0, 1, 2, 3,
                    4, 6, 8, 12, 18], float)
KNOTS_N = np.array([-22, -14, -9, -6, -4, -3, -2, -1, 0, 1, 2, 3, 5, 6, 7, 8, 10, 14, 18], float)

# ----------------------------------------------------------------------------------------------------------
# holiday list (copied from scripts/gapfill/g12_holiday_list.py: curated perennial holiday songs)
# ----------------------------------------------------------------------------------------------------------
_HOL_PREFIX = ["alliwantforchristmasisyou", "lastchristmas", "rockinaroundthechristmastree", "jinglebellrock",
               "santatellme", "underneaththetree", "itsbeginningtolookalotlikechristmas", "ahollyjollychristmas",
               "hollyjollychristmas", "itsthemostwonderfultimeoftheyear", "feliznavidad", "letitsnow",
               "thechristmassong", "sleighride", "runrudolphrun", "christmasbabypleasecomehome", "whitechristmas",
               "bluechristmas", "happyholiday", "santababy", "jinglebells", "herecomessantaclaus",
               "rudolphtherednosedreindeer", "theresnoplacelikehomefortheholidays", "homefortheholidays",
               "christmastimeishere", "pleasecomehomeforchristmas", "littlesaintnick", "wonderfulchristmastime",
               "likeitschristmas", "santaclausiscomintotown", "santaclausiscomingtotown", "youreameanonemrgrinch",
               "thischristmas", "happyxmas", "haveyourselfamerrylittlechristmas", "deckthehalls",
               "drivinghomeforchristmas", "dotheyknowitschristmas", "fairytaleofnewyork", "merrychristmaseveryone",
               "stepintochristmas", "christmastreefarm", "winterwonderland", "babyitscoldoutside", "linusandlucy",
               "melekalikimaka", "isawmommykissingsantaclaus", "youmakeitfeellikechristmas", "cozylittlechristmas",
               "christmaslights", "iwishitcouldbechristmaseveryday"]
_HOL_EXACT = [("snowman", "sia"), ("mistletoe", "bieber"), ("merrychristmas", "sheeran")]


def _asc(x) -> str:
    x = unicodedata.normalize("NFKD", str(x))
    return "".join(c for c in x if not unicodedata.combining(c)).lower()


def _nk(x) -> str:
    return re.sub(r"[^a-z0-9]", "", _asc(x))


def is_holiday(title, artist="") -> bool:
    k = _nk(re.sub(r"\s+-\s+.*$", "", _asc(title)))
    a = _nk(artist)
    if any(k.startswith(p) for p in _HOL_PREFIX):
        return True
    return any(k == e and art in a for e, art in _HOL_EXACT)


def _in_window(day: pd.Timestamp, win) -> bool:
    (m0, d0), (m1, d1) = win
    md = (day.month, day.day)
    return md >= (m0, d0) or md <= (m1, d1)


def _season(day: pd.Timestamp) -> int:
    return day.year if day.month >= 7 else day.year - 1


# ----------------------------------------------------------------------------------------------------------
# calendar (catalysts, releases).  Point-in-time rule: a row is usable from min(first_listed_snapshot, date).
# ----------------------------------------------------------------------------------------------------------
_CAL = {}


def _calendar():
    if _CAL:
        return _CAL
    cal = ROOT / "data_ext" / "calendar"
    c = pd.read_csv(cal / "catalysts.csv")
    c = c[c["type"].isin(CAT_TYPES) & c["artists_affected"].notna()].copy()
    c["date"] = pd.to_datetime(c["date"])
    snap = pd.to_datetime(c["first_listed_snapshot"], errors="coerce")
    c["known_from"] = np.where(snap.notna() & (snap < c["date"]), snap, c["date"])
    c["known_from"] = pd.to_datetime(c["known_from"])
    rows = []
    for r in c.itertuples(index=False):
        for a in re.split(r"[;,/&]| and | feat\.? ", str(r.artists_affected)):
            a = _nk(a)
            if len(a) >= 2:
                rows.append((a, r.date, r.known_from))
    _CAL["cat"] = pd.DataFrame(rows, columns=["artist", "date", "known_from"]).drop_duplicates()
    rel = pd.read_csv(cal / "releases.csv")
    _CAL["catalog_keys"] = set(rel.loc[rel["is_catalog"].astype(bool), "key"]) | \
        set(rel.loc[rel["is_catalog"].astype(bool), "canonical_key"])
    return _CAL


def _cat_flags(artists_norm: np.ndarray, fri: pd.Timestamp, asof: pd.Timestamp | None):
    """(cat_now, cat_prev) per song: the artist has a catalyst dated in [F-1, F+6] / [F-8, F-2].
    asof None = historical week (everything that happened is known); else only rows knowable at asof."""
    c = _calendar()["cat"]
    if asof is not None:
        c = c[c["known_from"] <= asof.normalize()]
    now = set(c.loc[(c["date"] >= fri - pd.Timedelta(days=1)) & (c["date"] <= fri + pd.Timedelta(days=6)), "artist"])
    prev = set(c.loc[(c["date"] >= fri - pd.Timedelta(days=8)) & (c["date"] <= fri - pd.Timedelta(days=2)), "artist"])
    return np.array([a in now for a in artists_norm]), np.array([a in prev for a in artists_norm])


# ----------------------------------------------------------------------------------------------------------
# history matrix (through pit.daily_history only)
# ----------------------------------------------------------------------------------------------------------
class Hist:
    def __init__(self, event_id, feed, holdout_unlock, approx_policy):
        ev = data.get_event(event_id, holdout_unlock=holdout_unlock)
        self.ev = ev
        self.fri = pd.Timestamp(ev["tracking_week_fri"]).normalize()
        self.t0 = self.fri + pd.Timedelta(days=1, hours=12)
        h = pit.daily_history(self.t0, feed, event=event_id, holdout_unlock=holdout_unlock,
                              approx_policy=approx_policy)
        h = h[h["streams"].notna()]
        meta = h.drop_duplicates("song_key", keep="last").set_index("song_key")[["title", "artist"]]
        p = h.pivot_table(index="song_key", columns="stream_date", values="streams", aggfunc="max")
        dates = pd.date_range(p.columns.min(), self.fri - pd.Timedelta(days=1), freq="D")
        p = p.reindex(columns=dates)
        self.dates = dates
        self.keys = list(p.index)
        self.kidx = {k: i for i, k in enumerate(self.keys)}
        self.M = p.to_numpy(float)
        self.title = meta["title"].reindex(self.keys).fillna("").to_numpy()
        self.artist = meta["artist"].reindex(self.keys).fillna("").to_numpy()
        self.artist_n = np.array([_nk(a) for a in self.artist])
        self.hol = np.array([is_holiday(t, a) for t, a in zip(self.title, self.artist)])
        fin = np.isfinite(self.M)
        self.first = np.where(fin.any(1), fin.argmax(1), 10 ** 6)
        self.didx = {d: i for i, d in enumerate(dates)}
        full = h.groupby("stream_date")["day_has_full_top200"].max()
        self.full = full.reindex(dates).fillna(False).to_numpy(bool)
        self.daymin = np.nanmin(np.where(fin, self.M, np.nan), axis=0) if len(self.keys) else np.array([])
        self.nrows = fin.sum(0)


def _wow_feats(block: np.ndarray, k: int):
    """block: songs x 21 (cols 0..13 = F-14..F-1, 14..20 = Fri..Thu). Features knowable with k in-week days.
    Returns base (last known day), g (log recent week-over-week ratio), B (wow baseline for days k..6)."""
    last = block[:, 14 + k - 3: 14 + k]
    ctr = block[:, 7 + k - 3: 7 + k]
    ok = np.isfinite(last) & np.isfinite(ctr)
    num = np.where(ok, last, 0).sum(1)
    den = np.where(ok, ctr, 0).sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        r = np.where(ok[:, -1] & (den > 0), num / den, np.nan)
        prevrem = block[:, 7 + k: 14].sum(1)
        known_ok = np.isfinite(block[:, 14: 14 + k]).all(1) if k > 0 else np.ones(len(block), bool)
        B = np.where(known_ok, r * prevrem, np.nan)
        g = np.log(r)
    base = block[:, 14 + k - 1]
    return base, g, B


_POOL_CACHE: dict = {}


def _pool_week(H: Hist, f: int, feed: str, approx_policy: str) -> pd.DataFrame:
    """Analog records of the tracking week whose Friday is column f of H.M (all 21 days inside the matrix)."""
    fri = H.dates[f]
    key = (feed, approx_policy, fri)
    if key in _POOL_CACHE:
        return _POOL_CACHE[key]
    block = H.M[:, f - 14: f + 7]
    age = f - H.first
    censored = H.first < 7
    bucket = np.where((age >= 1) & (age <= 7) & ~censored, "wk2",
                      np.where((age >= 8) & (age <= 21) & ~censored, "wk34", np.where(age <= 0, "debut", "inc")))
    cat_now, cat_prev = _cat_flags(H.artist_n, fri, None)
    out = []
    for k in range(7):
        kb = block.copy()
        kb[:, 14 + k:] = np.nan
        base, g, B = _wow_feats(kb, k)
        R = block[:, 14 + k:].sum(1)
        with np.errstate(divide="ignore", invalid="ignore"):
            y_w = np.log(R / B)
            y_rr = np.log(R / ((7 - k) * base))
        rank = pd.Series(base).rank(ascending=False, method="min").to_numpy()
        keep = np.isfinite(y_rr) & (bucket != "debut") & ~H.hol & (rank <= POOL_RANK_INC)
        idx = np.where(keep)[0]
        out.append(pd.DataFrame({"week": fri, "k": k, "song": [H.keys[i] for i in idx], "y_w": y_w[idx], "g": g[idx],
                                 "y_rr": y_rr[idx], "bucket": bucket[idx], "rank": rank[idx],
                                 "cat_now": cat_now[idx], "cat_prev": cat_prev[idx]}))
    df = pd.concat(out, ignore_index=True)
    _POOL_CACHE[key] = df
    return df


def _pool(H: Hist, feed: str, approx_policy: str) -> pd.DataFrame:
    last_day = min(H.dates[-1], TRAIN_END)
    out = []
    for f in range(14, len(H.dates) - 6):
        fri = H.dates[f]
        if fri.dayofweek != 4 or fri + pd.Timedelta(days=6) > last_day or _in_window(fri, XMAS_WINDOW):
            continue
        out.append(_pool_week(H, f, feed, approx_policy))
    return pd.concat(out, ignore_index=True) if out else pd.DataFrame(
        columns=["week", "k", "song", "y_w", "g", "y_rr", "bucket", "rank", "cat_now", "cat_prev"])


def _wins(x, lo=1, hi=99):
    a, b = np.nanpercentile(x, [lo, hi])
    return np.clip(x, a, b)


def _fit_k(pk: pd.DataFrame) -> dict:
    """Walk-forward fit for one k from the analog pool (rows of that k)."""
    fit = {"ok": False}
    if pk.empty:
        return fit
    inc = pk[pk["bucket"] == "inc"]
    wk = inc.groupby("week").agg(n=("y_rr", "size"), c_rr=("y_rr", "median"))
    iw = inc[np.isfinite(inc["y_w"]) & np.isfinite(inc["g"])]
    wk2 = iw.groupby("week").agg(nw=("y_w", "size"), c_w=("y_w", "median"), gmed=("g", "median"))
    wk = wk.join(wk2, how="inner")
    wk = wk[(wk["n"] >= 10) & (wk["nw"] >= 10)]
    if len(wk) < 3:
        return fit
    x = pk[pk["week"].isin(wk.index) & (pk["rank"] <= POOL_RANK_RES)].copy()
    x["e_rr"] = x["y_rr"] - x["week"].map(wk["c_rr"])
    x["e_w"] = x["y_w"] - x["week"].map(wk["c_w"])
    x["ge"] = x["g"] - x["week"].map(wk["gmed"])
    x.loc[x["ge"].abs() > TREND_MAX, ["e_w", "ge"]] = np.nan        # trending songs use the run-rate engine
    xi = x[(x["bucket"] == "inc") & np.isfinite(x["e_w"]) & np.isfinite(x["ge"])]
    if len(xi) < MIN_RES:
        return fit
    ew, ge = _wins(xi["e_w"].to_numpy()), _wins(xi["ge"].to_numpy())
    b = float(np.cov(ew, ge)[0, 1] / max(np.var(ge), 1e-9))
    x["u"] = x["e_w"] - b * x["ge"]
    fit.update(ok=True, b=b, c_w=wk["c_w"].to_numpy(), c_rr=wk["c_rr"].to_numpy(), n_weeks=len(wk))
    for eng, col in (("w", "u"), ("rr", "e_rr")):
        xv = x[np.isfinite(x[col])]
        inc_v = xv.loc[xv["bucket"] == "inc", col].to_numpy()
        med_inc = float(np.median(inc_v))
        res_inc = inc_v - med_inc
        for bk in ("inc", "wk34", "wk2"):
            v = xv.loc[xv["bucket"] == bk, col].to_numpy()
            n = len(v)
            if bk == "inc":
                shift, res = med_inc, res_inc
            else:
                m = float(np.median(v)) if n else med_inc
                shift = med_inc + (m - med_inc) * n / (n + SHRINK_BUCKET)
                res = (v - m) if n >= MIN_RES else res_inc * INFL[bk]
            fit[f"{eng}_{bk}"] = (shift, res, n)
        for cf in ("cat_now", "cat_prev"):
            v = xv.loc[(xv["bucket"] == "inc") & xv[cf], col].to_numpy()
            n = len(v)
            fit[f"{eng}_{cf}"] = ((float(np.median(v)) - med_inc) * n / (n + SHRINK_CAT) if n else 0.0, n)
    return fit


# ----------------------------------------------------------------------------------------------------------
# debut analogs (engine II)
# ----------------------------------------------------------------------------------------------------------
def _debut_seqs(H: Hist):
    """First 14 days of every earlier chart debut (first panel day at daily rank <= 50, not holiday, not a known
    catalogue song, no panel value in the 28 days before), using days up to min(F-1, TRAIN_END)."""
    cat_keys = _calendar()["catalog_keys"]
    last = min(len(H.dates) - 1, int((min(H.dates[-1], TRAIN_END) - H.dates[0]).days))
    seqs, dows = [], []
    rk = pd.DataFrame(H.M).rank(ascending=False, method="min").to_numpy()
    for i, key in enumerate(H.keys):
        f = H.first[i]
        if f < 28 or f > last - 1 or H.hol[i] or key in cat_keys:
            continue
        if rk[i, f] > 50 or H.nrows[f - 1] < 150:
            continue
        s = np.full(14, np.nan)
        seg = H.M[i, f: min(f + 14, last + 1)]
        s[:len(seg)] = seg
        seqs.append(s)
        dows.append(H.dates[f].dayofweek)
    return (np.array(seqs) if seqs else np.empty((0, 14))), np.array(dows)


def _debut_vals(seqs, dows, m: int, n: int, friday: bool):
    """log(mean(streams of days m+1..m+n after debut) / streams of day m), day 1 = debut day."""
    if len(seqs) == 0 or m < 1 or m + n > 14 or n < 1:
        return np.array([])
    with np.errstate(divide="ignore", invalid="ignore"):
        v = np.log(seqs[:, m: m + n].sum(1) / (n * seqs[:, m - 1]))
    ok = np.isfinite(v)
    if friday and (ok & (dows == 4)).sum() >= 8:
        ok &= dows == 4
    return v[ok]


# ----------------------------------------------------------------------------------------------------------
# seasonal engine (III): prior seasons only
# ----------------------------------------------------------------------------------------------------------
def _hat(tau, knots):
    tau = np.clip(np.asarray(tau, float), knots[0], knots[-1])
    X = np.zeros((len(tau), len(knots)))
    j = np.clip(np.searchsorted(knots, tau, side="right") - 1, 0, len(knots) - 2)
    w = (tau - knots[j]) / (knots[j + 1] - knots[j])
    X[np.arange(len(tau)), j] = 1 - w
    X[np.arange(len(tau)), j + 1] += w
    return X


def _seasonal_fit(obs: pd.DataFrame, knots) -> dict | None:
    """obs: unit, season, date, streams.  log s = unit + f(days to 25 Dec) + weekday + eps."""
    if obs is None or len(obs) < 150 or obs["season"].nunique() < 1:
        return None
    o = obs.copy()
    o["tau"] = (o["date"] - pd.to_datetime(o["season"].astype(str) + "-12-25")).dt.days
    o = o[(o["tau"] >= knots[0]) & (o["tau"] <= knots[-1]) & (o["streams"] > 0)]
    if len(o) < 150:
        return None
    units = {u: i for i, u in enumerate(sorted(o["unit"].unique()))}
    ui = o["unit"].map(units).to_numpy()
    Xu = np.zeros((len(o), len(units)))
    Xu[np.arange(len(o)), ui] = 1
    Xf = _hat(o["tau"].to_numpy(), knots)
    dow = o["date"].dt.dayofweek.to_numpy()
    Xd = np.zeros((len(o), 7))
    Xd[np.arange(len(o)), dow] = 1
    X = np.hstack([Xu, Xf, Xd])
    y = np.log(o["streams"].to_numpy(float))
    # tiny ridge keeps unsupported knots near their neighbours' level (second-difference penalty on f)
    D = np.zeros((len(knots) - 2, X.shape[1]))
    for r in range(len(knots) - 2):
        D[r, len(units) + r: len(units) + r + 3] = [0.05, -0.10, 0.05]
    coef, *_ = np.linalg.lstsq(np.vstack([X, D]), np.concatenate([y, np.zeros(len(D))]), rcond=None)
    res = y - X @ coef
    o["res"] = res
    # projection-error scales: change of the residual between a base day and 1..7 days later (common = day mean
    # over units of a season, idiosyncratic = unit residual minus the day mean)
    day = o.groupby(["season", "date"])["res"].agg(["mean", "size"])
    day = day[day["size"] >= 3]["mean"]
    o["idio"] = o["res"] - pd.Series(list(zip(o["season"], o["date"])), index=o.index).map(day)
    dc, di = [], []
    for s_, ds in day.groupby(level=0):
        ser = ds.droplevel(0)
        for j in range(1, 8):
            sh = ser.reindex(ser.index + pd.Timedelta(days=j))
            dc.append(sh.to_numpy() - ser.to_numpy())
    oi = o.dropna(subset=["idio"]).set_index(["unit", "date"])["idio"]
    piv = oi.unstack("unit")
    piv = piv.reindex(pd.date_range(piv.index.min(), piv.index.max(), freq="D"))
    pv = piv.to_numpy()
    for j in range(1, 8):
        di.append((pv[j:] - pv[:-j]).ravel())
    dc = np.concatenate(dc) if dc else np.array([])
    di = np.concatenate(di) if di else np.array([])
    dc, di = dc[np.isfinite(dc)], di[np.isfinite(di)]
    rob = lambda v: float(1.4826 * np.median(np.abs(v - np.median(v))))     # robust scale (MAD)
    sig_c = rob(dc) if len(dc) > 20 else rob(res)
    sig_i = rob(di) if len(di) > 50 else rob(res)
    return {"knots": knots, "f": coef[len(units): len(units) + len(knots)], "w": coef[-7:], "sig_c": sig_c,
            "sig_i": sig_i, "n_obs": len(o), "n_units": len(units), "seasons": sorted(o["season"].unique().tolist())}


def _seas_val(fit: dict, dates, season: int):
    tau = np.array([(d - pd.Timestamp(year=season, month=12, day=25)).days for d in dates], float)
    f = _hat(tau, fit["knots"]) @ fit["f"]
    return f + fit["w"][[d.dayofweek for d in dates]]


def _seasonal_obs(H: Hist, feed: str):
    """Prior-season daily observations: holiday/ files (2023-24, 2024-25) through pit.holiday_history plus every
    season of the panel that is strictly earlier than the event's season (and not later than TRAIN_END)."""
    cur = _season(H.fri)
    hh = pit.holiday_history(H.t0, feed)
    hh = hh[hh["streams"].notna() & (hh["season"] < cur)]
    hh = hh.assign(unit=np.where(hh["holiday_flag"], hh["holiday_song"].astype(str), hh["track_id"].astype(str)))
    a = hh.groupby(["season", "holiday_flag", "unit", "stream_date"], as_index=False)["streams"].max()
    a = a.rename(columns={"stream_date": "date", "holiday_flag": "hol"})
    a["streams"] = a["streams"].astype(float)
    parts = [a]
    lastd = min(H.dates[-1], TRAIN_END)
    for s in range(2025, cur):
        d0, d1 = pd.Timestamp(year=s, month=11, day=1), min(pd.Timestamp(year=s + 1, month=1, day=12), lastd)
        if d0 not in H.didx or d1 < d0:
            continue
        i0, i1 = H.didx[d0], H.didx[d1]
        sub = pd.DataFrame(H.M[:, i0:i1 + 1], index=H.keys, columns=H.dates[i0:i1 + 1])
        sub = sub.stack().rename("streams").reset_index()
        sub.columns = ["unit", "date", "streams"]
        sub["hol"] = sub["unit"].map(dict(zip(H.keys, H.hol)))
        sub["season"] = s
        parts.append(sub)
    o = pd.concat(parts, ignore_index=True)
    out = {}
    for hol, knots, top, minobs in ((True, KNOTS_H, 15, 12), (False, KNOTS_N, 80, 15)):
        x = o[o["hol"] == hol].copy()
        tau = (x["date"] - pd.to_datetime(x["season"].astype(str) + "-12-25")).dt.days
        x = x[(tau >= knots[0]) & (tau <= knots[-1])]
        st = x.groupby(["season", "unit"])["streams"].agg(["size", "median"]).reset_index()
        st = st[st["size"] >= minobs]
        st["r"] = st.groupby("season")["median"].rank(ascending=False)
        st = st[st["r"] <= top]
        x = x.merge(st[["season", "unit"]], on=["season", "unit"])
        x["unit"] = x["season"].astype(str) + "|" + x["unit"].astype(str)
        out[hol] = _seasonal_fit(x, knots)
    return out


# ----------------------------------------------------------------------------------------------------------
# priors for songs with no chart history, and for unlisted debuts at days_known 0
# ----------------------------------------------------------------------------------------------------------
def _weekly_debut_classes(H: Hist, event_id, holdout_unlock):
    """From weekly charts 2023+ knowable before the week: (A) first-week entries at rank <= 30 and (B) the best
    first-week entry of each week, both as streams / previous week's #1 streams."""
    w1 = pit.long_history(H.t0)
    w2 = pit.weekly_history(H.t0, event=event_id, holdout_unlock=holdout_unlock)
    cols = ["week_end_thursday", "track_id", "rank", "streams"]
    w = pd.concat([w1[cols], w2[cols]], ignore_index=True).dropna(subset=["streams"])
    w = w[w["week_end_thursday"] <= TRAIN_END].drop_duplicates(["week_end_thursday", "track_id"])
    w["streams"] = w["streams"].astype(float)
    top = w.groupby("week_end_thursday")["streams"].max()
    first = w.groupby("track_id")["week_end_thursday"].transform("min")
    weeks = sorted(top.index)
    prev = {wk: top.get(wk - pd.Timedelta(days=7), np.nan) for wk in weeks}
    new = w[(w["week_end_thursday"] == first) & (w["week_end_thursday"] > weeks[0] + pd.Timedelta(days=56))].copy()
    new["ratio"] = new["streams"] / new["week_end_thursday"].map(prev)
    new = new[np.isfinite(new["ratio"])]
    A = new.loc[new["rank"].astype(float) <= 30, "ratio"].to_numpy()
    best = new.groupby("week_end_thursday")["ratio"].max()
    valid_weeks = [wk for wk in weeks if wk > weeks[0] + pd.Timedelta(days=56) and np.isfinite(prev[wk])]
    B = best.reindex(valid_weeks).fillna(0.02).to_numpy()
    return A, B


def _pm_debut_samples(H: Hist, event_id, holdout_unlock):
    """Walk-forward stream facts from earlier #1 events (resolved before this event's first decision time, week not
    after TRAIN_END): (a) listed songs with no chart history: week total / previous #1; (b) best unlisted in-week
    debut: week total / previous #1.  Also the late-chart count for the "Other" rate."""
    lab = data.load_outcomes(holdout_unlock=holdout_unlock)
    ev = data.load_events(include_holdout=holdout_unlock is not None, holdout_unlock=holdout_unlock)
    ev = ev[(ev["rank"] == 1) & (ev["resolution_time_utc"] < H.t0) & (ev["tracking_week_thu"] <= TRAIN_END)]
    mk = data.load_markets(include_holdout=holdout_unlock is not None, holdout_unlock=holdout_unlock)
    listed_new, best_unlisted = [], []
    for e in ev.itertuples(index=False):
        fri = pd.Timestamp(e.tracking_week_fri)
        if fri not in H.didx or H.didx[fri] < 28 or H.didx[fri] + 6 >= len(H.dates):
            continue
        f = H.didx[fri]
        prev1 = np.nanmax(H.M[:, f - 7: f].sum(1)) if np.isfinite(H.M[:, f - 7: f].sum(1)).any() else np.nan
        if not np.isfinite(prev1):
            continue
        t0 = fri + pd.Timedelta(days=1, hours=12)
        m = mk[(mk["event_id"] == e.event_id) & (mk["tradable_from_utc"] <= t0)]
        listed = set(m["song_key"].dropna())
        tot = np.nansum(H.M[:, f: f + 7], axis=1)
        no_hist = ~np.isfinite(H.M[:, f - 28: f]).any(1)
        for sk in sorted(listed):       # sorted: a set of str iterates in PYTHONHASHSEED order (review finding)
            i = H.kidx.get(sk)
            if i is None:
                listed_new.append(0.05)
            elif no_hist[i] and H.first[i] >= f:
                listed_new.append(max(tot[i] / prev1, 0.05))
        cand = [tot[i] / prev1 for i in range(len(H.keys))
                if no_hist[i] and f <= H.first[i] <= f + 6 and H.keys[i] not in listed and not H.hol[i]]
        best_unlisted.append(max(cand) if cand else 0.02)
    n_late = int(ev["late_chart_flag"].fillna(False).astype(bool).sum())
    del lab
    return np.array(listed_new), np.array(best_unlisted), n_late, len(ev)


def _blend_draw(rng, emp, prior, size, n0=PRIOR_BLEND_N0, thin_prior=1.0):
    emp, prior = np.asarray(emp, float), np.asarray(prior, float)
    n = len(emp)
    use_emp = rng.random(size) < (n / (n + n0)) if n else np.zeros(size, bool)
    out = np.empty(size)
    if n:
        out[use_emp] = rng.choice(emp, use_emp.sum())
    k = (~use_emp).sum()
    if len(prior):
        pv = rng.choice(prior, k)
        if thin_prior < 1:
            pv = np.where(rng.random(k) < thin_prior, pv, 0.02)
    else:
        pv = np.full(k, 0.3)
    out[~use_emp] = pv
    return out * np.exp(rng.normal(0, 0.10, size))


def _smooth_draw(rng, vals, idx=None, size=None, infl=1.0):
    vals = np.asarray(vals, float)
    if idx is None:
        idx = rng.integers(0, len(vals), size)
    sd = float(np.std(vals)) if len(vals) > 1 else 0.05
    return vals[idx % len(vals)] * infl + rng.normal(0, 0.2 * sd * infl, len(idx))


# ----------------------------------------------------------------------------------------------------------
# one event
# ----------------------------------------------------------------------------------------------------------
_FALLBACK_SD = 0.10


def _predict_event(event_id: int, g_ev: pd.DataFrame, holdout_unlock, approx_policy: str) -> pd.DataFrame:
    out = []
    for feed, g_feed in g_ev.groupby("feed", sort=False):
        H = Hist(event_id, feed, holdout_unlock, approx_policy)
        fri = H.fri
        rank = int(H.ev["rank"])
        pool = _pool(H, feed, approx_policy)
        fits = {k: _fit_k(pool[pool["k"] == k]) for k in range(7)}
        seqs, dows = _debut_seqs(H)
        hol_season = _in_window(fri, HOLIDAY_SEASON)
        xmas = _in_window(fri, XMAS_WINDOW)
        seas = _seasonal_obs(H, feed) if hol_season else {True: None, False: None}
        A, B = _weekly_debut_classes(H, event_id, holdout_unlock)
        pm_new, pm_unl, n_late, n_ev = _pm_debut_samples(H, event_id, holdout_unlock)
        p_late = (LATE_PRIOR[0] + n_late) / (sum(LATE_PRIOR) + n_ev)
        pre_all = H.M[:, -14:]
        prev_tot = pre_all[:, 7:].sum(1)
        prev1 = float(np.nanmax(prev_tot)) if np.isfinite(prev_tot).any() else float(np.nanmax(pre_all[:, -1]) * 7)
        cat_keys = _calendar()["catalog_keys"]
        season = _season(fri)
        wdates = [fri + pd.Timedelta(days=d) for d in range(7)]

        for dk, rows in g_feed.groupby("days_known", sort=True):
            k = int(dk)
            t = rows["decision_time_utc"].iloc[0]
            rng = np.random.default_rng([int(event_id), 0 if feed == "fast" else 1, k, 20261206])
            sk = pit.streams_known(event_id, t, feed, holdout_unlock=holdout_unlock, approx_policy=approx_policy)
            assert sk.empty or (sk["knowable_time_utc"] <= t).all()
            n_known = pit.days_known_at(fri, t, feed)
            # ---- current block: all songs, 14 pre-week days + knowable in-week days ----------------------
            keys = list(H.keys)
            kidx = dict(H.kidx)
            new_keys = [s for s in sk["song_key"].dropna().unique() if s not in kidx]
            for s in new_keys:
                kidx[s] = len(keys)
                keys.append(s)
            n_s = len(keys)
            block = np.full((n_s, 21), np.nan)
            block[:len(H.keys), :14] = pre_all
            ub = np.full((n_s, 7), np.nan)
            off = np.zeros((n_s, 7), bool)
            title = dict(zip(H.keys, H.title))
            artist = dict(zip(H.keys, H.artist))
            for r in sk.itertuples(index=False):
                i, d = kidx.get(r.song_key), int(r.day_index)
                if i is None:
                    continue
                if pd.notna(r.streams):
                    v = float(r.streams)
                    block[i, 14 + d] = v if not np.isfinite(block[i, 14 + d]) else max(v, block[i, 14 + d])
                else:
                    off[i, d] = bool(r.known_off_chart)
                    if pd.notna(r.upper_bound_streams):
                        ub[i, d] = float(r.upper_bound_streams)
                if r.song_key not in title or not title[r.song_key]:
                    title[r.song_key] = r.title if isinstance(r.title, str) else ""
                    artist[r.song_key] = r.artist if isinstance(r.artist, str) else ""
            full_day = np.zeros(7, bool)
            if len(sk):
                fd = sk.groupby("day_index")["day_has_full_top200"].max()
                for d, v in fd.items():
                    full_day[int(d)] = bool(v)
            day200 = np.array([np.nanmin(block[:, 14 + d]) if np.isfinite(block[:, 14 + d]).any() else np.nan
                               for d in range(7)])
            hol = np.array([is_holiday(title.get(s, ""), artist.get(s, "")) for s in keys])
            art_n = np.array([_nk(artist.get(s, "")) for s in keys])
            first = np.concatenate([H.first - len(H.dates), np.full(len(new_keys), 10 ** 6)])   # days relative to F
            inwk_fin = np.isfinite(block[:, 14:])
            first_in = np.where(inwk_fin.any(1), inwk_fin.argmax(1), 10 ** 6)
            first = np.where(first > 10 ** 5, first_in, first)
            hist28 = np.zeros(n_s, bool)
            hist28[:len(H.keys)] = np.isfinite(H.M[:, -28:]).any(1)
            hist60 = np.zeros(n_s, bool)
            hist60[:len(H.keys)] = np.isfinite(H.M[:, -60:]).any(1)
            censored = np.concatenate([H.first < 7, np.zeros(len(new_keys), bool)])
            base, gcur, Bcur = _wow_feats(block, k)
            brank = pd.Series(base).rank(ascending=False, method="min").to_numpy()
            inc_now = (first < -21) | censored
            sel = inc_now & ~hol & (brank <= POOL_RANK_INC) & np.isfinite(gcur)
            gmed_now = float(np.median(gcur[sel])) if sel.sum() >= 10 else 0.0
            cat_now, cat_prev = _cat_flags(art_n, fri, pd.Timestamp(t))

            # ---- universe ----------------------------------------------------------------------------------
            recent = block[:, 14 + k - 3: 14 + k]
            with np.errstate(invalid="ignore"):
                score = np.nanmean(np.where(np.isfinite(recent), recent, np.nan), axis=1)
            score = np.where(np.isfinite(score), score, -1)
            listed_keys = [s for s in rows["song_key"].dropna().unique()]
            uni = set(np.argsort(-score)[:UNIVERSE_TOP][score[np.argsort(-score)[:UNIVERSE_TOP]] > 0].tolist())
            for s in listed_keys:
                if s not in kidx:
                    kidx[s] = len(keys)
                    keys.append(s)
                    block = np.vstack([block, np.full((1, 21), np.nan)])
                    ub = np.vstack([ub, np.full((1, 7), np.nan)])
                    off = np.vstack([off, np.zeros((1, 7), bool)])
                    for arr_name in ("hol", "first", "hist28", "hist60", "censored", "base", "gcur", "Bcur", "brank",
                                     "cat_now", "cat_prev", "art_n", "score"):
                        pass
                    hol = np.append(hol, False); first = np.append(first, 10 ** 6)
                    hist28 = np.append(hist28, False); hist60 = np.append(hist60, False)
                    censored = np.append(censored, False); base = np.append(base, np.nan)
                    gcur = np.append(gcur, np.nan); Bcur = np.append(Bcur, np.nan); brank = np.append(brank, np.nan)
                    cat_now = np.append(cat_now, False); cat_prev = np.append(cat_prev, False)
                    art_n = np.append(art_n, ""); score = np.append(score, -1)
                uni.add(kidx[s])
            uni = sorted(uni)
            fit = fits[k]
            n_w = fit["n_weeks"] if fit["ok"] else 1
            widx = rng.integers(0, n_w, N_SIMS)
            zH, zN = rng.normal(size=N_SIMS), rng.normal(size=N_SIMS)
            totals = np.zeros((N_SIMS, len(uni)))
            info = {}
            for col, i in enumerate(uni):
                skey = keys[i]
                x = block[i]
                present = np.isfinite(x[14:14 + k])
                K = float(np.nansum(x[14:14 + k]))
                Ksim = np.full(N_SIMS, K)
                cover = [d for d in range(7) if d >= k or not present[d]]
                for d in range(k):                      # known days below the Top 200: bounded by that day's #200
                    if present[d] or not (off[i, d] or full_day[d]):
                        continue
                    bound = ub[i, d] if np.isfinite(ub[i, d]) else day200[d]
                    if np.isfinite(bound):
                        Ksim = Ksim + bound * rng.uniform(0.5, 1.0, N_SIMS)
                        cover.remove(d)
                n_cov = len(cover)
                engine, regime, logR = None, None, None
                if n_cov == 0:
                    engine, regime, logR = "known", "known", np.full(N_SIMS, -np.inf)
                # most recent present value within the last 4 days before the first unknown day
                lastpos = [c for c in range(14 + k - 4, 14 + k) if np.isfinite(x[c])]
                has_recent = len(lastpos) > 0
                if first[i] >= 0 and first[i] < 10 ** 5:
                    regime = "debut"
                elif not hist28[i] and present.any() and not (hol[i] and hol_season):
                    regime = "reentry_spike"        # back on the chart after 28+ days away: treated like a debut
                elif not hist28[i] and first[i] > 10 ** 5:
                    regime = "no_data"
                elif hol[i] and hol_season:
                    regime = "holiday"
                elif cat_now[i] or cat_prev[i]:
                    regime = "catalyst"
                elif -7 <= first[i] <= -1 and not censored[i]:
                    regime = "post_debut_wk2"
                elif -21 <= first[i] <= -8 and not censored[i]:
                    regime = "post_debut_wk3_4"
                else:
                    regime = "incumbent"
                bucket = {"post_debut_wk2": "wk2", "post_debut_wk3_4": "wk34"}.get(regime, "inc")
                if regime == "catalyst" and not censored[i]:
                    if -7 <= first[i] <= -1:
                        bucket = "wk2"
                    elif -21 <= first[i] <= -8:
                        bucket = "wk34"

                # ---------- engine III: seasonal -------------------------------------------------------------
                sfit = None
                if logR is None and has_recent and first[i] < 0:
                    if hol[i] and hol_season:
                        sfit = seas.get(True)
                    elif (not hol[i]) and xmas:
                        sfit = seas.get(False)
                if logR is None and sfit is not None:
                    use = lastpos[-3:]
                    ud = [fri + pd.Timedelta(days=c - 14) for c in use]
                    L = float(np.mean(np.log(x[use]) - _seas_val(sfit, ud, season)))
                    cd = [wdates[d] for d in cover]
                    point = float(np.exp(L + _seas_val(sfit, cd, season)).sum())
                    hz = 0.5 + 0.1 * n_cov
                    sc = max(SEAS_SIG_C_FLOOR, SEAS_INFL * sfit["sig_c"]) * hz
                    si = max(SEAS_SIG_I_FLOOR, sfit["sig_i"]) * hz
                    logR = np.log(point) + sc * (zH if hol[i] else zN) + si * rng.normal(size=N_SIMS)
                    engine = "seasonal_holiday" if hol[i] else "seasonal_xmas_nonholiday"
                # ---------- engine II: in-week debut -----------------------------------------------------------
                if logR is None and regime in ("debut", "reentry_spike") and present.any() and skey not in cat_keys:
                    j = int(np.argmax(present))
                    b_ = int(np.max(np.where(present)[0]))
                    m = b_ - j + 1
                    vals = _debut_vals(seqs, dows, m, n_cov, friday=(j == 0))
                    if len(vals) >= 5:
                        infl = 1.0 if len(vals) >= 8 else 1.3
                        med = float(np.median(vals))
                        d_ = med + (_smooth_draw(rng, vals, size=N_SIMS) - med) * infl
                        logR = np.log(n_cov * x[14 + b_]) + d_
                        engine = "debut_decay"
                trending = bool(np.isfinite(gcur[i]) and abs(gcur[i] - gmed_now) > TREND_MAX)
                # ---------- engine I: wow analog ---------------------------------------------------------------
                if logR is None and fit["ok"] and regime != "debut" and np.isfinite(Bcur[i]) and Bcur[i] > 0 \
                        and present.all() and n_cov == 7 - k and not trending:
                    shift, res, _n = fit[f"w_{bucket}"]
                    infl = 1.0
                    if regime == "catalyst":
                        shift = shift + fit["w_cat_now"][0] * bool(cat_now[i]) + fit["w_cat_prev"][0] * bool(cat_prev[i])
                        infl = INFL_CAT
                    c = fit["c_w"][widx] + rng.normal(0, np.std(fit["c_w"]) * np.sqrt(0.1 + 1.0 / n_w), N_SIMS)
                    ge = float(np.clip(gcur[i] - gmed_now, -1.0, 1.0))
                    logR = np.log(Bcur[i]) + c + shift + fit["b"] * ge + _smooth_draw(rng, res, size=N_SIMS, infl=infl)
                    engine = "wow_analog"
                # ---------- engine IV: run-rate analog ---------------------------------------------------------
                if logR is None and has_recent:
                    k_eff = int(np.clip(7 - n_cov, 0, 6))
                    f4 = fits[k_eff]
                    b_val = x[lastpos[-1]]
                    if f4["ok"]:
                        shift, res, _n = f4[f"rr_{bucket}"]
                        infl = 1.0 if (present.all() and n_cov == 7 - k and not trending and regime in
                                       ("post_debut_wk2", "post_debut_wk3_4", "incumbent")) else INFL_RUNRATE_IMPUTED
                        if regime in ("debut", "reentry_spike"):
                            infl = 2.0
                        if regime == "catalyst":
                            shift = shift + f4["rr_cat_now"][0] * bool(cat_now[i]) + f4["rr_cat_prev"][0] * bool(cat_prev[i])
                            infl = max(infl, INFL_CAT)
                        nw4 = f4["n_weeks"]
                        c = f4["c_rr"][widx % nw4] + rng.normal(0, np.std(f4["c_rr"]) * np.sqrt(0.1 + 1.0 / nw4), N_SIMS)
                        logR = np.log(n_cov * b_val) + c + shift + _smooth_draw(rng, res, size=N_SIMS, infl=infl)
                    else:
                        logR = np.log(n_cov * b_val) + rng.normal(0, _FALLBACK_SD * 2, N_SIMS)
                    engine = "runrate_trending" if (trending and present.all() and n_cov == 7 - k) else "runrate_analog"
                # ---------- no usable value --------------------------------------------------------------------
                if logR is None:
                    known_full = bool(full_day[:k].all()) if k > 0 else False
                    if (not hist60[i]) and (k == 0 or not known_full) and not off[i, :k].any():
                        ratio = _blend_draw(rng, pm_new, A, N_SIMS)
                        tot = np.maximum(prev1 * ratio, K + 1.0)
                        logR = np.log(np.maximum(tot - K, 1.0))
                        engine, regime = "new_release_prior", "new_release_unseen"
                    else:
                        floor = np.nanmin(block[:, 14 + k - 1]) if np.isfinite(block[:, 14 + k - 1]).any() else \
                            (H.daymin[-1] if len(H.daymin) else 1e6)
                        logR = np.log(n_cov * floor * rng.uniform(0.3, 1.0, N_SIMS))
                        engine, regime = "off_chart", "off_chart"
                mism = np.where(rng.random(N_SIMS) < P_MISMATCH, 1 + rng.normal(0, SD_MISMATCH, N_SIMS), 1.0)
                totals[:, col] = (Ksim + np.exp(logR)) * mism
                info[skey] = (engine, regime, K, float(np.median(totals[:, col])),
                              float(np.percentile(totals[:, col], 10)), float(np.percentile(totals[:, col], 90)))
            # phantom: best unlisted in-week debut that no print has shown yet (days_known 0 only)
            if k == 0:
                ratio = _blend_draw(rng, pm_unl, B, N_SIMS, thin_prior=PHANTOM_THIN)
                totals = np.hstack([totals, (prev1 * ratio)[:, None]])
            order = np.argsort(-totals, axis=1)[:, :2]
            n_u = totals.shape[1]
            p1 = np.bincount(order[:, 0], minlength=n_u) / N_SIMS
            p2 = np.bincount(order[:, 1], minlength=n_u) / N_SIMS
            psim = p1 if rank == 1 else p2
            pos = {keys[i]: c for c, i in enumerate(uni)}
            n_listed = len(rows)
            lam = LAMBDA0 + LAMBDA_PER_DAY * (7 - k)
            dup = rows["song_key"].value_counts()
            o = rows[KEYS + ["song_key", "rank", "week_key"]].copy()
            ps, eng, reg, kn, med, lo, hi = [], [], [], [], [], [], []
            for s in o["song_key"]:
                if isinstance(s, str) and s in pos:
                    ps.append(psim[pos[s]] / dup[s])
                    e_ = info[s]
                else:
                    ps.append(0.0)
                    e_ = ("unmapped", "unmapped", np.nan, np.nan, np.nan, np.nan)
                eng.append(e_[0]); reg.append(e_[1]); kn.append(e_[2]); med.append(e_[3]); lo.append(e_[4]); hi.append(e_[5])
            ps = np.array(ps)
            o["p_sim"] = ps
            o["p_model"] = (1 - lam) * (1 - p_late) * ps + lam / (n_listed + 1)
            o["p_other"] = 1.0 - o["p_model"].sum()
            o["p_late"], o["lam"] = p_late, lam
            o["engine"], o["regime"] = eng, reg
            o["wtd_known"], o["total_p50"], o["total_p10"], o["total_p90"] = kn, med, lo, hi
            o["n_days_knowable"] = n_known
            listed_reg = set(reg)
            o["seg_release"] = bool(listed_reg & {"debut", "new_release_unseen"})
            o["seg_holiday"] = bool(_in_window(fri, ((11, 20), (1, 8))))
            top2 = np.sort(psim)[::-1][:2]
            o["sim_top_p"] = float(top2[0])
            o["n_pool_weeks"] = n_w if fit["ok"] else 0
            lset = set(listed_keys)
            unl = [(psim[c], keys[i]) for c, i in enumerate(uni) if keys[i] not in lset]
            if k == 0:
                unl.append((psim[-1], "<unseen new release>"))
            bu = max(unl) if unl else (0.0, "")
            o["top_unlisted_key"], o["top_unlisted_p"] = bu[1], float(bu[0])
            if bu[1] in info:
                o["top_unlisted_engine"], o["top_unlisted_p50"] = info[bu[1]][0], info[bu[1]][3]
            else:
                o["top_unlisted_engine"], o["top_unlisted_p50"] = "", np.nan
            o["approx_policy"] = approx_policy
            out.append(o)
    return pd.concat(out, ignore_index=True)


def predict(event_ids, holdout_unlock=None, approx_policy: str = "keep") -> pd.DataFrame:
    """Probabilities for every decision-grid row (both feeds, days_known 0..6) of the given events.

    Returns columns [event_id, market_id, feed, days_known, p_model] plus diagnostics (p_other, engine, regime,
    projected weekly total quantiles, segment flags).  For the #1 and the #2 market alike, p_model over the
    listed songs plus p_other sums to 1.  Holdout events need ``holdout_unlock`` (harness phrase)."""
    event_ids = [int(e) for e in event_ids]
    g = grid_mod.load_grid()
    if holdout_unlock is not None:
        g = pd.concat([g, grid_mod.load_grid(holdout_unlock=holdout_unlock)], ignore_index=True)
        g = g.drop_duplicates(KEYS)
    g = g[g["event_id"].isin(event_ids) & g["tradable"]]
    order = g.drop_duplicates("event_id").sort_values("tracking_week_fri")["event_id"].tolist()
    parts = []
    for eid in order:
        parts.append(_predict_event(eid, g[g["event_id"] == eid], holdout_unlock, approx_policy))
    res = pd.concat(parts, ignore_index=True)
    res["p_model"] = res["p_model"].clip(0.0, 1.0)
    return res


if __name__ == "__main__":
    ev = data.load_events()
    preds = predict(ev["event_id"].tolist())
    preds.to_parquet(Path(__file__).resolve().parent / "preds.parquet", index=False)
    print(len(preds), "rows written")
