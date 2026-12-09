"""m1_projection - week-to-date projection with a simulated remainder (Spotify Global weekly #1 / #2).

For a decision (event, feed, days_known = k) at time t:

1. In-week streams come from ``pit.streams_known`` (k known days); history strictly before the tracking Friday
   from ``pit.daily_history``. Nothing else is read for streams.
2. Each chart song gets a LEVEL = weighted mean of (known day streams / day factor) (weights 1..k, later days
   heavier); at k = 0 the level comes from last week's seven days ("last week's chart plus persistence").
   Day factor = market-wide day-of-week share (median over established top-50 songs of the trailing 6 normal
   weeks). Curated holiday songs inside the season window use a calendar profile (median daily growth by days to
   25 December in earlier seasons) instead of the day-of-week factor.
   Projected remainder P = level x sum of the factors of the unknown days.
3. The remainder is simulated as P x exp(m + c + r): m = median walk-forward projection error of the song's class
   at the same k, c = a week-common shock and r = an idiosyncratic residual, both bootstrapped from the
   walk-forward projection errors of past weeks (same k). Classes: established, recent (first charted 2-21 days
   before the week), debut (first charted in the week or the day before), holiday. Debuts and holiday songs
   have their own (wider) pools; non-holiday songs in Christmas-distorted weeks get widened residuals.
4. At k = 0 listed songs that never charted draw a weekly total from the history of top-20 chart debuts
   (ratio to the previous week's #1).
5. P(#1) / P(#2) = share of draws in which the song ranks 1 / 2 in the simulated weekly total. Mass of unlisted
   songs goes to "Other"; a late-chart "Other" mass (walk-forward rate, prior 2%) is added; the vector
   (listed songs + Other) sums to 1.
6. Calibration: p^tau renormalised, tau chosen walk-forward on past resolved events (fixed grid).

Public entry point: ``predict(event_ids, holdout_unlock=None)``.
Parameters (residual pools, tau, late-chart rate) only ever use non-holdout weeks: the fitting history is read
without the unlock phrase, so the harness strips sealed weeks.
"""
from __future__ import annotations

import re
import sys
import zlib
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backtest import data, pit, grid as grid_mod  # noqa: E402

# ---- constants fixed a priori (never tuned on the backtest) -------------------------------------------------
N_SIMS = 20000
FACTOR_WEEKS = 6            # trailing normal weeks for the day-of-week factors
TOP_POOL = 20               # non-holiday songs per past week that enter the residual pools
TOP_POOL_HOL = 15
TOP_CAND = 25               # unlisted chart songs simulated next to the listed ones
OFF_CHART_FRAC = 0.85       # a day below the daily Top 200 is valued at 0.85 x that day's cutoff
MIN_POOL = 30               # class pool smaller than this -> established residuals x WIDEN_SMALL
WIDEN_SMALL = 2.0
WIDEN_XMAS_IDIO = 1.5       # non-holiday songs in weeks touching 18 Dec .. 1 Jan
WIDEN_XMAS_COMMON = 2.0
HOL_WINDOW = (-40, 7)       # tracking Friday, days relative to 25 December
P_LATE_PRIOR = (0.5, 25.0)  # late-chart "Other": (n_late + 0.5) / (n_weeks + 25)  -> 2% prior
P_NEW_UNLISTED_K0 = 0.01    # k = 0 only: an unlisted song that has not charted yet wins
TAU_GRID = (0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0, 1.15, 1.3)
TAU_DEFAULT = 0.8
TAU_MIN_EVENTS = 10
P_FLOOR = 1e-4
RAW_TRAIN_PATH = HERE / "raw_train.parquet"
DAY = pd.Timedelta(days=1)


# ---- small helpers ---------------------------------------------------------------------------------------
def _season(d: pd.Timestamp) -> int:
    return d.year if d.month >= 7 else d.year - 1


def _delta(d: pd.Timestamp) -> int:
    return (d - pd.Timestamp(year=_season(d), month=12, day=25)).days


def _in_hol_window(fri: pd.Timestamp) -> bool:
    return HOL_WINDOW[0] <= _delta(fri) <= HOL_WINDOW[1]


def _xmas_week(fri: pd.Timestamp) -> bool:
    s = _season(fri)
    return fri <= pd.Timestamp(year=s + 1, month=1, day=1) and fri + 6 * DAY >= pd.Timestamp(year=s, month=12, day=18)


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", str(s).lower())


_HOL = {}


def _holiday_lists():
    if not _HOL:
        ids = pd.read_csv(data.ROOT / "data_ext" / "holiday" / "holiday_track_ids.csv")
        _HOL["tid"] = set(ids["track_id"].astype(str))
        _HOL["names"] = sorted({_norm(x) for x in ids["holiday_song"].dropna() if len(_norm(x)) >= 10})
    return _HOL["tid"], _HOL["names"]


def _is_holiday_key(song_key: str) -> bool:
    _, names = _holiday_lists()
    head = str(song_key).split("|")[0]
    return any(head.startswith(n) for n in names)


