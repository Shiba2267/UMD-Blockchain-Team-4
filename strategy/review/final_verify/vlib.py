"""Independent re-implementation (no import of strategy/backtest). Reads only raw artefacts."""
import numpy as np, pandas as pd
from scipy import stats
S = "C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy/"
EPS = 1e-3
KEYS = ["event_id", "market_id", "feed", "days_known"]

def events():
    e = pd.read_csv(S + "data_ext/pm/event_master.csv")
    e = e[e.family == "spotify_global"].copy()
    for c in ["title_date", "tracking_week_fri", "tracking_week_thu", "resolution_time_utc", "first_price_time_utc"]:
        e[c] = pd.to_datetime(e[c])
    return e

def markets():
    m = pd.read_csv(S + "data_ext/pm/market_master.csv", dtype={"yes_token_id": str, "no_token_id": str})
    m = m[m.family == "spotify_global"].copy()
    for c in ["tradable_from_utc", "market_close_utc", "tracking_week_thu"]:
        m[c] = pd.to_datetime(m[c])
    return m

def tape():
    t = pd.read_parquet(S + "data_ext/pm/tape_all_roles.parquet")
    t = t[(t.family == "spotify_global")].copy()
    t["ts_utc"] = t["ts_utc"].astype("datetime64[ns]")
    return t

def ll(p, y):
    p = np.clip(np.asarray(p, float), EPS, 1 - EPS)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))

def signflip(a, n=200000, seed=1):
    a = np.asarray(a, float); a = a[a != 0]; W = len(a)
    if W == 0: return np.nan
    obs = abs(a.sum())
    if W <= 16:
        signs = ((np.arange(2 ** W)[:, None] >> np.arange(W)) & 1) * 2.0 - 1.0
        return float((np.abs(signs @ a) >= obs - 1e-12).mean())
    rng = np.random.default_rng(seed); cnt = 0
    for _ in range(n // 20000):
        s = rng.integers(0, 2, size=(20000, W)) * 2.0 - 1.0
        cnt += (np.abs(s @ a) >= obs - 1e-12).sum()
    return (cnt + 1) / (n + 1)

def cluster_ratio(df, num, den=None, kind="ratio"):
    """est, lo, hi (linearised week-cluster t), p signflip, n_weeks, n_neg; also week-mean t interval as alt."""
    w = df.groupby("week_key")
    a = w[num].sum().to_numpy(float)
    b = (w[den].sum() if den else w[num].size()).to_numpy(float)
    W = len(a); out = dict(n_weeks=W, n_neg=int((a < 0).sum()), lo=np.nan, hi=np.nan)
    if kind == "sum":
        est = a.sum(); resid = a - a.mean(); scale = 1.0
    else:
        est = a.sum() / b.sum(); resid = a - est * b; scale = abs(b.sum())
    out["est"] = est
    out["p"] = signflip(a) if W >= 2 else np.nan
    if W >= 10:
        se = np.sqrt(W / (W - 1.0) * (resid ** 2).sum()) / scale
        tq = stats.t.ppf(0.975, W - 1)
        out["lo"], out["hi"] = est - tq * se, est + tq * se
    return out

def holm(p):
    p = pd.Series(p, dtype=float); out = pd.Series(np.nan, index=p.index)
    v = p.dropna().sort_values(); m = len(v)
    if m: out.loc[v.index] = np.minimum(1.0, np.maximum.accumulate((m - np.arange(m)) * v.to_numpy()))
    return out

class Tape:
    def __init__(self, t):
        t = t[t.is_taker & t.market_id.notna()].copy()
        t["market_id"] = t["market_id"].astype("int64")
        # independent direction / price: BUY Yes or SELL No adds Yes exposure
        yd = np.where(((t.side == "BUY") & (t.outcome == "Yes")) | ((t.side == "SELL") & (t.outcome == "No")), 1, -1)
        py = np.where(t.outcome == "Yes", t.price_token, 1 - t.price_token)
        self.dir_mismatch = int((yd != t.yes_dir).sum()); self.px_mismatch = int((np.abs(py - t.price_yes) > 1e-9).sum())
        t["yd"] = yd; t["py"] = py
        t = t.sort_values("ts_utc", kind="stable")
        self.by = {k: (g.ts_utc.to_numpy("datetime64[ns]").astype("int64"), g.py.to_numpy(float), g.size_shares.to_numpy(float))
                   for k, g in t[t.yd == 1].groupby("market_id")}
    def walk(self, mid, t0, t1, limit, stake=100.0, part=0.25, fee_coef=0.0):
        rec = self.by.get(int(mid))
        if rec is None: return None
        ts, p, sh = rec
        a = np.searchsorted(ts, pd.Timestamp(t0).value, "left"); b = np.searchsorted(ts, pd.Timestamp(t1).value, "left")
        cost = shares = fee = 0.0; n = 0; first = None
        for i in range(a, b):
            if not (0 < p[i] < 1 and p[i] < limit): continue
            take = min(part * sh[i], (stake - cost) / p[i])
            if take <= 0: break
            cost += take * p[i]; shares += take; fee += take * fee_coef * p[i] * (1 - p[i]); n += 1
            if first is None: first = ts[i]
            if stake - cost <= 1e-9: break
        if cost <= 0: return None
        return dict(cost_usd=cost, shares=shares, fee_usd=fee, n_fills=n, first_fill=pd.Timestamp(first))

def simulate(x, tp, thr=0.05, coherent_col="coherent"):
    """x: grid rows merged with p_model and won. Primary rule, Yes side, quote trigger."""
    x = x[x[coherent_col] & x.mid.notna()].sort_values(["feed", "event_id", "market_id", "decision_time_utc"])
    out = []
    for (feed, eid, mk), g in x.groupby(["feed", "event_id", "market_id"], sort=False):
        for r in g.itertuples(index=False):
            limit = r.p_model - thr
            if not limit > 0 or pd.isna(r.quote_yes_buy) or not (r.quote_yes_buy < limit): continue
            f = tp.walk(mk, r.decision_time_utc, r.window_end_utc, limit, fee_coef=0.01 if r.fee_flag else 0.0)
            if f is None: continue
            win = float(r.won)
            out.append(dict(feed=feed, event_id=eid, market_id=mk, label=r.label, week_key=r.week_key, rank=r.rank,
                            fee_flag=r.fee_flag, days_known=r.days_known, decision_time_utc=r.decision_time_utc,
                            p_model=r.p_model, mid=r.mid, price=f["cost_usd"] / f["shares"], cost_usd=f["cost_usd"],
                            shares=f["shares"], fee_usd=f["fee_usd"], won=bool(r.won),
                            pnl_usd=f["shares"] * win - f["cost_usd"] - f["fee_usd"], first_fill=f["first_fill"]))
            break
    return pd.DataFrame(out)
