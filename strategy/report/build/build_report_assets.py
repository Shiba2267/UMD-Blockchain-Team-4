"""Build every table (report/tables/*.csv) and figure (report/figures/*.png) cited by report/REPORT.md.

    python report/build/build_report_assets.py          (cwd = strategy/)

Reads only stored outputs: backtest/out, models/*/results, models/*/preds.parquet, report/holdout (written by the
one frozen holdout run), data_ext masters. It makes no evaluate() call, appends nothing to comparisons_log.csv and
never opens the sealed loaders with the unlock phrase: holdout numbers are copied from report/holdout/*.csv.
The only recomputation is the per-week log-loss split of the TRAINING predictions (table t06), which is checked
against the harness's pooled values."""
import sys, json
from pathlib import Path
import numpy as np, pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
OUT = ROOT / "backtest" / "out"
TAB = ROOT / "report" / "tables"; FIG = ROOT / "report" / "figures"; HO = ROOT / "report" / "holdout"
TAB.mkdir(exist_ok=True); FIG.mkdir(exist_ok=True)
EPS = 1e-3
MODELS = ["baseline_rank_rule", "m1_projection", "m2_dynamics", "m3_market_blend"]
NAME = {"baseline_mid": "market mid", "baseline_rank_rule": "rank rule", "m1_projection": "m1 projection",
        "m2_dynamics": "m2 dynamics", "m3_market_blend": "m3 market blend"}
COL = {"baseline_rank_rule": "#666666", "m1_projection": "#257de0", "m2_dynamics": "#f47230",
       "m3_market_blend": "#00b894"}
FEEDCOL = {"fast": "#f2a600", "kworb": "#6a4ce2", "both": "#191919"}
INK, INK2, GRID = "#191919", "#666666", "#e4e4e4"
plt.rcParams.update({"font.size": 10, "axes.edgecolor": INK2, "axes.labelcolor": INK2, "xtick.color": INK2,
                     "ytick.color": INK2, "text.color": INK, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8, "axes.axisbelow": True,
                     "text.parse_math": False, "figure.dpi": 150, "savefig.dpi": 150, "savefig.bbox": "tight", "legend.frameon": False,
                     "axes.titlesize": 11, "axes.titleweight": "bold", "axes.titlelocation": "left"})
facts = {}


def usd(v):
    return f"{'+' if v >= 0 else '-'}${abs(v):.0f}"


def save(fig, name):
    fig.savefig(FIG / name, facecolor="white"); plt.close(fig); print("fig", name)


def base(df):
    return df[(df.timing == "base") & (df.policy == "keep") & (df.variant.isna())]


