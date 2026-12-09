"""Critic check 1: Polymarket event -> chart tracking week. Compare mapping rules against independent ground truth
(kworb weekly truth for Spotify, Hot 100 mirror for Billboard)."""
import pandas as pd, numpy as np, os, re
from c00_common import *
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30)
m = load_markets(); e = events_table(m)
print("events", len(e), "resolved", e.resolved.sum())
sp = e[e.family.str.startswith("spotify")].copy()
print("\nSpotify title_date weekday counts:", sp.title_date.dt.day_name().value_counts().to_dict())
print("Spotify week_end_date weekday counts:", sp.week_end_date.dt.day_name().value_counts().to_dict())
r = sp[sp.resolved]
print("Spotify t_res weekday:", r.t_res.dt.day_name().value_counts().to_dict())
for a, b in [("thu_A", "thu_B"), ("thu_A", "thu_C"), ("thu_B", "thu_C")]:
    d = r[r[a] != r[b]]
    print(f"\nrule {a} vs {b}: disagree on {len(d)} of {len(r)} resolved Spotify events")
    if len(d): print(d[["family", "rank", "title", "title_date", "week_end_date", "t_res", a, b, "win_label"]].to_string())
# ground truth
t = pd.read_csv(os.path.join(ST, "data_ext", "probe_spotify", "weekly_truth_probe.csv"), parse_dates=["week"])
t["artist"] = t.name.str.split(" - ", n=1).str[0]; t["song"] = t.name.str.split(" - ", n=1).str[1]
t["k"] = t.song.map(ntitle)
def check(rule):
    ok = 0; bad = []; oth = []
    for x in r.itertuples():
        reg = "Global" if x.family == "spotify_global" else "US"
        tt = t[(t.region == reg) & (t.week == getattr(x, rule)) & (t.pos == x.rank)]
        if x.win_other:
            oth.append((x.family, x.rank, x.title[-14:], str(getattr(x, rule))[:10], tt.name.iloc[0] if len(tt) else None)); continue
        if len(tt) == 0: bad.append((x.family, x.rank, x.title, "no truth row", str(getattr(x, rule))[:10])); continue
        a, b = ntitle(x.win_song), tt.k.iloc[0]
        if a == b or a.startswith(b) or b.startswith(a): ok += 1
        else: bad.append((x.family, x.rank, x.title, x.win_label, tt.name.iloc[0], str(getattr(x, rule))[:10]))
    return ok, bad, oth
for rule in ["thu_A", "thu_B", "thu_C"]:
    ok, bad, oth = check(rule)
    print(f"\nRULE {rule}: named winners matching kworb weekly truth: {ok} of {ok+len(bad)}; 'Other' winners: {len(oth)}")
    for b in bad: print("   MISS", b)
    if rule == "thu_A":
        for o in oth: print("   OTHER-week truth:", o)
# shift test on rule A: +-7 days
for sh in (-7, 7):
    r2 = r.copy(); r2["thu_S"] = r2.thu_A + pd.Timedelta(days=sh)
    ok = 0; n = 0
    for x in r2.itertuples():
        if x.win_other: continue
        reg = "Global" if x.family == "spotify_global" else "US"
        tt = t[(t.region == reg) & (t.week == x.thu_S) & (t.pos == x.rank)]
        if len(tt) == 0: continue
        n += 1; a, b = ntitle(x.win_song), tt.k.iloc[0]
        ok += (a == b or a.startswith(b) or b.startswith(a))
    print(f"rule A shifted {sh:+d}d: {ok}/{n}")
# is the listed-set check for the Other weeks: was truth #1 a listed label?
print("\n'Other' weeks: was the kworb truth winner a listed (named) market?")
for x in r[r.win_other].itertuples():
    reg = "Global" if x.family == "spotify_global" else "US"
    tt = t[(t.region == reg) & (t.week == x.thu_A) & (t.pos == x.rank)]
    g = m[(m.event_id == x.event_id) & m.named]
    tk = tt.k.iloc[0] if len(tt) else None
    listed = [l for l in g.label if tk and (ntitle(l.split(" - ")[0]) == tk)]
    print(f"  {x.family} #{x.rank} {x.title[-12:]}  truth={tt.name.iloc[0] if len(tt) else None} | listed match={listed} | t_res={x.t_res} | n named={len(g)}")
# Billboard
bb = e[e.family == "billboard_hot100"].copy()
h = pd.read_csv(os.path.join(ST, "data_ext", "probe_billboard", "hot100_weekly_2025-10_to_2026-11.csv"), parse_dates=["chart_date"])
print("\nBillboard title_date weekday:", bb.title_date.dt.day_name().value_counts().to_dict())
print("Billboard (title_date - week_end_date) days:", (bb.title_date - bb.week_end_date).dt.days.value_counts().to_dict())
ok = 0; bad = []; oth = 0
for x in bb[bb.resolved].itertuples():
    hh = h[(h.chart_date == x.title_date) & (h.this_week == x.rank)]
    if x.win_other: oth += 1; print("  BB Other week:", x.title, "chart winner:", hh.song.iloc[0] if len(hh) else None, "-", hh.artist.iloc[0] if len(hh) else None); continue
    if len(hh) == 0: bad.append((x.title, "no chart")); continue
    a, b = ntitle(x.win_song), ntitle(hh.song.iloc[0])
    if a == b or a.startswith(b) or b.startswith(a): ok += 1
    else: bad.append((x.title, x.win_label, hh.song.iloc[0]))
print(f"Billboard: title Saturday -> Hot100 chart of that date: {ok} of {ok+len(bad)} named winners match; Other={oth}; misses={bad}")
br = bb[bb.resolved].copy()
br["trk_end"] = br.title_date - pd.Timedelta(days=8)  # Fri 00:00 UTC after tracking Thursday (S-9)
br["h_res_after_trk_end"] = (br.t_res.dt.tz_localize(None) - br.trk_end).dt.total_seconds() / 3600
print("Billboard t_res hours after tracking-week end (Fri 00 UTC): quantiles", br.h_res_after_trk_end.quantile([0, .1, .5, .9, 1]).round(1).to_dict())
print("Billboard t_res weekday (UTC):", br.t_res.dt.day_name().value_counts().to_dict())
ev1 = m.groupby("event_id").open_ts.min()
br["h_open_into_trk"] = (ev1.reindex(br.event_id).dt.tz_localize(None).values - (br.title_date - pd.Timedelta(days=15)).values) / np.timedelta64(1, "h")
print("Billboard open hours into tracking week: quantiles", br.h_open_into_trk.quantile([0, .1, .25, .5, .75, .9, 1]).round(1).to_dict())
print("Billboard events opened AFTER tracking week ended (>168h):", int((br.h_open_into_trk > 168).sum()), "of", len(br), "; opened after day 4 (>96h):", int((br.h_open_into_trk > 96).sum()))
e.to_csv(os.path.join(ST, "audit", "tables_00", "events_mapping.csv"), index=False)