# ---- history container ------------------------------------------------------------------------------------
class Hist:
    """Pivot of the knowable daily history. A = printed values; B = A plus below-Top-200 fills."""

    def __init__(self, h: pd.DataFrame):
        h = h.copy()
        val = h[h["streams"].notna()]
        A = val.pivot_table(index="song_key", columns="stream_date", values="streams", aggfunc="max").astype(float)
        if A.shape[1]:
            A = A.reindex(columns=pd.date_range(A.columns.min(), A.columns.max(), freq="D"))
        songs = pd.Index(sorted(set(h["song_key"].dropna())))
        A = A.reindex(songs)
        self.A = A
        self.daymin = A.min(axis=0)
        full = h.groupby("stream_date")["day_has_full_top200"].max().reindex(A.columns).fillna(False).astype(bool)
        fill = (OFF_CHART_FRAC * self.daymin).where(full)
        B = A.where(A.notna(), np.tile(fill.to_numpy(), (len(A), 1)))
        off = h[h["streams"].isna() & h["known_off_chart"].astype(bool)]
        if len(off):
            ub = off["upper_bound_streams"].astype("float64")
            v = OFF_CHART_FRAC * ub.where(ub.notna(), off["stream_date"].map(self.daymin))
            ci = B.columns.get_indexer(off["stream_date"])
            ri = B.index.get_indexer(off["song_key"])
            ok = (ci >= 0) & (ri >= 0) & v.notna().to_numpy()
            arr = B.to_numpy(copy=True)
            cur = arr[ri[ok], ci[ok]]
            arr[ri[ok], ci[ok]] = np.where(np.isnan(A.to_numpy()[ri[ok], ci[ok]]), v.to_numpy()[ok], cur)
            B = pd.DataFrame(arr, index=B.index, columns=B.columns)
        self.B = B
        self.off_explicit = set(zip(off["song_key"], off["stream_date"]))
        self.start = A.columns.min() if A.shape[1] else pd.NaT
        self.end = A.columns.max() if A.shape[1] else pd.NaT
        fs = A.notna().to_numpy()
        first = np.where(fs.any(1), fs.argmax(1), -1)
        self.first_seen = pd.Series([A.columns[i] if i >= 0 else pd.NaT for i in first], index=A.index)
        tid, _ = _holiday_lists()
        hk = set(h.loc[h["primary_track_id"].astype(str).isin(tid), "song_key"])
        self.holiday = {s for s in songs if s in hk or _is_holiday_key(s)}
        self._fac = {}

    def block(self, mat: pd.DataFrame, start: pd.Timestamp, n: int, songs) -> np.ndarray:
        cols = pd.date_range(start, periods=n, freq="D")
        return mat.reindex(index=songs, columns=cols).to_numpy(float)

    def day_factors(self, fri: pd.Timestamp) -> np.ndarray:
        """Market-wide share of the week per day (Fri..Thu) from the trailing normal weeks before ``fri``."""
        if fri in self._fac:
            return self._fac[fri]
        shares, used, m = [], 0, 1
        nonhol = [s for s in self.A.index if s not in self.holiday]
        while used < FACTOR_WEEKS and m <= 16:
            w0 = fri - 7 * m * DAY
            m += 1
            if pd.isna(self.start) or w0 - 7 * DAY < self.start:
                break
            if _xmas_week(w0):
                continue
            cur = self.block(self.A, w0, 7, nonhol)
            prv = self.block(self.A, w0 - 7 * DAY, 7, nonhol)
            ok = ~np.isnan(cur).any(1) & ~np.isnan(prv).any(1)
            if ok.sum() < 10:
                continue
            c = cur[ok]
            tot = c.sum(1)
            top = np.argsort(-tot)[:50]
            shares.append(c[top] / tot[top, None])
            used += 1
        if not shares:  # panel start: one week without the "established" requirement, else flat
            w0 = fri - 7 * DAY
            cur = self.block(self.A, w0, 7, nonhol) if not pd.isna(self.start) and w0 >= self.start else np.empty((0, 7))
            ok = ~np.isnan(cur).any(1) if len(cur) else np.array([], bool)
            if ok.sum() >= 10:
                c = cur[ok]
                tot = c.sum(1)
                top = np.argsort(-tot)[:50]
                shares.append(c[top] / tot[top, None])
        f = np.median(np.vstack(shares), axis=0) if shares else np.full(7, 1 / 7)
        f = f / f.sum()
        self._fac[fri] = f
        return f


# ---- holiday calendar profile ---------------------------------------------------------------------------
PROFILE_RANGE = (-50, 12)


def _profile_from_long(long: pd.DataFrame) -> np.ndarray:
    """long: columns [season, id, delta, streams]. Returns Hp over PROFILE_RANGE (cumulated median daily growth)."""
    lo, hi = PROFILE_RANGE
    x = long.copy()
    x["streams"] = x["streams"].astype(float)
    x["delta"] = x["delta"].astype(int)
    x = x.sort_values(["season", "id", "delta"])
    prev = x.groupby(["season", "id"])[["delta", "streams"]].shift(1)
    okp = (x["delta"] - prev["delta"] == 1) & (x["streams"] > 0) & (prev["streams"] > 0)
    g = pd.DataFrame({"delta": x.loc[okp, "delta"], "lr": np.log(x.loc[okp, "streams"] / prev.loc[okp, "streams"])})
    st = g.groupby("delta")["lr"].agg(["median", "size"])
    med = st["median"].where(st["size"] >= 4).reindex(range(lo, hi + 1))
    last = med.last_valid_index()
    first = med.first_valid_index()
    med = med.interpolate(limit_area="inside")
    if first is not None:
        med.loc[:first] = med.loc[:first].fillna(0.0)
        med.loc[last:] = med.loc[last:].fillna(0.0)
    med = med.fillna(0.0)
    return np.exp(med.cumsum().to_numpy())