# ---------------------------------------------------------------- t01 data sources
em = pd.read_csv(ROOT / "data_ext/pm/event_master.csv")
sg = em[em.family == "spotify_global"].copy()
mm = pd.read_csv(ROOT / "data_ext/pm/market_master.csv", low_memory=False)
pr = pd.read_parquet(ROOT / "data_ext/pm/prices_10m_all.parquet", columns=["family", "ts_utc", "is_holdout"])
tp = pd.read_parquet(ROOT / "data_ext/pm/tape_all_roles.parquet", columns=["family", "ts_utc", "usd", "is_taker"])
ds = pd.read_parquet(ROOT / "data_ext/spotify/global_daily_song.parquet", columns=["stream_date", "song_key", "flag"])
wk = pd.read_parquet(ROOT / "data_ext/spotify/weekly_top200_global.parquet", columns=["week_end_thursday", "region"])
lh = pd.read_parquet(ROOT / "data_ext/history/spotify_weekly_2023_2025.parquet", columns=["week_end_thursday", "region"])
hol = pd.read_parquet(ROOT / "data_ext/holiday/spotify_daily_prior_seasons.parquet", columns=["stream_date", "season", "region"])
bk = pd.concat([pd.read_parquet(p, columns=["ts_utc", "family"]) for p in sorted((ROOT / "data_ext/live/books").glob("*.parquet"))])
xw = pd.read_csv(ROOT / "data_ext/xwalk/market_to_song.csv", low_memory=False)
sgp, sgt = pr[pr.family == "spotify_global"], tp[tp.family == "spotify_global"]
res = sg[sg.status == "resolved"]
flagshare = ds.flag.value_counts(normalize=True).round(4).to_dict()
rows = [
    ("Polymarket events (Spotify Global #1 and #2)", "data_ext/pm/event_master.csv",
     f"{len(sg)} events: {int((~sg.is_holdout & (sg.status=='resolved')).sum())} resolved training events "
     f"({int((~sg.is_holdout & (sg.status=='resolved') & (sg['rank']==1)).sum())} #1, {int((~sg.is_holdout & (sg.status=='resolved') & (sg['rank']==2)).sum())} #2), "
     f"{int(sg.is_holdout.sum())} holdout ({int((sg.is_holdout & (sg.status=='resolved')).sum())} resolved, {int((sg.is_holdout & (sg.status=='open')).sum())} open), "
     f"{int(sg.status.str.startswith('stub').sum())} void stubs", f"title dates {sg.title_date.min()} to {sg.title_date.max()}",
     "Gamma API; outcome, tracking week, fee flag, late-chart flag per event"),
    ("Polymarket 10-minute midpoints", "data_ext/pm/prices_10m_all.parquet",
     f"{len(sgp):,} rows for Spotify Global ({len(pr):,} all families)", f"{sgp.ts_utc.min()} to {sgp.ts_utc.max()}",
     "order-book midpoints, not trade prices; 1-minute mids in pm/prices_1m/"),
    ("Polymarket trade tape", "data_ext/pm/tape_all_roles.parquet",
     f"{len(sgt):,} fill rows for Spotify Global, taker notional ${sgt.loc[sgt.is_taker, 'usd'].sum():,.0f}",
     f"{sgt.ts_utc.min()} to {sgt.ts_utc.max()}", "every fill with a taker flag; the only historical evidence of executable prices"),
    ("Spotify Global daily streams per song", "data_ext/spotify/global_daily_song.parquet",
     f"{len(ds):,} song-days, {ds.song_key.nunique():,} songs, {ds.stream_date.nunique()} days; cell flags: " + ", ".join(f"{k} {v:.1%}" for k, v in flagshare.items()),
     f"{ds.stream_date.min()} to {ds.stream_date.max()}", "kworb mirror + official files + repairs; keyed by stream date, not by publication time"),
    ("Spotify Global weekly Top 200 (truth)", "data_ext/spotify/weekly_top200_global.parquet",
     f"{len(wk):,} rows, {wk.week_end_thursday.nunique()} weeks", f"weeks ending {wk.week_end_thursday.min()} to {wk.week_end_thursday.max()}", "independent label source for the weekly winner"),
    ("Long weekly history", "data_ext/history/spotify_weekly_2023_2025.parquet",
     f"{len(lh):,} rows, {lh.week_end_thursday.nunique()} weeks", f"weeks ending {lh.week_end_thursday.min()} to {lh.week_end_thursday.max()}", "priors only; ends before the first event"),
    ("Prior holiday seasons (daily)", "data_ext/holiday/spotify_daily_prior_seasons.parquet",
     f"{len(hol):,} rows, seasons {sorted(hol.season.unique().tolist())}", f"{hol.stream_date.min()} to {hol.stream_date.max()}", "holiday ramp profile for m1 and m2; sparse"),
    ("Market-to-song crosswalk", "data_ext/xwalk/market_to_song.csv", f"{len(xw):,} named markets mapped to a song key (all three music families)", "", "hand-reviewed 2026-12-01"),
    ("Order-book snapshots", "data_ext/live/books/", f"{len(bk):,} token snapshots on {bk.ts_utc.astype(str).str[:10].nunique()} days", f"{str(bk.ts_utc.min())[:16]} to {str(bk.ts_utc.max())[:16]}",
     "forward only; used for the spread table (Billboard and Spotify US books only)"),
]
pd.DataFrame(rows, columns=["dataset", "file", "coverage", "period", "note"]).to_csv(TAB / "t01_data_sources.csv", index=False)
tr_ev = sg[(~sg.is_holdout) & (sg.status == "resolved")]
facts["train_events"] = len(tr_ev); facts["train_weeks"] = tr_ev.tracking_week_thu.nunique()
facts["train_other"] = int(tr_ev.other_won.sum()); facts["train_late_chart"] = int(tr_ev.late_chart_flag.fillna(False).astype(bool).sum())
facts["train_fee_events"] = int(tr_ev.fee_flag.sum())
facts["train_taker_usd"] = float(tr_ev.taker_usd.sum()); facts["train_contested_usd_median_post"] = float(tr_ev[tr_ev.fee_flag].contested_taker_usd.median())
facts["train_contested_usd_median_pre"] = float(tr_ev[~tr_ev.fee_flag].contested_taker_usd.median())
facts["top2_events"] = tr_ev.nlargest(2, "taker_usd")[["event_id", "event_title", "taker_usd"]].to_dict("records")

