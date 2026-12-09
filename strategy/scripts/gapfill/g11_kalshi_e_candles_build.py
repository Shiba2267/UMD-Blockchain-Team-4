"""G11 step E - flatten the cached candlestick files into candles.parquet and print/write the summary tables (no requests).
Usage: python g11_kalshi_e_candles_build.py
"""
import sys, glob
import pandas as pd, numpy as np
from g11_kalshi_common import *

pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40)
mk = pd.read_parquet(OUT / "markets.parquet")
ev = pd.read_parquet(OUT / "events.parquet")
em = pd.read_csv(OUT / "event_map.csv", parse_dates=["tracking_week_thu", "event_date"])


def F(x):
    return np.nan if x is None else float(x)


def side(d, k):
    d = d or {}
    return F(d.get(k, d.get(k + "_dollars")))


rows, nfile, nempty = [], 0, 0
for f in glob.glob(str(RAW / "candles" / "*" / "*.json.gz")):
    j = rjson(f)
    nfile += 1
    if not j["candlesticks"]:
        nempty += 1
    for c in j["candlesticks"]:
        p, b, a = c.get("price") or {}, c.get("yes_bid") or {}, c.get("yes_ask") or {}
        rows.append((j["ticker"], c["end_period_ts"],
                     side(p, "open"), side(p, "high"), side(p, "low"), side(p, "close"), side(p, "mean"), side(p, "previous"),
                     side(b, "open"), side(b, "high"), side(b, "low"), side(b, "close"),
                     side(a, "open"), side(a, "high"), side(a, "low"), side(a, "close"),
                     F(c.get("volume", c.get("volume_fp"))), F(c.get("open_interest", c.get("open_interest_fp"))),
                     "kalshi_api_v2:" + (j["endpoint"] or "none") + "_candlesticks_60m"))
cols = ["ticker", "end_period_ts", "price_open", "price_high", "price_low", "price_close", "price_mean", "price_previous",
        "yes_bid_open", "yes_bid_high", "yes_bid_low", "yes_bid_close", "yes_ask_open", "yes_ask_high", "yes_ask_low", "yes_ask_close",
        "volume_contracts", "open_interest_contracts", "source"]
c = pd.DataFrame(rows, columns=cols).drop_duplicates(["ticker", "end_period_ts"])
c["end_period_ts"] = pd.to_datetime(c.end_period_ts, unit="s", utc=True)
meta = mk[["ticker", "event_ticker", "series_ticker", "family", "chart_rank", "frequency", "scope", "label", "won", "close_time",
           "event_date", "chart_date", "stream_date", "tracking_week_thu", "holdout"]]
c = c.merge(meta, on="ticker", how="left")
c["two_sided"] = (c.yes_bid_close > 0) & (c.yes_ask_close < 1) & c.yes_bid_close.notna() & c.yes_ask_close.notna()
c["mid_close"] = np.where(c.two_sided, (c.yes_bid_close + c.yes_ask_close) / 2, np.nan)
c["spread_close"] = np.where(c.two_sided, c.yes_ask_close - c.yes_bid_close, np.nan)
c["after_close"] = (c.end_period_ts - pd.Timedelta(hours=1)) >= c.close_time
# quality: quote state at the bar close (bid 0.00 = no bid, ask 1.00 = no ask), crossed/locked books flagged
qs = np.where(c.yes_bid_close.isna() | c.yes_ask_close.isna(), "no_quote",
     np.where(c.yes_ask_close < c.yes_bid_close, "crossed_quote",
     np.where(c.two_sided, "ok", np.where((c.yes_bid_close > 0) | (c.yes_ask_close < 1), "one_sided_quote", "empty_book"))))
c["quality"] = qs
c = c.drop(columns=["close_time"]).sort_values(["series_ticker", "event_ticker", "ticker", "end_period_ts"]).reset_index(drop=True)
c = c[["ticker", "event_ticker", "series_ticker", "family", "chart_rank", "frequency", "scope", "label", "won", "end_period_ts",
       "event_date", "chart_date", "stream_date", "tracking_week_thu", "holdout"] + cols[2:18] +
      ["mid_close", "spread_close", "two_sided", "after_close", "source", "quality"]]
c.to_parquet(OUT / "candles.parquet", index=False)
need = set(mk[mk.volume_contracts > 0].ticker)
have = {pathlib.Path(f).name[:-8] for f in glob.glob(str(RAW / "candles" / "*" / "*.json.gz"))}
print(f"candle files {nfile} (empty {nempty}) | markets with volume>0: {len(need)} | with a file: {len(need & have)} | with >=1 candle: {c[c.ticker.isin(need)].ticker.nunique()}")
print("candles.parquet", c.shape, c.end_period_ts.min(), c.end_period_ts.max())
print(c.quality.value_counts().to_string())