def _hp(profile: np.ndarray, dates) -> np.ndarray:
    lo, hi = PROFILE_RANGE
    d = np.array([_delta(pd.Timestamp(x)) for x in dates])
    return profile[np.clip(d, lo, hi) - lo]


class HolidayModel:
    """Calendar profile of holiday songs + leave-one-season-out projection errors of earlier seasons."""

    def __init__(self, feed: str):
        self.feed = feed
        self._prior = None
        self._prof = {}
        self._loso = None

    def prior_long(self) -> pd.DataFrame:
        if self._prior is None:
            # seasons 2023 and 2024: ended before the first Polymarket event
            h = pit.holiday_history(pd.Timestamp("2025-09-01"), self.feed)
            h = h[h["holiday_flag"].astype(bool) & h["streams"].notna()]
            h = h.groupby(["season", "track_id", "stream_date"], as_index=False)["streams"].max()
            self._prior = pd.DataFrame({"season": h["season"].astype(int), "id": h["track_id"],
                                        "date": h["stream_date"], "streams": h["streams"].astype(float)})
            self._prior["delta"] = [_delta(d) for d in self._prior["date"]]
        return self._prior

    def panel_long(self, hist: Hist, before: pd.Timestamp) -> pd.DataFrame:
        """Holiday songs of panel seasons that were complete (10 January) before ``before``."""
        rows = []
        if pd.isna(hist.start):
            return pd.DataFrame(columns=["season", "id", "date", "streams", "delta"])
        for s in range(_season(hist.start), _season(before) + 1):
            if pd.Timestamp(year=s + 1, month=1, day=10) > before:
                continue
            lo = pd.Timestamp(year=s, month=12, day=25) + PROFILE_RANGE[0] * DAY
            hi = pd.Timestamp(year=s, month=12, day=25) + PROFILE_RANGE[1] * DAY
            if lo < hist.start:
                continue
            sub = hist.A.loc[[x for x in hist.A.index if x in hist.holiday], lo:hi]
            st = sub.stack().reset_index()
            st.columns = ["id", "date", "streams"]
            st["season"] = s
            rows.append(st)
        if not rows:
            return pd.DataFrame(columns=["season", "id", "date", "streams", "delta"])
        out = pd.concat(rows, ignore_index=True)
        out["delta"] = [_delta(d) for d in out["date"]]
        return out

    def profile(self, hist: Hist, fri: pd.Timestamp) -> np.ndarray:
        pl = self.panel_long(hist, fri)
        key = tuple(sorted(pl["season"].unique())) if len(pl) else ()
        if key not in self._prof:
            self._prof[key] = _profile_from_long(pd.concat([self.prior_long(), pl], ignore_index=True))
        return self._prof[key]

    def loso_residuals(self) -> pd.DataFrame:
        """Projection errors of holiday tracks in seasons 2023 / 2024, profile from the other season."""
        if self._loso is not None:
            return self._loso
        pr = self.prior_long()
        out = []
        for s in sorted(pr["season"].unique()):
            prof = _profile_from_long(pr[pr["season"] != s])
            cur = pr[pr["season"] == s]
            A = cur.pivot_table(index="id", columns="date", values="streams", aggfunc="max")
            A = A.reindex(columns=pd.date_range(A.columns.min(), A.columns.max(), freq="D"))
            x25 = pd.Timestamp(year=s, month=12, day=25)
            for dlt in range(HOL_WINDOW[0], HOL_WINDOW[1] + 1):
                fri = x25 + dlt * DAY
                if fri.dayofweek != 4:
                    continue
                wk = A.reindex(columns=pd.date_range(fri, periods=7, freq="D")).to_numpy(float)
                pv = A.reindex(columns=pd.date_range(fri - 7 * DAY, periods=7, freq="D")).to_numpy(float)
                fw = _hp(prof, pd.date_range(fri, periods=7, freq="D"))
                fp = _hp(prof, pd.date_range(fri - 7 * DAY, periods=7, freq="D"))
                comp = ~np.isnan(wk).any(1)
                for k in range(7):
                    L = _level(wk, pv, np.tile(fw, (len(wk), 1)), np.tile(fp, (len(wk), 1)), k)
                    P = L * fw[k:].sum()
                    R = wk[:, k:].sum(1)
                    ok = comp & np.isfinite(P) & (P > 0)
                    if ok.sum() < 3:
                        continue
                    tot = np.where(ok, wk[:, :k].sum(1) + P, -np.inf)
                    idx = np.argsort(-tot)[:TOP_POOL_HOL]
                    idx = idx[ok[idx]]
                    out.append(pd.DataFrame({"week": fri, "k": k, "cls": "holiday", "song": A.index[idx],
                                             "e": np.log(R[idx] / P[idx]), "xw": False, "src": f"loso{s}"}))
        self._loso = pd.concat(out, ignore_index=True) if out else pd.DataFrame(
            columns=["week", "k", "cls", "song", "e", "xw", "src"])
        return self._loso