# ---------------------------------------------------------------- t02 coherent-book coverage (training grid)
g = pd.read_parquet(OUT / "decision_grid.parquet")
assert not g.is_holdout.any()
ev_n = g.groupby("rank").event_id.nunique().to_dict(); n_all = g.event_id.nunique()
cov = g.groupby(["feed", "days_known", "event_id"]).coherent.first().reset_index()
c2 = cov.groupby(["feed", "days_known"]).agg(events_with_price=("event_id", "nunique"), events_coherent=("coherent", "sum")).reset_index()
c2["events_total"] = n_all; c2["share_coherent"] = c2.events_coherent / n_all
c2.to_csv(TAB / "t02_coherent_coverage.csv", index=False)
facts["grid_rows"] = len(g); facts["grid_coherent_rows"] = int(g.coherent.sum()); facts["grid_events"] = n_all
fig, ax = plt.subplots(figsize=(6.4, 3.4))
for feed in ("fast", "kworb"):
    d = c2[c2.feed == feed]
    ax.plot(d.days_known, 100 * d.share_coherent, color=FEEDCOL[feed], lw=2, marker="o", ms=6, label=f"{feed} feed decision time")
ax.set_ylim(0, 100); ax.set_xlabel("stream days known at the decision time (0 = Saturday 12:00 UTC, before any print)")
ax.set_ylabel("% of the 64 training events"); ax.set_title("Share of events with a coherent book (listed Yes mids sum to 0.90-1.10)")
ax.legend(loc="lower right")
save(fig, "fig1_coherent_coverage.png")

# ---------------------------------------------------------------- t03 audit: leader vs price
a = pd.read_csv(OUT / "baseline_audit_section3.csv")
a.to_csv(TAB / "t03_audit_leader_vs_price.csv", index=False)
fig, ax = plt.subplots(figsize=(6.8, 3.6))
lagcol = {"D+1 15:00": "#f2a600", "D+1 20:00": "#6a4ce2", "D+2 00:00": "#00b894"}
for i, (lag, d) in enumerate(a.groupby("lag", sort=False)):
    x = d.days_known + (i - 1) * 0.2
    ax.errorbar(x, d.edge_c, yerr=[d.edge_c - d.ci_lo_c, d.ci_hi_c - d.edge_c], fmt="o", ms=6, color=lagcol[lag], ecolor=lagcol[lag], elinewidth=1.5, capsize=0, label=f"price taken {lag} UTC")
ax.axhline(0, color=INK, lw=1)
ax.set_xlabel("stream days known (1 = Friday only)"); ax.set_ylabel("edge of buying the leader, cents per share")
ax.set_title("Audit: the streams leader versus the market mid, #1 events, coherent books\n(point = mean edge, bar = 95% bootstrap interval; 17-45 events per cell)")
ax.legend(loc="upper right")
save(fig, "fig2_audit_leader_edge.png")

# ---------------------------------------------------------------- t04 forecast, training
pm_all = {m: pd.read_csv(ROOT / f"models/{m}/results/prob_metrics_all.csv") for m in MODELS + ["baseline_mid"]}
keep_cols = ["feed", "segment", "timing", "policy", "n_rows", "n_events", "n_weeks", "logloss_model", "logloss_mid", "logloss_diff",
             "logloss_diff_lo", "logloss_diff_hi", "p_value", "p_holm", "n_weeks_model_better", "logloss_diff_loo_week_min",
             "logloss_diff_loo_week_max", "brier_model", "brier_mid", "brier_diff", "is_primary"]
rows = []
for m in MODELS + ["baseline_mid"]:
    d = pm_all[m]
    d = d[(d.rows == "coherent") & (d["slice"] == "pooled") & (d.variant.isna())]
    d = d[((d.timing == "base") & (d.policy == "keep")) | ((d.segment == "all"))]
    d = d[keep_cols].copy(); d.insert(0, "model", m); rows.append(d)
