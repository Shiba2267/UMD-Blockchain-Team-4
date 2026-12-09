"""G06 - summary of an order-book snapshot: per event and song bid / ask / spread / depth within 2c, and median spread
by price level and family.  Reads data_ext/live/books/<date>.parquet (no network).

Usage: python G06_book_summary.py [YYYY-MM-DD] [--ts first|last|<ts_utc>]   (default: today's file, first snapshot)
Writes data_ext/live/book_summary/<snapshot ts>_{songs,events,by_price_family,by_price}.csv
Spread statistics only - no model-versus-price analysis (all currently open events are in the sealed holdout).
"""
import sys, pathlib
import numpy as np, pandas as pd
sys.stdout.reconfigure(encoding="utf-8")
LIVE = pathlib.Path(__file__).resolve().parents[2] / "data_ext" / "live"
args = [a for a in sys.argv[1:] if not a.startswith("--")]
files = sorted((LIVE / "books").glob("*.parquet"))
f = LIVE / "books" / f"{args[0]}.parquet" if args else files[-1]
which = sys.argv[sys.argv.index("--ts") + 1] if "--ts" in sys.argv else "first"
b = pd.read_parquet(f)
tss = sorted(b.ts_utc.unique())
ts = tss[0] if which == "first" else tss[-1] if which == "last" else which
s = b[b.ts_utc == ts].copy()
OUT = LIVE / "book_summary"; OUT.mkdir(exist_ok=True)
tag = ts.replace(":", "").replace("-", "")
pd.set_option("display.width", 250); pd.set_option("display.max_rows", 500); pd.set_option("display.max_colwidth", 46)
print(f"file {f.name}: {len(b)} rows, {len(tss)} snapshots; using snapshot {ts}: {len(s)} tokens in {s.event_id.nunique()} events")
print("book_state:", s.book_state.value_counts().to_dict(), "| placeholders:", int(s.is_placeholder.sum()), "| other:", int(s.is_other.sum()))
print("no_book by type:", s[s.book_state == "no_book"].groupby(["is_placeholder", "is_other"]).size().to_dict())
print("tick sizes:", s.tick_size.value_counts().to_dict(), "| min order:", s.min_order_size.value_counts().to_dict())
d = s[s.book_state == "two_sided"].copy()
d["mid_minus_api"] = (d.mid_book - d.midpoint_api).abs()
print("book mid vs /midpoints: max abs diff", d.mid_minus_api.max(), "| share exact", round(float((d.mid_minus_api < 1e-9).mean()), 3))
d["spread_c"] = d.spread * 100
d["rel_spread_pct"] = d.spread / d.mid_book * 100
cols = ["family", "rank", "event_title", "label", "is_other", "best_bid", "best_ask", "spread_c", "mid_book", "bid_size", "ask_size",
        "bid_depth_2c_shares", "ask_depth_2c_shares", "bid_depth_2c_usd", "ask_depth_2c_usd", "bid_depth_mid2c_shares",
        "ask_depth_mid2c_shares", "n_bid_levels", "n_ask_levels", "last_trade_price", "gamma_volume_shares", "quality"]
songs = d.sort_values(["family", "rank", "mid_book"], ascending=[True, True, False])[["ts_utc", "event_id", "market_id"] + cols]
songs.to_csv(OUT / f"{tag}_songs.csv", index=False)
for (fam, rk), g in songs.groupby(["family", "rank"]):
    print(f"\n=== {fam} #{rk}: {g.event_title.iloc[0]}  (sum of mids {g.mid_book.sum():.3f}, sum bids {g.best_bid.sum():.3f}, sum asks {g.best_ask.sum():.3f})")
    print(g[["label", "best_bid", "best_ask", "spread_c", "bid_size", "ask_size", "bid_depth_2c_shares", "ask_depth_2c_shares",
             "bid_depth_2c_usd", "ask_depth_2c_usd", "gamma_volume_shares"]].round(3).to_string(index=False))
ev = d.groupby(["family", "rank", "event_id", "event_title"]).agg(
    n_two_sided=("label", "size"), sum_mid=("mid_book", "sum"), sum_bid=("best_bid", "sum"), sum_ask=("best_ask", "sum"),
    median_spread_c=("spread_c", "median"), max_spread_c=("spread_c", "max"),
    fav_mid=("mid_book", "max")).reset_index()
fav = d.loc[d.groupby("event_id").mid_book.idxmax(), ["event_id", "label", "spread_c", "bid_depth_2c_usd", "ask_depth_2c_usd"]]
ev = ev.merge(fav.rename(columns={"label": "fav_label", "spread_c": "fav_spread_c", "bid_depth_2c_usd": "fav_bid_depth_2c_usd",
                                  "ask_depth_2c_usd": "fav_ask_depth_2c_usd"}), on="event_id")
ev = ev.merge(s.groupby("event_id").agg(n_tokens=("label", "size"), n_no_book=("book_state", lambda x: (x == "no_book").sum())).reset_index(), on="event_id")
ev.to_csv(OUT / f"{tag}_events.csv", index=False)
print("\n=== per event"); print(ev.drop(columns=["event_id"]).round(3).to_string(index=False))
bins = [0, 0.02, 0.05, 0.10, 0.30, 0.70, 0.90, 0.98, 1.0]
d["price_level"] = pd.cut(d.mid_book, bins, right=False).astype(str)
def agg(g):
    return pd.Series(dict(n=len(g), median_spread_c=g.spread_c.median(), mean_spread_c=g.spread_c.mean(), min_spread_c=g.spread_c.min(),
                          max_spread_c=g.spread_c.max(), median_rel_spread_pct=g.rel_spread_pct.median(),
                          median_bid_depth_2c_usd=g.bid_depth_2c_usd.median(), median_ask_depth_2c_usd=g.ask_depth_2c_usd.median(),
                          median_ask_depth_2c_shares=g.ask_depth_2c_shares.median(), median_bid_depth_2c_shares=g.bid_depth_2c_shares.median()))
t1 = d.groupby(["family", "price_level"]).apply(agg, include_groups=False).reset_index()
t2 = d.groupby("price_level").apply(agg, include_groups=False).reset_index()
t3 = d.groupby("family").apply(agg, include_groups=False).reset_index()
t4 = d.groupby(["family", "rank"]).apply(agg, include_groups=False).reset_index()
t1.to_csv(OUT / f"{tag}_by_price_family.csv", index=False); t2.to_csv(OUT / f"{tag}_by_price.csv", index=False)
t4.to_csv(OUT / f"{tag}_by_family_rank.csv", index=False)
print("\n=== median spread by price level (all families)"); print(t2.round(2).to_string(index=False))
print("\n=== by family and price level"); print(t1.round(2).to_string(index=False))
print("\n=== by family"); print(t3.round(2).to_string(index=False))
print("\n=== by family and rank"); print(t4.round(2).to_string(index=False))
c = d[d.mid_book >= 0.05]
print(f"\ncontenders (mid >= 0.05): n={len(c)}, median spread {c.spread_c.median():.2f}c, mean {c.spread_c.mean():.2f}c, max {c.spread_c.max():.2f}c;"
      f" median ask depth within 2c ${c.ask_depth_2c_usd.median():.0f}, bid ${c.bid_depth_2c_usd.median():.0f}")
print(f"all two-sided: n={len(d)}, median spread {d.spread_c.median():.2f}c, mean {d.spread_c.mean():.2f}c")
