from common import *
EDGES = [0.0, 0.02, 0.05, 0.10, 0.30, 0.70, 0.90, 0.98, 1.0000001]
X = pd.read_parquet(HERE + "out_trades_recomputed.parquet"); X = X[X.model != "mid"]
X["bucket"] = np.clip(np.searchsorted(EDGES, X.mid.values, side="right") - 1, 0, 7)
fb = X[X.exec_source != "tape"]
print("fallback-priced trades, threshold 0.05 exec, by mid bucket (n / cost / pnl):")
print(fb[(fb.threshold == 0.05) & (fb.trigger == "exec")].groupby(["model", "feed", "bucket"]).agg(n=("pnl_usd", "size"), cost=("cost_usd", "sum"), pnl=("pnl_usd", "sum"), wins=("won", "sum")).round(1).unstack("bucket").to_string())
# quote-trigger trades whose edge at the price actually paid is below the rule threshold
q = X[X.trigger == "quote"].copy(); q["edge_at_fill"] = q.p_model - q.price
bad = q[q.edge_at_fill <= q.threshold]
print("\nquote-trigger trades with (p_model - fill price) <= threshold:")
print(bad.groupby(["model", "threshold", "feed"]).agg(n=("pnl_usd", "size"), pnl=("pnl_usd", "sum"), cost=("cost_usd", "sum")).round(1).to_string())
print("total quote pnl by model/threshold/feed for reference:"); print(q.groupby(["model", "threshold", "feed"]).pnl_usd.sum().round(1).unstack("feed").to_string())
# exec-trigger trades that would NOT have triggered on the decision-time quote
e = X[X.trigger == "exec"].copy(); e["quote"] = np.clip(e.mid + (e.price - e.mid).where(e.exec_source != "tape", np.nan), 0, 1)
g = pd.read_parquet(S + "backtest/out/decision_grid.parquet")[["event_id", "market_id", "feed", "days_known", "quote_yes_buy", "n_listed", "n_listed_with_mid", "sum_mid_listed", "mid_age_s", "mid_source"]]
e = e.merge(g, on=["event_id", "market_id", "feed", "days_known"], how="left")
e["trig_on_quote"] = (e.p_model - e.quote_yes_buy) > e.threshold
print("\nexec-trigger trades that fail the same threshold on the decision-time quote (future-price-only triggers):")
print(e[~e.trig_on_quote].groupby(["model", "threshold", "feed"]).agg(n=("pnl_usd", "size"), pnl=("pnl_usd", "sum"), cost=("cost_usd", "sum")).round(1).to_string())
print("\ntrades on rows with n_listed_with_mid < n_listed:", int((e.n_listed_with_mid < e.n_listed).sum()), " mid_source 10m:", int((e.mid_source != "1m").sum()), " max mid age", e.mid_age_s.max())
# live-book spread filter of the harness
bk = pd.concat([pd.read_parquet(f) for f in sorted(glob.glob(D + "live/books/*.parquet"))], ignore_index=True)
two = bk[(bk.book_state == "two_sided") & (~bk.is_other.astype(bool)) & (~bk.is_placeholder.astype(bool))]
tok = two.groupby("token_id").agg(mid=("mid_book", "median"), spread=("spread", "median"), fam=("family", "first"), coh=("event_coherent", "mean"), n=("spread", "size"), first=("ts_utc", "min"), last=("ts_utc", "max"), label=("label", "first")).reset_index()
tok["bucket"] = np.clip(np.searchsorted(EDGES, tok.mid.values, side="right") - 1, 0, 7)
print("\nper-token median spread by bucket: all two-sided tokens vs tokens passing the harness filter (snapshot spread <= 0.5)")
print(tok.groupby("bucket").agg(n_tok=("spread", "size"), half_spread_med=("spread", lambda s: s.median() / 2), n_wide=("spread", lambda s: (s > 0.5).sum())).to_string())
print(tok[tok.bucket.isin([3, 4])][["fam", "label", "mid", "spread", "coh", "n", "first", "last"]].to_string())