t04 = pd.concat(rows); t04.to_csv(TAB / "t04_train_forecast_vs_mid.csv", index=False)
b4 = t04[(t04.timing == "base") & (t04.policy == "keep") & (t04.segment == "all")]
fig, ax = plt.subplots(figsize=(7.0, 3.9))
order = ["baseline_rank_rule", "m1_projection", "m2_dynamics", "m3_market_blend"]
yt, yl = [], []
for i, m in enumerate(order):
    for j, feed in enumerate(("both", "fast", "kworb")):
        r = b4[(b4.model == m) & (b4.feed == feed)].iloc[0]
        y = -(i * 4 + j)
        ax.errorbar(r.logloss_diff, y, xerr=[[r.logloss_diff - r.logloss_diff_lo], [r.logloss_diff_hi - r.logloss_diff]], fmt="o" if feed == "both" else "s",
                    ms=8 if feed == "both" else 5, color=COL[m], ecolor=COL[m], elinewidth=2.2 if feed == "both" else 1.2, alpha=1 if feed == "both" else 0.75)
        yt.append(y); yl.append(f"{NAME[m]} - " + {"both": "both feeds (primary)", "fast": "fast feed (upper bound)", "kworb": "kworb feed"}[feed])
        ax.annotate(f"{r.logloss_diff:+.4f}", (r.logloss_diff_hi, y), xytext=(6, 0), textcoords="offset points", va="center", fontsize=8, color=INK2)
ax.axvline(0, color=INK, lw=1); ax.set_yticks(yt); ax.set_yticklabels(yl, fontsize=8.5); ax.grid(axis="y", visible=False)
ax.set_xlabel("log loss of the model minus log loss of the market mid (negative = model better)")
ax.set_title("Training: no model is distinguishable from the market mid\n(coherent rows, 48 weeks, 95% week-cluster interval)")
save(fig, "fig3_train_forecast_vs_mid.png")

# ---------------------------------------------------------------- t05/t06 per-week split (training, recomputed)
from backtest import data as bdata
oc = bdata.load_outcomes()[["market_id", "won"]]
keys = ["event_id", "market_id", "feed", "days_known"]
wrows, chk = [], []
for m in ["m1_projection", "m2_dynamics", "m3_market_blend", "baseline_rank_rule"]:
    p = pd.read_parquet(ROOT / f"models/{m}/preds.parquet")[keys + ["p_model"]]
    x = g.merge(p, on=keys, how="inner").merge(oc, on="market_id", how="inner")
    x = x[x.coherent & x.tradable & x.mid.notna()].copy()
    y = x.won.astype(float)
    for c, s in (("ll_model", "p_model"), ("ll_mid", "mid")):
        q = x[s].clip(EPS, 1 - EPS); x[c] = -(y * np.log(q) + (1 - y) * np.log(1 - q))
    x["d"] = x.ll_model - x.ll_mid
    for feed, df in list(x.groupby("feed")) + [("both", x)]:
        ref = b4[(b4.model == m) & (b4.feed == feed)].iloc[0]
        chk.append({"model": m, "feed": feed, "n_rows": len(df), "recomputed_diff": df.d.mean(), "harness_diff": ref.logloss_diff, "harness_n_rows": ref.n_rows})
        w = df.groupby("week_key").agg(n_rows=("d", "size"), sum_d=("d", "sum"), ll_model=("ll_model", "mean"), ll_mid=("ll_mid", "mean")).reset_index()
        w["week_mean_diff"] = w.ll_model - w.ll_mid; w["contribution_to_pooled_diff"] = w.sum_d / len(df)
        w.insert(0, "feed", feed); w.insert(0, "model", m); wrows.append(w.drop(columns="sum_d"))
chk = pd.DataFrame(chk); chk["abs_gap"] = (chk.recomputed_diff - chk.harness_diff).abs()
chk.to_csv(TAB / "t05_recompute_check.csv", index=False); print(chk.to_string())
assert chk.abs_gap.max() < 5e-6 and (chk.n_rows == chk.harness_n_rows).all()
t06 = pd.concat(wrows); t06["week_key"] = pd.to_datetime(t06.week_key).dt.date.astype(str); t06.to_csv(TAB / "t06_train_weekly_logloss_split.csv", index=False)
fig, axes = plt.subplots(3, 1, figsize=(7.4, 6.4), sharex=True)
for ax, m in zip(axes, ["m1_projection", "m2_dynamics", "m3_market_blend"]):
    d = t06[(t06.model == m) & (t06.feed == "both")].sort_values("week_key").reset_index(drop=True)
    ax.bar(range(len(d)), d.contribution_to_pooled_diff, color=COL[m], width=0.75)
    ax.axhline(0, color=INK, lw=1)
    tot = d.contribution_to_pooled_diff.sum(); nb = int((d.week_mean_diff < 0).sum())
    ax.set_title(f"{NAME[m]}: pooled difference {tot:+.4f}; better than the mid in {nb} of {len(d)} weeks", fontsize=10)
    for _, r in d.reindex(d.contribution_to_pooled_diff.abs().nlargest(2).index).iterrows():
        ax.annotate(r.week_key, (r.name, r.contribution_to_pooled_diff), xytext=(5, 0), textcoords="offset points", fontsize=8, va="center", color=INK2)
    ax.grid(axis="x", visible=False)
    facts[f"weekly_{m}"] = {"n_better": nb, "n_weeks": len(d), "top2": d.reindex(d.contribution_to_pooled_diff.abs().nlargest(2).index)[["week_key", "contribution_to_pooled_diff"]].to_dict("records")}
