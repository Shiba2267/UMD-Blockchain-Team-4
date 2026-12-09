"""m3_market_blend - market-relative calibrated model (conditional logit over listed songs + "Other").

For one event at one decision time the outcomes are the songs listed at that time plus "Other" (unlisted winner,
late chart, or a song Polymarket lists later). Score of outcome i:

    s_i = b * L_i + b_incoh * incoh * L_i + g_z * z_i + g_zd * zd_i + g_miss * miss_i + g_debut * debut_i
          + g_incoh_z * incoh * z_i                                   (listed song)
    s_O = c + g_z * z_O + g_zd * zd_O + g_incoh_z * incoh * z_O       ("Other" = best unlisted song)
    p   = softmax(s)        -> probabilities of one event sum to 1 (listed + Other) by construction

L_i     = log(mid_i) on a coherent book (sum of listed mids 0.90-1.10), log(mid_i / sum mids) otherwise; mid clipped
          to [0.001, 0.999].
z_i     = "margin to holding the market's rank" of the run-rate projected week total, in units of the historical
          projection error sigma_k for k known days (clipped to [-4, 4]); rank 1: log(V_i / best rival);
          rank 2: min(log(best rival / V_i), log(V_i / second-best rival)). Rivals = full chart, listed or not.
zd_i    = (same margin on the plain week-to-date sum - projected margin) / sigma_k: lets the fit move between the
          week-to-date leader and the run-rate (last-day) projection. 0 when no in-week day is known.
miss_i  = 1 when the song has an unknown day (no value and no off-chart bound): z, zd set to 0 (missing != zero).
debut_i = song has a Friday value but no value in the 7 days before the tracking Friday, times (7-k)/7.
incoh   = book not coherent.

Six features beyond the mid (b_incoh, g_z, g_zd, g_miss, g_debut, g_incoh_z), all fixed a priori; prior
(b=1, c=log 0.025, rest 0) = "normalised mid with 2.5% Other"; ridge penalty LAMBDA * |theta - prior|^2 on the summed
negative log likelihood (LAMBDA fixed a priori, not tuned).

Walk-forward: parameters used at decision time t of event E are fitted on training (non-holdout) events with
resolution_time < t, whose tracking week ended before E's tracking Friday. Holdout events are never fitted on.
All in-week streams come from backtest.pit.streams_known; history from backtest.pit.daily_history.

    from model import predict
    preds = predict(event_ids)                      # training events
    preds = predict(holdout_ids, holdout_unlock=...)  # holdout phase only, unchanged code
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from backtest import data, pit, grid as grid_mod  # noqa: E402

KEYS = ["event_id", "market_id", "feed", "days_known"]
FEATS = ["L", "incoh_L", "z", "zd", "miss", "debut", "incoh_z", "is_other"]
PRIOR = np.array([1.0, 0, 0, 0, 0, 0, 0, np.log(0.025)])
VARIANTS = {"mid_only": [0, 7], "mid_book": [0, 1, 7], "full": list(range(8))}
LAMBDA = 10.0          # fixed a priori ("regularise hard"); prior sd of a coefficient about 0.22
ZCLIP = 4.0
SIGMA_FLOOR = 0.01
SIGMA_WEEKS = 26       # past weeks used for the projection-error scale
SIGMA_DEFAULT = {k: 0.01 + 0.15 * np.sqrt((7 - k) / 7) for k in range(7)}  # only when < 10 past errors
MID_LO, MID_HI = 1e-3, 1 - 1e-3


# --------------------------------------------------------------------------------------------------
# stream features
# --------------------------------------------------------------------------------------------------
def _fill_values(d: pd.DataFrame) -> pd.Series:
    """streams, or the off-chart upper bound on rows known to be below the daily Top 200; NA = unknown."""
    v = d["streams"].astype("float64")
    ub = d["upper_bound_streams"].astype("float64") if "upper_bound_streams" in d.columns else np.nan
    off = d["known_off_chart"].fillna(False).astype(bool) if "known_off_chart" in d.columns else False
    return v.where(v.notna(), pd.Series(ub, index=d.index).where(off))


def _pivot(d: pd.DataFrame) -> pd.DataFrame:
    d = d.assign(v=_fill_values(d)).dropna(subset=["v", "song_key"])
    if d.empty:
        return pd.DataFrame()
    return d.pivot_table(index="song_key", columns="stream_date", values="v", aggfunc="max")


def _dow_factors(H: pd.DataFrame, fri: pd.Timestamp) -> np.ndarray:
    """Chart-wide day-of-week factor (index 0 = Monday) from the 28 days before ``fri``: mean daily sum of the
    50 largest songs. Ones when fewer than 14 days are available."""
    cols = [c for c in H.columns if fri - pd.Timedelta(days=28) <= c < fri]
    if len(cols) < 14:
        return np.ones(7)
    tot = {c: np.sort(H[c].dropna().to_numpy())[-50:].sum() for c in cols}
    s = pd.Series(tot)
    f = s.groupby(s.index.dayofweek).mean().reindex(range(7))
    if f.isna().any() or (f <= 0).any():
        return np.ones(7)
    return f.to_numpy()


def _project(W: pd.DataFrame, fri: pd.Timestamp, k: int, dow: np.ndarray) -> pd.DataFrame:
    """W: songs x the k known in-week days (complete rows only). Returns wtd, proj."""
    wtd = W.sum(axis=1)
    last_day = fri + pd.Timedelta(days=k - 1)
    rem = sum(dow[(fri + pd.Timedelta(days=j)).dayofweek] for j in range(k, 7)) / dow[last_day.dayofweek]
    return pd.DataFrame({"wtd": wtd, "proj": wtd + W[last_day] * rem})


def _margins(V: pd.Series, rank: int) -> pd.Series:
    """log margin to holding ``rank`` (1 or 2) for each song of V (positive = holds it)."""
    V = V.dropna()
    V = V[V > 0].sort_values(ascending=False)
    lv = np.log(V.to_numpy())
    n = len(lv)
    m = np.full(n, np.nan)
    for i in range(n):
        others = np.delete(lv[:4], i) if i < 4 else lv[:3]
        if rank == 1:
            m[i] = lv[i] - others[0] if len(others) else ZCLIP
        else:
            if len(others) == 0:
                m[i] = -ZCLIP
            elif len(others) == 1:
                m[i] = others[0] - lv[i]
            else:
                m[i] = min(others[0] - lv[i], lv[i] - others[1])
    return pd.Series(m, index=V.index)


_SIG_CACHE: dict = {}


def _week_errors(H: pd.DataFrame, F: pd.Timestamp, key) -> dict | None:
    """Projection errors of one past week starting Friday F: {k: array of pair errors} for the top 5 songs."""
    if key in _SIG_CACHE:
        return _SIG_CACHE[key]
    days = [F + pd.Timedelta(days=j) for j in range(7)]
    out = None
    if all(d in H.columns for d in days):
        W = H[days].dropna()
        if len(W) >= 5:
            fin = W.sum(axis=1).sort_values(ascending=False)
            top = fin.index[:5]
            dow = _dow_factors(H, F)
            out = {}
            lf = np.log(fin[top].to_numpy())
            iu = np.triu_indices(5, 1)
            true = (lf[:, None] - lf[None, :])[iu]
            for k in range(1, 7):
                p = np.log(_project(W.loc[top, days[:k]], F, k, dow)["proj"].to_numpy())
                out[k] = (p[:, None] - p[None, :])[iu] - true
            prev = [F - pd.Timedelta(days=j) for j in range(7, 0, -1)]
            if all(d in H.columns for d in prev):
                pv = H.loc[top, prev]
                ok = pv.notna().all(axis=1).to_numpy()
                p = np.log(pv.sum(axis=1).where(ok).to_numpy())
                e = ((p[:, None] - p[None, :])[iu] - true)
                out[0] = e[~np.isnan(e)]
    _SIG_CACHE[key] = out
    return out


def _sigmas(H: pd.DataFrame, fri: pd.Timestamp, feed: str, approx_policy: str) -> dict:
    errs = {k: [] for k in range(7)}
    if not H.empty:
        for n in range(1, SIGMA_WEEKS + 1):
            F = fri - pd.Timedelta(days=7 * n)
            e = _week_errors(H, F, (feed, approx_policy, F))
            if e:
                for k, v in e.items():
                    errs[k].append(v)
    sig = {}
    for k in range(7):
        v = np.concatenate(errs[k]) if errs[k] else np.array([])
        sig[k] = max(SIGMA_FLOOR, float(np.sqrt(np.mean(v ** 2)))) if len(v) >= 10 else SIGMA_DEFAULT[k]
    return sig


def _event_features(eid: int, rows: pd.DataFrame, feed: str, holdout_unlock, approx_policy: str) -> pd.DataFrame:
    """Feature rows (listed markets + one Other row per days_known) for one event and feed."""
    ev = data.get_event(eid, holdout_unlock=holdout_unlock)
    fri = ev["tracking_week_fri"]
    rank = int(ev["rank"])
    t0 = fri + pd.Timedelta(days=1, hours=12)        # every in-grid decision time is >= this
    h = pit.daily_history(t0, feed, event=eid, start=fri - pd.Timedelta(days=7 * (SIGMA_WEEKS + 5) + 1),
                          holdout_unlock=holdout_unlock, approx_policy=approx_policy)
    H = _pivot(h)
    sig = _sigmas(H, fri, feed, approx_policy)
    dow = _dow_factors(H, fri) if not H.empty else np.ones(7)
    prev = [fri - pd.Timedelta(days=j) for j in range(7, 0, -1)]
    prev_in = [d for d in prev if (not H.empty) and d in H.columns]
    out = []
    for dk, r in rows.groupby("days_known", sort=True):
        t = r["decision_time_utc"].iloc[0]
        listed = set(r["song_key"].dropna())
        if dk == 0:
            if len(prev_in) == 7:
                W = H[prev_in].dropna()
                vals = pd.DataFrame({"wtd": W.sum(axis=1), "proj": W.sum(axis=1)})
            else:
                vals = pd.DataFrame(columns=["wtd", "proj"])
            fri_songs = set()
        else:
            sk = pit.streams_known(eid, t, feed, holdout_unlock=holdout_unlock, approx_policy=approx_policy)
            P = _pivot(sk)
            days = [fri + pd.Timedelta(days=j) for j in range(dk)]
            if P.empty or not all(d in P.columns for d in days):
                vals = pd.DataFrame(columns=["wtd", "proj"])
                fri_songs = set()
            else:
                W = P[days].dropna()
                vals = _project(W, fri, dk, dow) if len(W) else pd.DataFrame(columns=["wtd", "proj"])
                fri_songs = set(P.index[P[days[0]].notna()])
        s = sig[int(dk)]
        if len(vals):
            mp = _margins(vals["proj"], rank)
            mw = _margins(vals["wtd"], rank)
            z = (mp / s).clip(-ZCLIP, ZCLIP)
            zd = ((mw - mp) / s).clip(-ZCLIP, ZCLIP) if dk > 0 else mp * 0.0
        else:
            z = zd = pd.Series(dtype=float)
        if dk > 0 and len(prev_in) == 7:
            had_prev = set(H.index[H[prev_in].notna().any(axis=1)])
            debut = {k_ for k_ in fri_songs if k_ not in had_prev}
        else:
            debut = set()
        incoh = float(not bool(r["coherent"].iloc[0]))
        mid = r["mid"].clip(MID_LO, MID_HI).to_numpy(float)
        S = mid.sum() if incoh else 1.0
        sk_ = r["song_key"]
        zi = sk_.map(z).to_numpy(float)
        zdi = sk_.map(zd).to_numpy(float)
        miss = np.isnan(zi).astype(float)
        zi, zdi = np.nan_to_num(zi), np.nan_to_num(zdi)
        o = r[KEYS + ["rank", "week_key", "song_key", "mid", "coherent", "decision_time_utc"]].copy()
        o["L"] = np.log(mid / S)
        o["incoh_L"] = incoh * o["L"]
        o["z"], o["zd"], o["miss"] = zi, zdi, miss
        o["debut"] = sk_.isin(debut).to_numpy(float) * (7 - dk) / 7.0
        o["incoh_z"] = incoh * zi
        o["is_other"] = 0.0
        o["sigma_k"] = s
        unl = z[~z.index.isin(listed)] if len(z) else z
        if len(unl):
            best = unl.idxmax()
            zo, zdo = float(unl[best]), float(zd[best])
        else:
            best, zo, zdo = None, -ZCLIP, 0.0
        oth = {"event_id": eid, "market_id": -1, "feed": feed, "days_known": dk, "rank": rank,
               "week_key": r["week_key"].iloc[0], "song_key": best, "mid": np.nan,
               "coherent": bool(r["coherent"].iloc[0]), "decision_time_utc": t, "L": 0.0, "incoh_L": 0.0, "z": zo,
               "zd": zdo, "miss": 0.0, "debut": 0.0, "incoh_z": incoh * zo, "is_other": 1.0, "sigma_k": s}
        out.append(pd.concat([o, pd.DataFrame([oth])], ignore_index=True))
    return pd.concat(out, ignore_index=True)


_FEAT_CACHE: dict = {}


def build_features(event_ids, holdout_unlock=None, approx_policy: str = "keep", g: pd.DataFrame | None = None,
                   verbose: bool = False) -> pd.DataFrame:
    """Features for every tradable grid row of the events (both feeds) + one Other row per choice set."""
    if g is None:
        g = grid_mod.load_grid(holdout_unlock=holdout_unlock) if holdout_unlock else grid_mod.load_grid()
    g = g[g["tradable"] & g["mid"].notna() & g["event_id"].isin(list(event_ids))]
    out = []
    for (eid, feed), rows in g.groupby(["event_id", "feed"], sort=False):
        key = (int(eid), feed, approx_policy)
        if key not in _FEAT_CACHE:
            _FEAT_CACHE[key] = _event_features(int(eid), rows, feed, holdout_unlock, approx_policy)
            if verbose:
                print("features", key, len(_FEAT_CACHE[key]), flush=True)
        out.append(_FEAT_CACHE[key])
    return pd.concat(out, ignore_index=True) if out else pd.DataFrame()


# --------------------------------------------------------------------------------------------------
# conditional logit with ridge towards the prior
# --------------------------------------------------------------------------------------------------
def _pack(f: pd.DataFrame, labels: dict | None):
    """Padded arrays: X [sets, alts, P], mask, y (index of the winning alternative; Other when no listed winner)."""
    f = f.sort_values(["event_id", "feed", "days_known", "is_other"], kind="stable")
    gid = f.groupby(["event_id", "feed", "days_known"], sort=False).ngroup().to_numpy()
    pos = f.groupby(gid).cumcount().to_numpy()
    n, a = gid.max() + 1, pos.max() + 1
    X = np.zeros((n, a, len(FEATS)))
    M = np.zeros((n, a), bool)
    X[gid, pos] = f[FEATS].to_numpy(float)
    M[gid, pos] = True
    y = None
    if labels is not None:
        won = f["market_id"].map(labels).fillna(False).to_numpy(bool)
        any_won = np.zeros(n, bool)
        np.logical_or.at(any_won, gid, won)
        won = won | ((f["is_other"].to_numpy() == 1) & ~any_won[gid])
        y = np.zeros(n, int)
        y[gid[won]] = pos[won]
    return f, X, M, y, gid, pos


def _probs(theta, X, M):
    s = X @ theta
    s = np.where(M, s, -np.inf)
    s = s - s.max(axis=1, keepdims=True)
    e = np.exp(s)
    return e / e.sum(axis=1, keepdims=True)


def fit(f: pd.DataFrame, labels: dict, variant: str = "full", lam: float = LAMBDA) -> np.ndarray:
    theta0 = PRIOR.copy()
    if f.empty:
        return theta0
    free = np.array(VARIANTS[variant])
    _, X, M, y, _, _ = _pack(f, labels)
    Y = np.zeros(M.shape)
    Y[np.arange(len(y)), y] = 1.0

    def obj(v):
        th = theta0.copy()
        th[free] = v
        p = _probs(th, X, M)
        nll = -np.log(np.clip(p[np.arange(len(y)), y], 1e-300, None)).sum()
        grad = ((p - Y)[:, :, None] * X).sum(axis=(0, 1))
        d = th - theta0
        return nll + lam * d @ d, (grad + 2 * lam * d)[free]

    r = minimize(obj, theta0[free], jac=True, method="L-BFGS-B")
    th = theta0.copy()
    th[free] = r.x
    return th


def apply(f: pd.DataFrame, theta: np.ndarray) -> pd.DataFrame:
    f2, X, M, _, gid, pos = _pack(f, None)
    f2 = f2.copy()
    f2["p_model"] = _probs(theta, X, M)[gid, pos]
    return f2


# --------------------------------------------------------------------------------------------------
# public entry point
# --------------------------------------------------------------------------------------------------
def predict(event_ids, holdout_unlock=None, variant: str = "full", approx_policy: str = "keep",
            lam: float = LAMBDA, return_params: bool = False, verbose: bool = False):
    """Walk-forward probabilities for every tradable grid row of ``event_ids`` (both feeds, all days_known).

    Parameters are fitted on TRAINING (non-holdout) events only: for a decision time t of event E, on events with
    resolution_time_utc < t whose tracking week ended before E's tracking Friday. For holdout events (holdout phase
    only; pass the harness unlock phrase so pit / grid release their features) the same rule applies, so the
    parameters come from training weeks only and holdout labels are never read.

    Returns [event_id, market_id, feed, days_known, p_model, p_other, n_train_events, + features]; the listed
    p_model of one (event, feed, days_known) plus p_other sum to 1.
    """
    event_ids = [int(e) for e in event_ids]
    tr_ev = data.load_events()                       # training events only (loader strips the holdout)
    tr_ev = tr_ev[~tr_ev["is_holdout"]]
    labels = data.load_outcomes().set_index("market_id")["won"].astype(bool).to_dict()
    f_train = build_features(tr_ev["event_id"].tolist(), approx_policy=approx_policy, verbose=verbose)
    train_set = set(tr_ev["event_id"])
    targets_tr = [e for e in event_ids if e in train_set]
    targets_ho = [e for e in event_ids if e not in train_set]
    parts = []
    if targets_tr:
        parts.append(f_train[f_train["event_id"].isin(targets_tr)])
    if targets_ho:
        parts.append(build_features(targets_ho, holdout_unlock=holdout_unlock, approx_policy=approx_policy,
                                    verbose=verbose))
    f_tgt = pd.concat(parts, ignore_index=True)
    all_ev = pd.concat([tr_ev, data.load_events(include_holdout=True, holdout_unlock=holdout_unlock,
                                                include_unresolved=True)]).drop_duplicates("event_id")
    fri_of = all_ev.set_index("event_id")["tracking_week_fri"].to_dict()
    fits: dict = {}
    out, params = [], []
    for (eid, feed, dk), rows in f_tgt.groupby(["event_id", "feed", "days_known"], sort=False):
        t = rows["decision_time_utc"].iloc[0]
        ok = tr_ev[(tr_ev["resolution_time_utc"] < t) & (tr_ev["tracking_week_thu"] < fri_of[eid])]
        ids = frozenset(ok["event_id"])
        key = (feed, ids)
        if key not in fits:
            ft = f_train[(f_train["feed"] == feed) & f_train["event_id"].isin(ids)]
            fits[key] = fit(ft, labels, variant, lam)
        th = fits[key]
        r = apply(rows, th)
        r["p_other"] = float(r.loc[r["is_other"] == 1, "p_model"].iloc[0])
        r["n_train_events"] = len(ids)
        out.append(r[r["is_other"] == 0])
        params.append({"event_id": eid, "feed": feed, "days_known": dk, "n_train_events": len(ids),
                       **dict(zip(FEATS, th))})
    res = pd.concat(out, ignore_index=True)
    res["market_id"] = res["market_id"].astype("int64")
    cols = KEYS + ["p_model", "p_other", "n_train_events", "rank", "week_key", "mid", "coherent", "sigma_k"] + FEATS
    res = res[cols].drop(columns=["is_other"])
    if return_params:
        return res, pd.DataFrame(params)
    return res


def final_params(variant: str = "full", lam: float = LAMBDA) -> pd.DataFrame:
    """Parameters fitted on ALL training events, per feed (what a holdout event late enough will use)."""
    tr_ev = data.load_events()
    labels = data.load_outcomes().set_index("market_id")["won"].astype(bool).to_dict()
    f = build_features(tr_ev["event_id"].tolist())
    return pd.DataFrame([{"feed": fd, **dict(zip(FEATS, fit(f[f["feed"] == fd], labels, variant, lam)))}
                         for fd in ("fast", "kworb")])