# ---- projection core ------------------------------------------------------------------------------------
def _level(wk: np.ndarray, prior: np.ndarray, fac_w: np.ndarray, fac_p: np.ndarray, k: int) -> np.ndarray:
    """Level per song. k >= 1: weighted mean (weights 1..k) of known in-week days / factor; songs without any
    known in-week day, and k = 0: mean of last week's days / factor."""
    with np.errstate(invalid="ignore", divide="ignore"):
        vp = prior / fac_p
        cnt = (~np.isnan(vp)).sum(1)
        Lp = np.where(cnt > 0, np.nansum(vp, 1) / np.maximum(cnt, 1), np.nan)
        if k == 0:
            return Lp
        v = wk[:, :k] / fac_w[:, :k]
        w = np.tile(np.arange(1, k + 1, dtype=float), (len(wk), 1))
        w[np.isnan(v)] = 0.0
        sw = w.sum(1)
        L = np.where(sw > 0, np.nansum(np.nan_to_num(v) * w, 1) / np.maximum(sw, 1e-12), Lp)
    return L


def _classes(songs, first_seen: pd.Series, fri: pd.Timestamp, start: pd.Timestamp, holiday: set, hol_on: bool):
    fs = first_seen.reindex(songs)
    cls = np.full(len(songs), "established", dtype=object)
    fsv = fs.to_numpy()
    never = pd.isna(fsv)
    debut = never | (fsv >= np.datetime64(fri - DAY))
    recent = ~debut & (fsv >= np.datetime64(fri - 21 * DAY)) & (fsv > np.datetime64(start + 6 * DAY))
    cls[recent] = "recent"
    cls[debut] = "debut"
    if hol_on:
        cls[np.array([s in holiday for s in songs], bool)] = "holiday"
    return cls


def _project(hist: Hist, fri, k, songs, wkB, first_seen, holm: HolidayModel):
    """Per-song projection. wkB: song x 7 (NaN = unknown / hole / not yet knowable; only the first k matter)."""
    f = hist.day_factors(fri)
    hol_on = _in_hol_window(fri)
    cls = _classes(songs, first_seen, fri, hist.start, hist.holiday, hol_on)
    n = len(songs)
    fac_w = np.tile(f, (n, 1))
    fac_p = np.tile(f, (n, 1))
    if hol_on and (cls == "holiday").any():
        prof = holm.profile(hist, fri)
        hm = cls == "holiday"
        fac_w[hm] = _hp(prof, pd.date_range(fri, periods=7, freq="D"))
        fac_p[hm] = _hp(prof, pd.date_range(fri - 7 * DAY, periods=7, freq="D"))
    prior = hist.block(hist.B, fri - 7 * DAY, 7, songs) if not pd.isna(hist.start) else np.full((n, 7), np.nan)
    L = _level(wkB, prior, fac_w, fac_p, k)
    P = L * fac_w[:, k:].sum(1)
    kn = wkB[:, :k]
    holes = np.isnan(kn)
    known = np.where(holes, L[:, None] * fac_w[:, :k], kn).sum(1) if k else np.zeros(n)
    return pd.DataFrame({"song": list(songs), "cls": cls, "L": L, "P": P, "known": known,
                         "n_holes": holes.sum(1) if k else 0,
                         "n_prior": (~np.isnan(prior)).sum(1)})


# ---- residual pools --------------------------------------------------------------------------------------
class Pools:
    """Walk-forward projection errors of past weeks, cached per (feed, week)."""

    def __init__(self, feed: str, holm: HolidayModel):
        self.feed = feed
        self.holm = holm
        self.cache = {}

    def week_rows(self, hist: Hist, fri: pd.Timestamp) -> pd.DataFrame:
        if fri in self.cache:
            return self.cache[fri]
        songs = hist.A.index
        wA = hist.block(hist.A, fri, 7, songs)
        wB = hist.block(hist.B, fri, 7, songs)
        comp = ~np.isnan(wA).any(1)
        before = hist.A.loc[:, :fri - DAY]
        fsb = before.notna().to_numpy()
        fs_prev = pd.Series([before.columns[i] if a else pd.NaT for i, a in zip(fsb.argmax(1), fsb.any(1))],
                            index=songs)
        xw = _xmas_week(fri)
        out = []
        for k in range(7):
            # first appearance as knowable with k in-week days
            inw = ~np.isnan(wA[:, :k])
            fs_in = pd.Series([fri + int(i) * DAY if a else pd.NaT for i, a in zip(inw.argmax(1), inw.any(1))],
                              index=songs) if k else pd.Series(pd.NaT, index=songs)
            fs = fs_prev.where(fs_prev.notna(), fs_in)
            wk = wB.copy()
            wk[:, k:] = np.nan
            pj = _project(hist, fri, k, songs, wk, fs, self.holm)
            P = pj["P"].to_numpy()
            R = wA[:, k:].sum(1)
            ok = comp & np.isfinite(P) & (P > 0)
            if k == 0:
                ok &= pj["n_prior"].to_numpy() > 0
            tot = np.where(ok, pj["known"].to_numpy() + P, -np.inf)
            hol = pj["cls"].to_numpy() == "holiday"
            for mask, top in ((~hol, TOP_POOL), (hol, TOP_POOL_HOL)):
                t2 = np.where(mask, tot, -np.inf)
                idx = np.argsort(-t2)[:top]
                idx = idx[np.isfinite(t2[idx])]
                if len(idx):
                    out.append(pd.DataFrame({"week": fri, "k": k, "cls": pj["cls"].to_numpy()[idx],
                                             "song": songs[idx], "e": np.log(R[idx] / P[idx]), "xw": xw,
                                             "src": "panel"}))
        res = pd.concat(out, ignore_index=True) if out else pd.DataFrame(
            columns=["week", "k", "cls", "song", "e", "xw", "src"])
        self.cache[fri] = res
        return res

    def tables(self, hist_fit: Hist, fri_target: pd.Timestamp) -> dict:
        """Pools usable for a week starting ``fri_target``: all complete panel weeks that ended before it."""
        rows = []
        if not pd.isna(hist_fit.start):
            w = hist_fit.start + 7 * DAY
            w = w + ((4 - w.dayofweek) % 7) * DAY
            while w + 6 * DAY <= hist_fit.end and w + 6 * DAY < fri_target:
                rows.append(self.week_rows(hist_fit, w))
                w += 7 * DAY
        rows.append(self.holm.loso_residuals())
        r = pd.concat([x for x in rows if len(x)], ignore_index=True)
        return _pool_tables(r)