ticks = list(range(0, len(d), 6)); axes[-1].set_xticks(ticks); axes[-1].set_xticklabels([d.week_key[i] for i in ticks], fontsize=8)
axes[-1].set_xlabel("tracking week (ending Thursday)"); axes[1].set_ylabel("week's contribution to the pooled log-loss difference")
fig.suptitle("Training: which weeks drive the forecast comparison\n(both feeds, coherent rows; the bars of a panel sum to its pooled difference)", x=0.02, y=0.995, ha="left", fontsize=11, fontweight="bold")
fig.tight_layout(rect=(0, 0, 1, 0.985))
save(fig, "fig6_train_weekly_split.png")

# ---------------------------------------------------------------- t07 trading, training
ts_all = {m: pd.read_csv(ROOT / f"models/{m}/results/trade_summary_all.csv") for m in MODELS + ["baseline_mid"]}
tcols = ["feed", "timing", "policy", "rule_name", "threshold", "segment", "n_trades", "n_weeks", "n_wins", "win_rate_cp_lo", "win_rate_cp_hi", "cost_usd",
         "median_cost_usd", "fee_usd", "pnl_usd", "pnl_usd_lo", "pnl_usd_hi", "pnl_usd_loo_week_min", "pnl_usd_loo_week_max", "pnl_per_dollar",
         "pnl_per_dollar_lo", "pnl_per_dollar_hi", "p_value", "p_holm", "is_primary", "dropped"]
SEG = ["all", "ex_largest_market", "ex_largest_week", "ex_top2_events", "ex_2_most_influential_weeks", "ex_week_2026-10-08", "ex_holiday_2025",
       "pre_2026-04-10", "post_2026-04-10", "ex_repricing_after_decision", "rank=1", "rank=2"]
rows = []
for m in MODELS + ["baseline_mid"]:
    d = ts_all[m]; d = d[(d.threshold == 0.05) & d.variant.isna() & d.segment.isin(SEG) & d.rule_name.isin(["primary", "quote_fallback", "primary_after_first_print_fill"])]
    d = d[tcols].copy(); d.insert(0, "model", m); rows.append(d)
t07 = pd.concat(rows); t07.to_csv(TAB / "t07_train_trading_primary_rule.csv", index=False)
prim = t07[(t07.rule_name == "primary") & (t07.policy == "keep")]
pb = prim[prim.timing == "base"]
show = pb[pb.segment.isin(["all", "ex_largest_market"])][["model", "feed", "segment", "n_trades", "n_weeks", "n_wins", "cost_usd", "pnl_usd", "pnl_usd_lo", "pnl_usd_hi", "pnl_per_dollar", "pnl_per_dollar_lo", "pnl_per_dollar_hi", "p_value", "p_holm", "median_cost_usd", "dropped"]]
print(show.to_string())
x3 = pb[(pb.segment == "all") & pb.model.isin(["m1_projection", "m2_dynamics", "m3_market_blend"])]
facts["capacity_stake_range_usd"] = [float(x3.cost_usd.min()), float(x3.cost_usd.max())]
facts["median_stake_range_usd"] = [float(x3.median_cost_usd.min()), float(x3.median_cost_usd.max())]
fig, axes = plt.subplots(1, 2, figsize=(10.5, 4.0), sharey=True)
for ax, feed in zip(axes, ("kworb", "fast")):
    for i, m in enumerate(order):
        ra = pb[(pb.model == m) & (pb.feed == feed) & (pb.segment == "all")].iloc[0]
        rx = pb[(pb.model == m) & (pb.feed == feed) & (pb.segment == "ex_largest_market")]
        ax.bar(i - 0.2, ra.pnl_usd, width=0.38, color=COL[m]);
        ax.annotate(f"{usd(ra.pnl_usd)} on ${ra.cost_usd:.0f}\n{int(ra.n_trades)} trades", (i - 0.25, max(ra.pnl_usd, 0)), xytext=(0, 3), textcoords="offset points", ha="center", fontsize=7.5, color=INK2)
        if len(rx):
            rx = rx.iloc[0]; ax.bar(i + 0.2, rx.pnl_usd, width=0.38, color=COL[m], alpha=0.35, hatch="///", edgecolor="white")
            ax.annotate(usd(rx.pnl_usd), (i + 0.3, max(rx.pnl_usd, 0)), xytext=(0, 3), textcoords="offset points", ha="center", fontsize=7.5, color=INK2)
    ax.axhline(0, color=INK, lw=1); ax.set_xticks(range(4)); ax.set_xticklabels([NAME[m].replace(" ", "\n", 1) for m in order], fontsize=8.5)
    ax.set_title({"kworb": "kworb feed (pre-declared primary cell)", "fast": "fast feed (upper bound, release time never observed)"}[feed], fontsize=9.5)
    ax.grid(axis="x", visible=False); ax.set_ylim(-80, 470)