T = OUT / "tables"; T.mkdir(exist_ok=True)
# 1. events per series
usd = (c.assign(usd=c.volume_contracts * c.price_mean).groupby("event_ticker").usd.sum()).rename("volume_usd_from_candles")
e2 = ev.merge(usd, on="event_ticker", how="left")
e2["volume_usd_from_candles"] = e2.volume_usd_from_candles.fillna(0)
s1 = e2.groupby("series_ticker").agg(
    family=("family", "first"), chart_rank=("chart_rank", "first"), frequency=("frequency", "first"), scope=("scope", "first"),
    events=("event_ticker", "size"), settled=("status", lambda x: int((x == "settled").sum())), first_date=("event_date", "min"), last_date=("event_date", "max"),
    markets=("n_markets", "sum"), events_traded=("volume_contracts", lambda x: int((x > 0).sum())),
    median_event_volume_contracts=("volume_contracts", "median"), mean_event_volume_contracts=("volume_contracts", "mean"),
    total_volume_contracts=("volume_contracts", "sum"), median_event_volume_usd=("volume_usd_from_candles", "median"),
    total_volume_usd=("volume_usd_from_candles", "sum"),
    no_listed_winner=("quality", lambda x: int(x.str.contains("no_listed_winner").sum())),
    holdout_events=("holdout", "sum")).reset_index().sort_values(["scope", "series_ticker"], ascending=[False, True])
s1.to_csv(T / "g11_series_summary.csv", index=False)
print("\n== events per series =="); print(s1.to_string(index=False))
# by year for the weekly core series
core_w = ["KXTOPSONG", "KXHOT100", "KXBILLBOARDRUNNERUPSONG", "KXSPOTIFYW"]
y = e2[e2.series_ticker.isin(core_w)].assign(year=lambda d: d.event_date.dt.year).groupby(["series_ticker", "year"]).agg(
    events=("event_ticker", "size"), median_volume_contracts=("volume_contracts", "median"), median_volume_usd=("volume_usd_from_candles", "median")).reset_index()
y.to_csv(T / "g11_weekly_core_by_year.csv", index=False)
print("\n== weekly core series by year =="); print(y.to_string(index=False))

# 2. spread by price level (bars before market close, non-holdout)
BINS = [0, 0.05, 0.2, 0.4, 0.6, 0.8, 0.95, 1.0001]
LAB = ["0.00-0.05", "0.05-0.20", "0.20-0.40", "0.40-0.60", "0.60-0.80", "0.80-0.95", "0.95-1.00"]
groups = {"weekly_billboard_#1 (KXTOPSONG+KXHOT100)": ["KXTOPSONG", "KXHOT100"], "weekly_billboard_#2 (KXBILLBOARDRUNNERUPSONG)": ["KXBILLBOARDRUNNERUPSONG"],
          "weekly_spotify_us_#1 (KXSPOTIFYW)": ["KXSPOTIFYW"], "daily_spotify_us_#1 (KXSPOTIFYD)": ["KXSPOTIFYD"],
          "daily_spotify_us_#2 (KXSPOTIFY2D)": ["KXSPOTIFY2D"], "daily_spotify_global_#1 (KXSPOTIFYGLOBALD)": ["KXSPOTIFYGLOBALD"]}
out = []
live = c[~c.after_close & ~c.holdout.fillna(False)]
for gname, ser in groups.items():
    x = live[live.series_ticker.isin(ser)]
    if x.empty:
        continue
    # A: two-sided bars, bucket = quote midpoint at bar close
    a = x[x.two_sided & (x.spread_close >= 0)]
    for lab, g in a.groupby(pd.cut(a.mid_close, BINS, labels=LAB, right=False), observed=True):
        out.append(dict(group=gname, basis="two_sided_bars_by_mid", price_level=lab, bars=len(g), markets=g.ticker.nunique(), events=g.event_ticker.nunique(),
                        median_spread=g.spread_close.median(), mean_spread=g.spread_close.mean(), p25_spread=g.spread_close.quantile(.25), p75_spread=g.spread_close.quantile(.75)))
    # B: all bars with a last traded price, bucket = last trade (close, else previous); missing side counted as bid 0 / ask 1
    b = x.assign(last=x.price_close.fillna(x.price_previous))
    b = b[b["last"].notna() & b.yes_bid_close.notna() & b.yes_ask_close.notna()]
    b = b.assign(sp=b.yes_ask_close - b.yes_bid_close)
    for lab, g in b.groupby(pd.cut(b["last"], BINS, labels=LAB, right=False), observed=True):
        out.append(dict(group=gname, basis="all_bars_by_last_trade", price_level=lab, bars=len(g), markets=g.ticker.nunique(), events=g.event_ticker.nunique(),
                        median_spread=g.sp.median(), mean_spread=g.sp.mean(), p25_spread=g.sp.quantile(.25), p75_spread=g.sp.quantile(.75),
                        share_two_sided=g.two_sided.mean()))
    # C: two-sided bars only, bucket = last trade (avoids the 0.01/0.99 placeholder books landing in the 0.40-0.60 mid bucket)
    b2 = b[b.two_sided]
    for lab, g in b2.groupby(pd.cut(b2["last"], BINS, labels=LAB, right=False), observed=True):
        out.append(dict(group=gname, basis="two_sided_bars_by_last_trade", price_level=lab, bars=len(g), markets=g.ticker.nunique(), events=g.event_ticker.nunique(),
                        median_spread=g.sp.median(), mean_spread=g.sp.mean(), p25_spread=g.sp.quantile(.25), p75_spread=g.sp.quantile(.75)))
    # D: bars in which a trade happened and the book was two-sided at the bar close, bucket = mean trade price of the bar
    b3 = x[(x.volume_contracts > 0) & x.two_sided & x.price_mean.notna()]
    for lab, g in b3.groupby(pd.cut(b3.price_mean, BINS, labels=LAB, right=False), observed=True):
        out.append(dict(group=gname, basis="traded_two_sided_bars_by_trade_price", price_level=lab, bars=len(g), markets=g.ticker.nunique(), events=g.event_ticker.nunique(),
                        median_spread=g.spread_close.median(), mean_spread=g.spread_close.mean(), p25_spread=g.spread_close.quantile(.25), p75_spread=g.spread_close.quantile(.75)))
    out.append(dict(group=gname, basis="all_bars", price_level="all", bars=len(x), markets=x.ticker.nunique(), events=x.event_ticker.nunique(),
                    median_spread=a.spread_close.median(), mean_spread=a.spread_close.mean(), share_two_sided=x.two_sided.mean()))
