"""Future-perturbation test. For one decision (event, feed, days_known) at time T: everything not knowable at T
is scrambled (daily streams with stream_date+lag > T, weekly charts with week_end+2d > T, labels of events resolved
at/after T, markets first priced after T, grid rows with decision time > T). A leak-free model must return the same
probabilities for that decision as in the control run (no scrambling).
usage: python c02_future_perturb.py <model> <event_id> <feed> <dk> <control|perturb>"""
import sys, time, importlib.util
ROOT = r"C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy"
sys.path.insert(0, ROOT)
import numpy as np, pandas as pd
from backtest import data, pit, grid as grid_mod

model, eid, feed, dk, mode = sys.argv[1], int(sys.argv[2]), sys.argv[3], int(sys.argv[4]), sys.argv[5]
g0 = pd.read_parquet(ROOT + "/backtest/out/decision_grid.parquet")
assert not g0["event_id"].isin(data.holdout_event_ids()).any()
row = g0[(g0.event_id == eid) & (g0.feed == feed) & (g0.days_known == dk)]
assert len(row), "no grid rows"
T = row["decision_time_utc"].iloc[0]
print("T =", T, "mode", mode, flush=True)
rng = np.random.default_rng(12345)

if mode == "perturb":
    d0 = data._raw_daily_song()
    d = d0.copy()
    fut = (d["stream_date"] + pit.FEED_LAG[feed] > T).to_numpy()
    for c in ("streams", "streams_kworb_published", "upper_bound_streams", "streams_sum_distinct_ids"):
        v = d[c].astype("float64").to_numpy(copy=True, na_value=np.nan)
        v[fut] = np.round(v[fut] * rng.uniform(0.2, 5.0, fut.sum()))
        d[c] = pd.array(np.where(np.isnan(v), pd.NA, v), dtype="object")
        d[c] = pd.to_numeric(d[c], errors="coerce").astype("Int64") if c == "streams" else pd.to_numeric(d[c], errors="coerce")
    d.loc[fut, "known_off_chart"] = rng.random(fut.sum()) < 0.5
    d.loc[fut, "day_has_full_top200"] = rng.random(fut.sum()) < 0.5
    drop = fut & (rng.random(len(d)) < 0.3)
    d = d[~drop].reset_index(drop=True)
    print("daily rows scrambled", int(fut.sum()), "dropped", int(drop.sum()), flush=True)
    data._raw_daily_song = lambda: d
    _ow = data._raw_weekly
    _wc = {}
    def raw_weekly(which="weekly_global"):
        if which not in _wc:
            w = _ow(which).copy()
            f = (w["week_end_thursday"] + pit.WEEKLY_LAG > T).to_numpy()
            s = w["streams"].astype("float64").to_numpy(copy=True, na_value=np.nan); s[f] = np.round(s[f] * rng.uniform(0.2, 5.0, f.sum()))
            w["streams"] = pd.to_numeric(pd.Series(s), errors="coerce").astype("Int64").to_numpy()
            w = w[~(f & (rng.random(len(w)) < 0.3))].reset_index(drop=True)
            _wc[which] = w
        return _wc[which]
    data._raw_weekly = raw_weekly
    _oe, _om = data.load_events, data.load_markets
    def load_events(*a, **k):
        ev = _oe(*a, **k)
        f = ~(ev["resolution_time_utc"] < T)
        ev.loc[f, "late_chart_flag"] = True; ev.loc[f, "other_won"] = True
        ev.loc[f, "winner_label"] = "SCRAMBLED"; ev.loc[f, "winner_market_id"] = -1
        return ev
    def load_markets(*a, **k):
        m = _om(*a, **k)
        ev = _oe(include_holdout=True, include_unresolved=True, include_void=True)
        futid = set(ev.loc[~(ev["resolution_time_utc"] < T), "event_id"])
        f = m["event_id"].isin(futid).to_numpy()
        r2 = np.random.default_rng(777)
        w = m["won"].astype("object").to_numpy(copy=True); w[f] = r2.random(f.sum()) < 0.5
        m["won"] = pd.array(w, dtype="boolean")
        m = m[~(m["tradable_from_utc"] > T)].reset_index(drop=True)      # markets not yet listed at T do not exist
        return m
    data.load_events, data.load_markets = load_events, load_markets
    g = g0.copy()
    f = (g["decision_time_utc"] > T).to_numpy()
    g.loc[f, "mid"] = np.clip(g.loc[f, "mid"] * rng.uniform(0.2, 3.0, f.sum()), 0.001, 0.999)
    g.loc[f, "coherent"] = rng.random(f.sum()) < 0.5
    for c in ("exec_yes_buy", "quote_yes_buy", "sum_mid_listed"):
        g.loc[f, c] = g.loc[f, c] * rng.uniform(0.5, 1.5, f.sum())
else:
    g = g0.copy()
grid_mod.load_grid = lambda *a, **k: g.copy()

spec = importlib.util.spec_from_file_location("mdl", f"{ROOT}/models/{model}/model.py")
mdl = importlib.util.module_from_spec(spec); spec.loader.exec_module(mdl)
t0 = time.time()
if model == "m1_projection":
    raw = mdl.predict_raw([eid])
    rt = pd.read_parquet(f"{ROOT}/models/{model}/raw_train.parquet")
    if mode == "perturb":      # scramble stored raw predictions of events not resolved before T (other weeks)
        o = data.load_events()
        futid = set(o.loc[~(o["resolution_time_utc"] < T), "event_id"]) - {eid}
        f = rt["event_id"].isin(futid).to_numpy()
        rt.loc[f, "p_raw"] = rng.random(f.sum()); rt.loc[f, "p_other_raw"] = rng.random(f.sum())
    res = mdl.calibrate(raw, rt)
else:
    res = mdl.predict([eid])
print("seconds", round(time.time() - t0, 1), flush=True)
res = res[(res.feed == feed) & (res.days_known == dk)]
keep = [c for c in ["event_id", "market_id", "feed", "days_known", "p_model", "p_raw", "p_other", "tau"] if c in res.columns]
res[keep].to_parquet(f"{ROOT}/review/leakage/out/perturb_{model}_{eid}_{feed}_{dk}_{mode}.parquet", index=False)
st = pd.read_parquet(f"{ROOT}/models/{model}/preds.parquet")
st = st[(st.event_id == eid) & (st.feed == feed) & (st.days_known == dk)][["market_id", "p_model"]].rename(columns={"p_model": "p_stored"})
x = res.merge(st, on="market_id", how="outer")
print("rows", len(x), "max |p_model - stored| =", float((x.p_model - x.p_stored).abs().max()))
