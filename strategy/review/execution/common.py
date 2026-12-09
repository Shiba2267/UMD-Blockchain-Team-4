"""Independent loaders for the execution review. Reads raw files; drops holdout events FIRST (title_date > 2026-11-13)."""
import glob, os
import numpy as np, pandas as pd
S = "C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy/"
D = S + "data_ext/"
HERE = S + "review/execution/"
pd.set_option("display.width", 260); pd.set_option("display.max_columns", 80); pd.set_option("display.max_rows", 300)

def ts(s):
    return pd.to_datetime(s, errors="coerce", utc=True).dt.tz_localize(None).astype("datetime64[ns]")

def events():
    em = pd.read_csv(D + "pm/event_master.csv")
    em = em[em.family == "spotify_global"].copy()
    em["title_date"] = pd.to_datetime(em["title_date"])
    em = em[(em.title_date <= pd.Timestamp("2026-11-13")) & (em.status == "resolved")]
    assert not em.is_holdout.astype(bool).any()
    for c in ["resolution_time_utc", "first_price_time_utc", "tracking_week_fri", "tracking_week_thu", "open_time_utc", "other_deadline_utc"]:
        em[c] = ts(em[c])
    return em.reset_index(drop=True)

def markets(ev):
    ma = pd.read_parquet(D + "pm/markets_all.parquet")
    ma = ma[ma.event_id.isin(ev.event_id)].copy()
    return ma

def tape(ev):
    tp = pd.read_parquet(D + "pm/tape_all_roles.parquet")
    tp = tp[tp.event_id.isin(ev.event_id)].copy()
    tp["ts_utc"] = tp["ts_utc"].astype("datetime64[ns]")
    # independent Yes-equivalent price and direction
    tp["py"] = np.where(tp.outcome == "Yes", tp.price_token, 1 - tp.price_token)
    tp["ydir"] = np.where(((tp.side == "BUY") & (tp.outcome == "Yes")) | ((tp.side == "SELL") & (tp.outcome == "No")), 1, -1)
    return tp.sort_values("ts_utc").reset_index(drop=True)

def prices1m(ev):
    p = pd.read_parquet(D + "pm/prices_1m/spotify_global.parquet", columns=["market_id", "event_id", "ts_utc", "yes_mid"])
    p = p[p.event_id.isin(ev.event_id)].copy()
    p["ts_utc"] = p["ts_utc"].astype("datetime64[ns]")
    return p.sort_values("ts_utc").reset_index(drop=True)

def all_trades():
    """Every simulated trade file written by the harness baselines and the three models."""
    fr = []
    def add(path, model, trig=None, th=None):
        if not os.path.exists(path): return
        d = pd.read_csv(path)
        if d.empty: return
        d["model"] = model
        if trig is not None: d["trigger"] = trig
        if th is not None: d["threshold"] = th
        d["file"] = os.path.relpath(path, S)
        fr.append(d)
    add(S + "backtest/out/baseline_rank_rule_trades.csv", "rank_rule", "exec", 0.05)
    add(S + "backtest/out/baseline_rank_rule_quote_trades.csv", "rank_rule", "quote", 0.05)
    add(S + "backtest/out/baseline_mid_trades.csv", "mid", "exec", 0.05)
    for trig in ("exec", "quote"):
        for th in ("0.03", "0.05", "0.08", "0.12"):
            add(S + f"models/m1_projection/out/trades_{trig}_{th}.csv", "m1", trig, float(th))
            add(S + f"models/m2_dynamics/out/trades_{trig}_{th[2:]}.csv", "m2", trig, float(th))
    add(S + "models/m3_market_blend/trades_all_runs.csv", "m3")
    t = pd.concat(fr, ignore_index=True)
    t["decision_time_utc"] = pd.to_datetime(t["decision_time_utc"]).astype("datetime64[ns]")
    return t