axes[0].set_ylabel("total P&L, training year, US dollars")
from matplotlib.patches import Patch
axes[1].legend(handles=[Patch(color="#888888", label="all positions"), Patch(facecolor="#888888", alpha=0.35, hatch="///", edgecolor="white", label="without the largest market")], loc="upper right", fontsize=8)
fig.suptitle("Training: simulated P&L of the primary rule (threshold 0.05, tape fills only, 25% participation, $100 cap)", x=0.02, y=0.995, ha="left", fontsize=10.5, fontweight="bold")
fig.tight_layout(rect=(0, 0, 1, 0.97))
save(fig, "fig4_train_trading_pnl.png")

# individual primary-rule positions
rows = []
for m in MODELS:
    d = pd.read_csv(ROOT / f"models/{m}/results/trades_all.csv")
    d = d[(d.rule_name == "primary") & (d.threshold == 0.05) & (d.timing == "base") & (d.policy == "keep") & d.variant.isna()]
    d = d[["feed", "event_id", "market_id", "rank", "label", "week_key", "fee_flag", "days_known", "decision_time_utc", "p_model", "mid", "quote", "limit_price", "price", "n_fills", "cost_usd", "shares", "fee_usd", "won", "pnl_usd", "jump_after"]].copy()
    d.insert(0, "model", m); rows.append(d)
t08 = pd.concat(rows); t08.to_csv(TAB / "t08_train_positions_primary_rule.csv", index=False, encoding="utf-8")

# ---------------------------------------------------------------- t09 timing sensitivity
tim = prim[(prim.segment == "all")][["model", "feed", "timing", "n_trades", "n_weeks", "n_wins", "cost_usd", "pnl_usd", "pnl_usd_lo", "pnl_usd_hi", "pnl_per_dollar", "pnl_per_dollar_lo", "pnl_per_dollar_hi", "p_value", "p_holm"]]
ft = t04[(t04.segment == "all")][["model", "feed", "timing", "policy", "n_rows", "logloss_diff", "logloss_diff_lo", "logloss_diff_hi", "p_value"]]
tim.to_csv(TAB / "t09a_train_timing_trading.csv", index=False); ft.to_csv(TAB / "t09b_train_timing_forecast.csv", index=False)
lab = {"base": "14:30", "d30": "15:00", "d60": "15:30", "late": "17:00"}
fig, ax = plt.subplots(figsize=(6.4, 3.5))
for m in ["m1_projection", "m2_dynamics", "m3_market_blend"]:
    d = tim[(tim.model == m) & (tim.feed == "fast")].set_index("timing").loc[list(lab)]
    ax.plot(range(4), d.pnl_usd, color=COL[m], lw=2, marker="o", ms=6, label=NAME[m])
    for i, v in enumerate(d.pnl_usd):
        if i in (0,): ax.annotate(usd(v), (i, v), xytext=(-6, 0), textcoords="offset points", ha="right", va="center", fontsize=8, color=INK2)
ax.axhline(0, color=INK, lw=1); ax.set_xticks(range(4)); ax.set_xticklabels([f"{v} UTC" for v in lab.values()]); ax.set_xlim(-0.6, 3.9)
ax.set_xlabel("assumed decision time on the fast feed (same information set)"); ax.set_ylabel("total P&L, US dollars, training year")
ax.set_title("Training: the fast-feed profit depends on the first minutes after an unobserved release")
ax.legend(loc="upper right", fontsize=8)
save(fig, "fig5_train_timing_decay.png")

# ---------------------------------------------------------------- t10 before/after the review
cl = pd.read_csv(OUT / "comparisons_log.csv")
facts["comparisons_log"] = {"rows": len(cl), "v1_rows": int((cl.harness_version == "v1").sum()), "v2_train_rows": int(((cl.harness_version == "v2") & ~cl.holdout_run).sum()),
                            "holdout_rows": int(cl.holdout_run.sum()), "v2_train_intervals": float(cl[(cl.harness_version == "v2") & ~cl.holdout_run].n_intervals.sum() / 2)}
