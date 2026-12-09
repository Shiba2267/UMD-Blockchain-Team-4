import sys; sys.path.insert(0, "C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy/review/final_verify")
from vlib import *
pd.set_option("display.width", 300); pd.set_option("display.max_columns", 60)
e = events(); m = markets(); hold = set(e[e.is_holdout].event_id)
won = m[["market_id", "won"]].copy(); won = won[won.won.notna()]; won["won"] = won.won.astype(str) == "True"
t = tape(); tp = Tape(t[~t.event_id.isin(hold)])
tk = t[t.is_taker]; print("spotify_global fill rows", len(t), "taker rows", len(tk), "taker notional", round(tk.usd.sum()), "train taker notional", round(tk[~tk.event_id.isin(hold)].usd.sum()))
p10 = pd.read_parquet(S + "data_ext/pm/prices_10m_all.parquet"); p10 = p10[p10.family == "spotify_global"]; print("10m rows", len(p10), p10.ts_utc.min(), p10.ts_utc.max())
for mod in ["m1_projection", "m2_dynamics", "m3_market_blend"]:
    for tim in ["d30", "d60", "late"]:
        g = pd.read_parquet(S + f"backtest/out/decision_grid_{tim}.parquet"); p = pd.read_parquet(S + f"models/{mod}/preds_variants/preds_{tim}_keep.parquet")
        x = g.merge(p[KEYS + ["p_model"]], on=KEYS).merge(won, on="market_id"); T = simulate(x, tp); d = T[T.feed == "kworb"]
        post = d[d.week_key >= "2026-04-16"]
        print(f"{mod} {tim} kworb: n={len(d)} pnl={d.pnl_usd.sum():+.2f} on {d.cost_usd.sum():.2f} | post-fee n={len(post)} won={int(post.won.sum())} pnl={post.pnl_usd.sum():+.2f} on {post.cost_usd.sum():.2f} | top: {d.loc[d.pnl_usd.idxmax(), ['label','week_key','decision_time_utc','price','cost_usd','pnl_usd']].tolist()}")
c = pd.read_csv(S + "backtest/out/comparisons_log.csv"); v1 = c[c.harness_version == "v1"]
import json
v1 = v1.assign(thr=v1.rule.map(lambda r: json.loads(r).get("threshold")), trig=v1.rule.map(lambda r: json.loads(r).get("trigger_on")))
print(v1[(v1.thr == 0.05)][["model_name", "feed", "trig", "n_trades", "pnl_usd", "notes"]].to_string())
print(pd.read_csv(S + "report/tables/t10_review_before_after.csv").to_string())
