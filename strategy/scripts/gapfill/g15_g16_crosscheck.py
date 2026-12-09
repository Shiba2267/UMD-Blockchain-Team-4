"""G15/G16 data cross-check (no prices, non-holdout weeks only): kworb radio audience vs the airplay audience Billboard states
for the #1 song in the Monday article -> data_ext/billboard/radio_vs_article_check.csv.
For each chart week: kworb audience_m for the #1 song on the archive page dated tracking-week Thursday + k days, k = -1..+3.
Purpose: show how far kworb's estimate is from Billboard's number and which archive date lines up best. Not a model."""
import sys, os, re, unicodedata
import pandas as pd, numpy as np
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
S = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
B = os.path.join(S, "data_ext", "billboard")


def nk(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower().replace("&", "and")
    s = re.sub(r"\(.*?\)|\[.*?\]", " ", s)
    return re.sub(r"[^a-z0-9]+", "", s)


r = pd.read_parquet(os.path.join(B, "radio_daily.parquet")); r["tk"] = r.title.map(lambda x: nk(re.sub(r" - .*$", "", x)))
a = pd.read_csv(os.path.join(B, "article_components.csv"))
a = a[a.use_row & (a.hot100_rank == 1) & a.airplay_audience_m.notna() & ~a.holdout].drop_duplicates("chart_date")
out = []
for x in a.itertuples():
    thu = pd.Timestamp(x.tracking_week_thu); k = nk(x.hot100_title or x.song_in_text)
    row = dict(chart_date=x.chart_date, tracking_week_thu=x.tracking_week_thu, song=x.hot100_title, billboard_airplay_audience_m=x.airplay_audience_m, billboard_airplay_pct=x.airplay_pct)
    for off in (-1, 0, 1, 2, 3):
        d = r[(r.date == thu + pd.Timedelta(days=off)) & (r.tk == k)]
        row[f"kworb_aud_thu{off:+d}"] = d.audience_m.max() if len(d) else np.nan
        if off == 0: row["kworb_n_name_matches_thu"] = len(d); row["kworb_pos_thu"] = d.pos.min() if len(d) else np.nan
    d7 = r[(r.date == thu - pd.Timedelta(days=7)) & (r.tk == k)]
    row["kworb_aud_thu_prev_week"] = d7.audience_m.max() if len(d7) else np.nan
    out.append(row)
o = pd.DataFrame(out)
for off in (-1, 0, 1, 2, 3): o[f"ratio_bb_over_kworb_thu{off:+d}"] = (o.billboard_airplay_audience_m / o[f"kworb_aud_thu{off:+d}"]).round(3)
o["kworb_pct_thu_vs_prev_thu"] = ((o["kworb_aud_thu+0"] / o.kworb_aud_thu_prev_week - 1) * 100).round(1)
o["source"] = "radio_daily.parquet x article_components.csv"; o["quality"] = np.where(o["kworb_aud_thu+0"].isna(), "song_not_on_kworb_page_that_day", "ok")
o.to_csv(os.path.join(B, "radio_vs_article_check.csv"), index=False, encoding="utf-8-sig")
print("weeks compared (non-holdout, #1 song with Billboard airplay figure):", len(o), "| song found on kworb Thursday page:", int(o["kworb_aud_thu+0"].notna().sum()))
for off in (-1, 0, 1, 2, 3):
    q = o[f"ratio_bb_over_kworb_thu{off:+d}"].dropna()
    print(f"  Billboard / kworb(Thu{off:+d}): n {len(q)} | min {q.min():.2f} | p25 {q.quantile(.25):.2f} | median {q.median():.2f} | p75 {q.quantile(.75):.2f} | max {q.max():.2f} | within +-10% of 1: {int(((q > 0.9) & (q < 1.1)).sum())}")
z = o.dropna(subset=["billboard_airplay_pct", "kworb_pct_thu_vs_prev_thu"])
if len(z) > 3:
    print("week-over-week % change, Billboard vs kworb Thu-to-Thu: n", len(z), "| Pearson r %.3f" % np.corrcoef(z.billboard_airplay_pct, z.kworb_pct_thu_vs_prev_thu)[0, 1],
          "| same sign", int((np.sign(z.billboard_airplay_pct) == np.sign(z.kworb_pct_thu_vs_prev_thu)).sum()), "| median abs diff (pct pts) %.1f" % (z.billboard_airplay_pct - z.kworb_pct_thu_vs_prev_thu).abs().median())
print("not found:", o[o["kworb_aud_thu+0"].isna()][["chart_date", "song"]].values.tolist())