v1 = cl[cl.harness_version == "v1"]
sel = {"baseline_rank_rule": v1[(v1.model_name == "baseline_rank_rule") & v1.notes.str.contains("trigger on decision-time quote")],
       "m1_projection": v1[(v1.model_name == "m1_projection") & v1.notes.str.contains("threshold 0.05 trigger quote")],
       "m2_dynamics": v1[(v1.model_name == "m2_dynamics") & v1.notes.str.contains("threshold 0.05, trigger quote")],
       "m3_market_blend": v1[(v1.model_name == "m3_market_blend") & v1.notes.str.contains("threshold 0.05, trigger quote")]}
rows = []
for m, d in sel.items():
    assert len(d) == 2, (m, len(d))
    for _, r in d.iterrows():
        a2 = pb[(pb.model == m) & (pb.feed == r.feed) & (pb.segment == "all")].iloc[0]
        fb = t07[(t07.model == m) & (t07.feed == r.feed) & (t07.segment == "all") & (t07.rule_name == "quote_fallback") & (t07.timing == "base") & (t07.policy == "keep")].iloc[0]
        rows.append({"model": m, "feed": r.feed, "v1_n_trades": r.n_trades, "v1_pnl_usd": r.pnl_usd, "v1_pnl_per_dollar": r.pnl_per_dollar, "v1_stake_usd": r.pnl_usd / r.pnl_per_dollar,
                     "v1_logloss_diff": r.logloss_diff, "v2_n_trades": a2.n_trades, "v2_stake_usd": a2.cost_usd, "v2_pnl_usd": a2.pnl_usd, "v2_pnl_per_dollar": a2.pnl_per_dollar,
                     "v2_p_value": a2.p_value, "v2_fallback_n_trades": fb.n_trades, "v2_fallback_stake_usd": fb.cost_usd, "v2_fallback_pnl_usd": fb.pnl_usd,
                     "v2_fallback_pnl_per_dollar_lo": fb.pnl_per_dollar_lo, "v2_fallback_pnl_per_dollar_hi": fb.pnl_per_dollar_hi})
t10 = pd.DataFrame(rows); t10.to_csv(TAB / "t10_review_before_after.csv", index=False); print(t10.round(2).to_string())
fig, axes = plt.subplots(1, 2, figsize=(9.0, 3.6), sharey=True)
for ax, (cn, cs, ttl) in zip(axes, (("v1_pnl_usd", "v1_stake_usd", "Before the review (version 1)"), ("v2_pnl_usd", "v2_stake_usd", "After the review (version 2, tape fills only)"))):
    for i, m in enumerate(order):
        for j, feed in enumerate(("fast", "kworb")):
            r = t10[(t10.model == m) & (t10.feed == feed)].iloc[0]
            ax.bar(i + (j - 0.5) * 0.4, r[cs], width=0.38, color=FEEDCOL[feed], label=f"{feed} feed" if i == 0 else None)
    ax.set_xticks(range(4)); ax.set_xticklabels([NAME[m].replace(" ", "\n", 1) for m in order], fontsize=8.5); ax.set_title(ttl, fontsize=9.5); ax.grid(axis="x", visible=False)
axes[0].set_ylabel("total stake, training year, US dollars"); axes[0].legend(fontsize=8)
fig.suptitle("What the review changed: dollars the simulation claims it could stake (threshold 0.05, quote trigger)", x=0.02, y=0.995, ha="left", fontsize=10.5, fontweight="bold")
fig.tight_layout(rect=(0, 0, 1, 0.96))
save(fig, "fig7_review_stake_before_after.png")

# ---------------------------------------------------------------- t11-t13 holdout (copied from the frozen run's files)
runs = [("m3_market_blend", "base", "verdict"), ("m3_market_blend", "late", "timing sensitivity"), ("m1_projection", "base", "reference"),
        ("m2_dynamics", "base", "reference"), ("baseline_mid", "base", "sanity")]