def _pool_tables(r: pd.DataFrame) -> dict:
    hol = r["cls"] == "holiday"
    est = r[(r["cls"] == "established")]
    cn = est.groupby(["week", "k"])["e"].agg(["median", "size"]).reset_index()
    cn = cn[cn["size"] >= 5].rename(columns={"median": "c"})
    ch = r[hol].groupby(["src", "week", "k"])["e"].agg(["median", "size"]).reset_index()
    ch = ch[ch["size"] >= 3].rename(columns={"median": "c"})
    xw_weeks = set(r.loc[r["xw"], "week"])
    a = r[~hol].merge(cn[["week", "k", "c"]], on=["week", "k"], how="inner")
    b = r[hol].merge(ch[["src", "week", "k", "c"]], on=["src", "week", "k"], how="inner")
    u = pd.concat([a, b], ignore_index=True)
    u["u"] = u["e"] - u["c"]
    T = {"common": {}, "idio": {}, "n_rows": len(r), "n_weeks": r.loc[r["src"] == "panel", "week"].nunique()}
    for k in range(7):
        cnk = cn[cn["k"] == k]
        T["common"][("normal", k)] = cnk.loc[~cnk["week"].isin(xw_weeks), "c"].to_numpy()
        T["common"][("xmas", k)] = cnk.loc[cnk["week"].isin(xw_weeks), "c"].to_numpy()
        T["common"][("holiday", k)] = ch.loc[ch["k"] == k, "c"].to_numpy()
        uk = u[u["k"] == k]
        for cls in ("established", "recent", "debut"):
            for reg, sel in (("normal", ~uk["xw"]), ("xmas", uk["xw"])):
                T["idio"][(cls, reg, k)] = uk.loc[sel & (uk["cls"] == cls), "u"].to_numpy()
        T["idio"][("holiday", "normal", k)] = uk.loc[uk["cls"] == "holiday", "u"].to_numpy()
    return T


def _draw(rng, arr, n):
    return arr[rng.integers(0, len(arr), n)] if len(arr) else np.zeros(n)


def _idio_draws(T, cls, k, xmas, rng, n):
    """Centered idiosyncratic residual draws + class median for one song."""
    if cls == "holiday":
        pool = T["idio"][("holiday", "normal", k)]
        if len(pool) >= MIN_POOL:
            m = np.median(pool)
            return m, _draw(rng, pool - m, n), "holiday"
        cls_eff, widen0 = "established", WIDEN_SMALL
    else:
        cls_eff, widen0 = cls, 1.0
    if xmas:
        px = T["idio"][(cls_eff, "xmas", k)]
        if len(px) >= 40:
            m = np.median(px)
            return m, widen0 * _draw(rng, px - m, n), "xmas_pool"
    pool = T["idio"][(cls_eff, "normal", k)]
    wx = WIDEN_XMAS_IDIO if xmas else 1.0
    if len(pool) >= MIN_POOL:
        m = np.median(pool)
        return m, widen0 * wx * _draw(rng, pool - m, n), "class_pool"
    est = T["idio"][("established", "normal", k)]
    m = np.median(pool) if len(pool) >= 8 else 0.0
    me = np.median(est) if len(est) else 0.0
    return m, widen0 * wx * WIDEN_SMALL * _draw(rng, est - me, n), "fallback_established_widened"


# ---- per-feed context -----------------------------------------------------------------------------------
class _Ctx:
    def __init__(self, feed, approx_policy):
        self.feed = feed
        self.approx_policy = approx_policy
        self.holm = HolidayModel(feed)
        self.pools = Pools(feed, self.holm)
        self.hist_fit = {}     # keyed by tracking Friday


_CTX = {}


def _ctx(feed, approx_policy) -> _Ctx:
    key = (feed, approx_policy)
    if key not in _CTX:
        _CTX[key] = _Ctx(feed, approx_policy)
    return _CTX[key]