sp = pd.DataFrame(out)
sp.to_csv(T / "g11_spread_by_price_level.csv", index=False)
print("\n== bid/ask spread by price level (bars ending before market close; holdout excluded) ==")
print(sp.round(4).to_string(index=False))

# 3. chart weeks that predate Polymarket
w = em[em.series_ticker.isin(core_w) & ~em.quality.str.contains("variant_question", na=False)].copy()
w["k"] = w.series_ticker.replace({"KXHOT100": "KXTOPSONG"})
w3 = w.groupby(["family", "chart_rank"]).agg(
    kalshi_events=("event_ticker", "size"), kalshi_weeks=("tracking_week_thu", "nunique"), first_week_thu=("tracking_week_thu", "min"), last_week_thu=("tracking_week_thu", "max"),
    weeks_matched_to_polymarket=("pm_event_id", lambda x: int(x.notna().sum())),
    weeks_predating_polymarket=("predates_polymarket", "sum"),
    predating_settled_with_listed_winner=("predates_polymarket", lambda x: int((x & w.loc[x.index, "status"].eq("settled") & ~w.loc[x.index, "quality"].str.contains("no_listed_winner")).sum())),
    predating_with_volume=("predates_polymarket", lambda x: int((x & (w.loc[x.index, "volume_contracts"] > 0)).sum())),
    pm_first_week_thu=("pm_first_week_thu", "first")).reset_index()
w3.to_csv(T / "g11_weeks_predating_polymarket.csv", index=False)
print("\n== weekly chart weeks on Kalshi vs Polymarket =="); print(w3.to_string(index=False))
pre = w[w.predates_polymarket]
print("distinct (family, rank, week) keys predating Polymarket:", len(pre.drop_duplicates(["family", "chart_rank", "tracking_week_thu"])),
      "| distinct chart weeks (any rank):", pre.drop_duplicates(["family", "tracking_week_thu"]).shape[0])
nomatch = w[~w.predates_polymarket & w.pm_event_id.isna()]
print("Kalshi weekly events inside the Polymarket era with no Polymarket event:", len(nomatch)); print(nomatch[["event_ticker", "tracking_week_thu", "status"]].to_string(index=False))
d = em[em.frequency.eq("daily") & em.series_ticker.isin(["KXSPOTIFYD", "KXSPOTIFY2D", "KXSPOTIFYGLOBALD"])]
print("\n== daily Spotify series =="); print(d.groupby("series_ticker").agg(days=("event_ticker", "size"), weeks=("tracking_week_thu", "nunique"),
      days_inside_pm_week=("pm_related_weekly_rank1_event_id", lambda x: int(x.notna().sum())), first=("event_date", "min"), last=("event_date", "max")).to_string())

# 4. reconciliation: candle volume vs the market's reported lifetime volume
v = c.groupby("ticker").volume_contracts.sum().rename("candle_volume")
r = mk[mk.volume_contracts > 0][["ticker", "series_ticker", "volume_contracts", "status"]].merge(v, on="ticker", how="left")
r["ratio"] = r.candle_volume / r.volume_contracts
r["state"] = np.where(r.candle_volume.isna(), "no_candles", np.where((r.ratio - 1).abs() <= 0.01, "match_1pct", np.where(r.ratio < 0.99, "candles_lower", "candles_higher")))
rec = r.groupby(["series_ticker", "state"]).size().unstack(fill_value=0)
rec.to_csv(T / "g11_candle_volume_reconciliation.csv")
print("\n== candle volume vs market volume (markets with volume > 0) =="); print(rec.to_string())
print("all series:", r.state.value_counts().to_dict(), "| sum candle volume / sum market volume:", round(r.candle_volume.sum() / r.volume_contracts.sum(), 4))