frows, wrows, trows, srows, lrows = [], [], [], [], []
for m, timing, role in runs:
    tag = f"{m}_{timing}"
    pmx = pd.read_csv(HO / f"prob_metrics_{tag}.csv")
    d = pmx[(pmx.rows == "coherent") & (pmx.segment == "all") & (pmx["slice"] == "pooled")][["feed", "n_rows", "n_events", "n_weeks", "logloss_model", "logloss_mid", "logloss_diff", "p_value", "n_weeks_model_better", "brier_model", "brier_mid"]].copy()
    d.insert(0, "role", role); d.insert(0, "timing", timing); d.insert(0, "model", m); frows.append(d)
    fw = pd.read_csv(HO / f"forecast_by_week_{tag}.csv"); fw = fw[(fw.rows == "coherent") & fw.level.isin(["week", "event"])].copy()
    fw.insert(0, "timing", timing); fw.insert(0, "model", m); wrows.append(fw)
    tr = pd.read_csv(HO / f"trades_{tag}.csv")
    if len(tr): tr.insert(0, "timing", timing); tr.insert(0, "model", m); trows.append(tr)
    su = pd.read_csv(HO / f"trade_summary_{tag}.csv"); su = su[su.segment == "all"].copy() if "segment" in su.columns else su
    su.insert(0, "timing", timing); su.insert(0, "model", m); srows.append(su)
    lm = pd.read_csv(HO / f"later_mid_{tag}.csv"); lm.insert(0, "timing", timing); lm.insert(0, "model", m); lrows.append(lm)
t11 = pd.concat(frows); t11.to_csv(TAB / "t11_holdout_forecast_vs_mid.csv", index=False)
t12 = pd.concat(wrows); t12.to_csv(TAB / "t12_holdout_forecast_by_week.csv", index=False)
t13 = pd.concat(trows); t13.to_csv(TAB / "t13_holdout_positions.csv", index=False, encoding="utf-8")
t14 = pd.concat(srows); t14.to_csv(TAB / "t14_holdout_trade_summary.csv", index=False)
t15 = pd.concat(lrows); t15.to_csv(TAB / "t15_holdout_later_mid.csv", index=False)
pd.read_csv(HO / "holdout_events_scope.csv").to_csv(TAB / "t16_holdout_events.csv", index=False)
print(t11.round(4).to_string()); print(t14[[c for c in ["model", "timing", "feed", "n_trades", "n_weeks", "n_wins", "cost_usd", "pnl_usd", "pnl_per_dollar"] if c in t14.columns]].round(2).to_string())
print(t13[["model", "timing", "feed", "event_id", "label", "decision_time_utc", "days_known", "p_model", "mid", "price", "cost_usd", "won", "pnl_usd"]].round(3).to_string())
print(t15.round(4).to_string())
hw = t12[(t12.level == "week") & (t12.timing == "base") & (t12.feed == "both")]
print(hw[["model", "week_key", "n_rows", "ll_model", "ll_mid", "ll_diff"]].round(4).to_string())
fig, ax = plt.subplots(figsize=(6.8, 3.6))
weeks = sorted(hw.week_key.unique())
for i, m in enumerate(["m1_projection", "m2_dynamics", "m3_market_blend"]):
    d = hw[hw.model == m].set_index("week_key").loc[weeks]
    xs = np.arange(len(weeks)) + (i - 1) * 0.26
    ax.bar(xs, d.ll_diff, width=0.24, color=COL[m], label=NAME[m] + (" (frozen candidate)" if m == "m3_market_blend" else " (reference)"))
    for xx, v in zip(xs, d.ll_diff): ax.annotate(f"{v:+.3f}", (xx, v), xytext=(0, 3 if v >= 0 else -10), textcoords="offset points", ha="center", fontsize=7.5, color=INK2)
tr3 = b4[(b4.model == "m3_market_blend") & (b4.feed == "both")].iloc[0]
ax.axhline(0, color=INK, lw=1); ax.axhline(tr3.logloss_diff, color=COL["m3_market_blend"], lw=1.2, ls="--", label=f"m3 on the 48 training weeks: {tr3.logloss_diff:+.4f} ({tr3.logloss_diff_lo:+.4f}..{tr3.logloss_diff_hi:+.4f})")
ax.set_xticks(range(len(weeks))); ax.set_xticklabels(["week ending\n" + str(w) for w in weeks]); ax.grid(axis="x", visible=False)
ax.set_ylabel("log loss, model minus market mid"); ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.2), ncol=2, fontsize=8)
ax.set_title("Holdout: forecast difference by week (both feeds, coherent rows, base timing)\n3 weeks, 6 events: no interval can be computed, smallest possible p = 0.25")
save(fig, "fig8_holdout_by_week.png")

json.dump(facts, open(ROOT / "report" / "tables" / "facts.json", "w"), indent=1, default=str)
print(json.dumps(facts, indent=1, default=str))