def _new_entry_ratios(t, ev, holdout_unlock) -> np.ndarray:
    """History of top-20 chart debuts: weekly streams / previous week's #1 (weeks knowable before the event)."""
    try:
        w = pit.weekly_history(t, event=int(ev["event_id"]), holdout_unlock=holdout_unlock)
    except Exception:  # noqa: BLE001
        w = pit.weekly_history(t)
    w = w[w["week_end_thursday"] < ev["tracking_week_fri"]]
    w = w[w["rank"].notna() & w["streams"].notna()]
    top1 = w[w["rank"] == 1].groupby("week_end_thursday")["streams"].max().astype(float)
    nw = w[(w["weeks_on_chart"] == 1) & (w["rank"] <= 20) & ~w["rank_is_estimated"].astype(bool)]
    prev = (nw["week_end_thursday"] - 7 * DAY).map(top1)
    r = (nw["streams"].astype(float) / prev).dropna()
    return r[(r > 0) & np.isfinite(r)].to_numpy()


def _late_rate(t) -> float:
    o = data.load_outcomes()
    o = o[o["resolution_time_utc"] < t].groupby("week_key")["late_chart_flag"].max()
    return (float(o.sum()) + P_LATE_PRIOR[0]) / (len(o) + P_LATE_PRIOR[1])


