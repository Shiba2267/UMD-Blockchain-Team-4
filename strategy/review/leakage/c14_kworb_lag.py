"""Direct test of the kworb feed rule (day D knowable from D+1 20:00 UTC) with Wayback captures of kworb's
global_daily.html: capture time vs the chart date printed on the page. Training period only (chart date <= 2026-11-12)."""
import pandas as pd, numpy as np
pd.set_option("display.width", 300); pd.set_option("display.max_columns", 60); pd.set_option("display.max_rows", 400)
ROOT = r"C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy"
c = pd.read_csv(ROOT + "/data_ext/spotify/interim/g04_chart_captures.csv")
print(c.columns.tolist()); print(c.head(3).to_string())
c["ts"] = pd.to_datetime(c["capture_ts"].astype(str), format="%Y%m%d%H%M%S", errors="coerce")
c["D"] = pd.to_datetime(c["chart_date"])
c = c.dropna(subset=["ts","D"]).sort_values("ts")
c = c[(c.ts >= "2025-11-14") & (c.ts <= "2026-11-13 23:59")]          # training tracking weeks only
print("captures in the training period:", len(c), "kinds", c.kind.value_counts().to_dict())
# newest day the kworb rule claims is knowable at the capture time
c["D_rule"] = (c.ts - pd.Timedelta(days=1, hours=20)).dt.floor("D")
c["rule_minus_shown_days"] = (c.D_rule - c.D).dt.days
c["hours_after_day_end"] = (c.ts - (c.D + pd.Timedelta(days=1))).dt.total_seconds()/3600
print("kworb rule (D+1 20:00): captures where the page shows an OLDER day than the rule says is knowable:", int((c.rule_minus_shown_days > 0).sum()), "of", len(c))
print("   by lag in days:", c.rule_minus_shown_days.value_counts().sort_index().to_dict())
v = c[c.rule_minus_shown_days > 0].copy()
v["missing_day"] = v.D + pd.Timedelta(days=1)
v["hours_past_rule"] = (v.ts - (v.missing_day + pd.Timedelta(days=1, hours=20))).dt.total_seconds()/3600
print(v[["capture_ts","chart_date","missing_day","hours_past_rule"]].to_string())
# is the missing day inside a training tracking week and for which grid decision?
print("distinct stream days that kworb did not yet show after D+1 20:00:", v.missing_day.nunique(), " of which >= 15 min late (decision time 20:15):", v[v.hours_past_rule >= 0.25].missing_day.nunique())
# captures taken in the window between the two rules, showing which day
w = c[(c.ts.dt.hour*60 + c.ts.dt.minute >= 14*60+15) & (c.ts.dt.hour < 20)]
w = w.assign(shows_prev_day=(w.ts.dt.floor("D") - w.D).dt.days == 1)
print("captures taken 14:15-20:00 UTC:", len(w), " already showing yesterday's chart:", int(w.shows_prev_day.sum()))
ev = c[(c.ts.dt.hour >= 20)]
ev = ev.assign(shows_prev_day=(ev.ts.dt.floor("D") - ev.D).dt.days == 1)
print("captures taken 20:00-24:00 UTC:", len(ev), " showing yesterday's chart:", int(ev.shows_prev_day.sum()), " still showing an older day:", int((~ev.shows_prev_day).sum()))
print(ev[~ev.shows_prev_day][["capture_ts","chart_date"]].to_string())