def _predict_event_feed(ev, feed, g_ev, holdout_unlock, approx_policy, n_sims) -> list:
    """Raw (uncalibrated) probabilities for every grid decision of one event under one feed."""
    cx = _ctx(feed, approx_policy)
    eid = int(ev["event_id"])
    fri = ev["tracking_week_fri"]
    rank = int(ev["rank"])
    t0 = fri + DAY + pd.Timedelta(hours=12)
    is_hold = bool(ev.get("is_holdout", False))
    # features: history strictly before the tracking Friday (unlocked only when the event itself is unlocked)
    h_feat = pit.daily_history(t0, feed, event=eid, holdout_unlock=holdout_unlock, approx_policy=approx_policy)
    hist = Hist(h_feat)
    # parameters: never unlocked -> sealed weeks are stripped by the harness
    if is_hold:
        h_fit = pit.daily_history(t0, feed, approx_policy=approx_policy)
        h_fit = h_fit[h_fit["stream_date"] < fri]
        hist_fit = Hist(h_fit)
    else:
        hist_fit = hist
    T = cx.pools.tables(hist_fit, fri)
    xmas = _xmas_week(fri)
    out = []
    for dk, rows in g_ev.groupby("days_known"):
        t = rows["decision_time_utc"].iloc[0]
        sk = pit.streams_known(eid, t, feed, holdout_unlock=holdout_unlock, approx_policy=approx_policy)
        days = sorted(sk["stream_date"].unique()) if len(sk) else []
        k = 0
        while k < len(days) and pd.Timestamp(days[k]) == fri + k * DAY:
            k += 1
        k = min(k, int(dk))
        sk = sk[sk["day_index"] < k]
        listed_keys = [x for x in rows["song_key"].dropna().unique()]
        songs = pd.Index(sorted(set(hist.A.index) | set(sk["song_key"]) | set(listed_keys)))
        n = len(songs)
        wkA = np.full((n, 7), np.nan)
        wkB = np.full((n, 7), np.nan)
        unknown_hole = np.zeros(n, bool)
        if k:
            val = sk[sk["streams"].notna()]
            pvA = val.pivot_table(index="song_key", columns="day_index", values="streams", aggfunc="max")
            wkA[:, :k] = pvA.reindex(index=songs, columns=range(k)).to_numpy(float)
            daymin = np.nanmin(wkA[:, :k], axis=0)
            full = sk.groupby("day_index")["day_has_full_top200"].max().reindex(range(k)).fillna(False).to_numpy(bool)
            wkB[:, :k] = np.where(np.isnan(wkA[:, :k]), np.where(full, OFF_CHART_FRAC * daymin, np.nan)[None, :],
                                  wkA[:, :k])
            ms = sk[sk["streams"].isna()]
            for sgk, di, off, ub in zip(ms["song_key"], ms["day_index"], ms["known_off_chart"],
                                        ms["upper_bound_streams"]):
                i = songs.get_loc(sgk)
                if off:
                    wkB[i, di] = OFF_CHART_FRAC * (float(ub) if pd.notna(ub) else daymin[di])
                elif not full[di]:
                    unknown_hole[i] = True
        inw = ~np.isnan(wkA[:, :k])
        fs_in = pd.Series([fri + int(i) * DAY if a else pd.NaT for i, a in zip(inw.argmax(1), inw.any(1))],
                          index=songs) if k else pd.Series(pd.NaT, index=songs)
        fs_prev = hist.first_seen.reindex(songs)
        fs = fs_prev.where(fs_prev.notna(), fs_in)
        pj = _project(hist, fri, k, songs, wkB, fs, cx.holm)
        pj["listed"] = pj["song"].isin(listed_keys)
        pj["unknown_hole"] = unknown_hole
        has_any = (~np.isnan(wkB[:, :k])).any(1) if k else np.zeros(n, bool)
        charted = pj["song"].isin(hist.A.index[hist.A.notna().any(axis=1)]).to_numpy()
        prior_days = [fri - j * DAY for j in range(1, 8)]
        off_prior = np.array([any((s_, d_) in hist.off_explicit for d_ in prior_days) for s_ in pj["song"]], bool)
        # listed songs that never charted and are not known to be out and below the Top 200 last week:
        # k = 0 -> new-entry prior; k >= 1 (still nothing on the chart) -> below the chart
        pj["new_entry"] = pj["listed"].to_numpy() & ~has_any & ~charted & ~off_prior
        pj["proj_total"] = pj["known"] + pj["P"]
        cand = pj[pj["listed"] | pj["proj_total"].rank(ascending=False).le(TOP_CAND)].reset_index(drop=True)
        seed = zlib.crc32(f"{eid}|{feed}|{int(dk)}|{approx_policy}".encode())
        rng = np.random.default_rng(seed)
        idx_n = rng.integers(0, 1 << 30, n_sims)
        reg = "xmas" if xmas and len(T["common"][("xmas", k)]) >= 2 else "normal"
        cpool = T["common"][(reg, k)]
        c_norm = cpool[idx_n % len(cpool)] if len(cpool) else np.zeros(n_sims)
        if xmas and reg == "normal":
            c_norm = (c_norm - np.median(cpool)) * WIDEN_XMAS_COMMON + np.median(cpool) if len(cpool) else c_norm
        hpool = T["common"][("holiday", k)]
        c_hol = _draw(rng, hpool, n_sims)
        ratios = _new_entry_ratios(t, ev, holdout_unlock) if (k == 0 and cand["new_entry"].any()) else np.array([])
        prev_top = np.nanmax(hist.block(hist.B, fri - 7 * DAY, 7, hist.B.index).sum(1)) if len(hist.B) else np.nan
        floor_week = 7 * OFF_CHART_FRAC * (np.nanmin(hist.daymin.iloc[-7:]) if len(hist.daymin) else 0.0)
        tot = np.zeros((len(cand), n_sims))
        basis = []
        for i, r in cand.iterrows():
            if r["new_entry"]:
                if k == 0 and len(ratios) >= 20 and np.isfinite(prev_top):
                    tot[i] = prev_top * _draw(rng, ratios, n_sims)
                    basis.append("new_entry_prior")
                else:
                    tot[i] = floor_week
                    basis.append("no_data_below_chart")
                continue
            if not np.isfinite(r["P"]) or r["P"] <= 0:
                tot[i] = r["known"] if np.isfinite(r["known"]) and r["known"] > 0 else floor_week
                basis.append("no_projection")
                continue
            m, rr, b = _idio_draws(T, r["cls"], k, xmas, rng, n_sims)
            c = c_hol if (r["cls"] == "holiday" and len(hpool)) else c_norm
            tot[i] = r["known"] + r["P"] * np.exp(m + c + rr)
            basis.append(b)
        cand["basis"] = basis
        order = np.argsort(-tot, axis=0)
        p1 = np.bincount(order[0], minlength=len(cand)) / n_sims
        p2 = np.bincount(order[1], minlength=len(cand)) / n_sims if len(cand) > 1 else np.zeros(len(cand))
        psim = p1 if rank == 1 else p2
        cand["p_sim"] = psim
        p_new = P_NEW_UNLISTED_K0 if k == 0 else 0.0
        p_late = _late_rate(t)
        keep = (1 - p_late) * (1 - p_new)
        cmap = cand.set_index("song")
        nk = rows["song_key"].map(rows["song_key"].value_counts())
        p_raw = rows["song_key"].map(cmap["p_sim"]).fillna(0.0).to_numpy() * keep / nk.fillna(1).to_numpy()
        p_other = max(1.0 - p_raw.sum(), 0.0)
        any_hole = bool(cand.loc[cand["listed"], "unknown_hole"].any() or (cand.loc[cand["listed"], "n_holes"] > 0).any())
        lead = cand.sort_values("p_sim", ascending=False).iloc[0]
        for (_, gr), pr in zip(rows.iterrows(), p_raw):
            c = cmap.loc[gr["song_key"]] if gr["song_key"] in cmap.index else None
            out.append({"event_id": eid, "market_id": int(gr["market_id"]), "feed": feed, "days_known": int(dk),
                        "rank": rank, "week_key": ev["week_key"], "decision_time_utc": t, "k_eff": k,
                        "song_key": gr["song_key"], "p_raw": float(pr), "p_other_raw": float(p_other),
                        "p_late": p_late, "cls": None if c is None else c["cls"],
                        "basis": None if c is None else c["basis"],
                        "proj_total": np.nan if c is None else float(c["proj_total"]),
                        "known_wtd": np.nan if c is None else float(c["known"]),
                        "any_listed_hole": any_hole, "sim_top_song": lead["song"],
                        "sim_top_listed": bool(lead["listed"]), "n_pool_weeks": T["n_weeks"]})
    return out


def predict_raw(event_ids, holdout_unlock=None, approx_policy="keep", n_sims=N_SIMS, verbose=False) -> pd.DataFrame:
    """Uncalibrated simulation probabilities for every grid row of the given events (both feeds)."""
    event_ids = [int(e) for e in event_ids]
    sealed = data.holdout_event_ids()
    need_unlock = any(e in sealed for e in event_ids)
    g = grid_mod.load_grid()
    if need_unlock:
        g = pd.concat([g, grid_mod.load_grid(holdout_unlock=holdout_unlock)], ignore_index=True)
        g = g.drop_duplicates(["event_id", "market_id", "feed", "days_known"])
    g = g[g["event_id"].isin(event_ids) & g["tradable"] & g["mid"].notna()]
    out = []
    order = g.drop_duplicates("event_id").sort_values("tracking_week_fri")["event_id"].tolist()
    for i, eid in enumerate(order):
        ev = data.get_event(eid, holdout_unlock=holdout_unlock if eid in sealed else None)
        for feed in ("fast", "kworb"):
            ge = g[(g["event_id"] == eid) & (g["feed"] == feed)]
            if len(ge):
                out.extend(_predict_event_feed(ev, feed, ge, holdout_unlock if eid in sealed else None,
                                               approx_policy, n_sims))
        if verbose:
            print(f"  [{i + 1}/{len(order)}] event {eid} week {pd.Timestamp(ev['tracking_week_fri']).date()}", flush=True)
    return pd.DataFrame(out)


# ---- calibration (walk-forward temperature) -------------------------------------------------------------
def _decision_table(raw: pd.DataFrame) -> pd.DataFrame:
    """One row per (event, feed, days_known): raw probability of the realised outcome (listed winner or Other)."""
    o = data.load_outcomes()[["market_id", "won", "resolution_time_utc"]]
    x = raw.merge(o, on="market_id", how="inner")
    rows = []
    for (eid, feed, dk), d in x.groupby(["event_id", "feed", "days_known"]):
        p = np.append(d["p_raw"].to_numpy(), d["p_other_raw"].iloc[0])
        w = np.append(d["won"].to_numpy(bool), not d["won"].any())
        rows.append({"event_id": eid, "feed": feed, "days_known": dk, "week_key": d["week_key"].iloc[0],
                     "resolution_time_utc": d["resolution_time_utc"].iloc[0], "p": p, "w": int(np.argmax(w))})
    return pd.DataFrame(rows)


def _temper(p: np.ndarray, tau: float) -> np.ndarray:
    q = np.maximum(p, P_FLOOR) ** tau
    return q / q.sum()


def _fit_tau(past: pd.DataFrame) -> float:
    if past["event_id"].nunique() < TAU_MIN_EVENTS:
        return TAU_DEFAULT
    best, best_ll = TAU_DEFAULT, np.inf
    for tau in TAU_GRID:
        ll = -np.mean([np.log(_temper(p, tau)[w]) for p, w in zip(past["p"], past["w"])])
        if ll < best_ll - 1e-12:
            best, best_ll = tau, ll
    return best


def calibrate(raw: pd.DataFrame, raw_train: pd.DataFrame) -> pd.DataFrame:
    """p_model = tempered raw vector (listed + Other). tau is fitted, per feed, on training decisions of events
    that resolved before the decision time and belong to another tracking week."""
    dt = _decision_table(raw_train)
    out = []
    cache = {}
    for (eid, feed, dk), d in raw.groupby(["event_id", "feed", "days_known"], sort=False):
        t = d["decision_time_utc"].iloc[0]
        wk = d["week_key"].iloc[0]
        past = dt[(dt["feed"] == feed) & (dt["resolution_time_utc"] < t) & (dt["week_key"] != wk)]
        key = (feed, tuple(sorted(past["event_id"].unique())))
        if key not in cache:
            cache[key] = _fit_tau(past)
        tau = cache[key]
        p = _temper(np.append(d["p_raw"].to_numpy(), d["p_other_raw"].iloc[0]), tau)
        d = d.copy()
        d["p_model"] = np.clip(p[:-1], 0.0, 1.0)
        d["p_other"] = p[-1]
        d["tau"] = tau
        d["n_cal_events"] = past["event_id"].nunique()
        out.append(d)
    return pd.concat(out, ignore_index=True)


def fit(approx_policy="keep", force=False, verbose=True) -> pd.DataFrame:
    """Raw walk-forward predictions of all TRAINING events (needed by the calibration step); cached on disk."""
    # one cache per (timing scenario, approx policy): the raw predictions depend on the grid's decision times
    timing = grid_mod.active_timing()
    tag = ("" if timing == "base" else f"_{timing}") + ("" if approx_policy == "keep" else f"_{approx_policy}")
    path = RAW_TRAIN_PATH if not tag else HERE / f"raw_train{tag}.parquet"
    if path.exists() and not force:
        return pd.read_parquet(path)
    ev = data.load_events()
    raw = predict_raw(ev["event_id"].tolist(), approx_policy=approx_policy, verbose=verbose)
    raw.to_parquet(path, index=False)
    return raw


def predict(event_ids, holdout_unlock=None, approx_policy="keep") -> pd.DataFrame:
    """Walk-forward probabilities for every decision-grid row of ``event_ids`` (both feeds).

    Returns the harness format [event_id, market_id, feed, days_known, p_model] plus diagnostics (p_other = the
    probability of "Other"; p_model of an event's listed markets + p_other = 1). Sealed events need the
    harness unlock phrase; parameters (residual pools, tau, late-chart rate) still come from training weeks only.
    """
    event_ids = [int(e) for e in event_ids]
    raw_train = fit(approx_policy=approx_policy)
    train_ids = set(raw_train["event_id"])
    todo = [e for e in event_ids if e not in train_ids]
    parts = [raw_train[raw_train["event_id"].isin(event_ids)]]
    if todo:
        parts.append(predict_raw(todo, holdout_unlock=holdout_unlock, approx_policy=approx_policy))
    raw = pd.concat([p for p in parts if len(p)], ignore_index=True)
    return calibrate(raw, raw_train)


__all__ = ["predict", "predict_raw", "fit", "calibrate"]
