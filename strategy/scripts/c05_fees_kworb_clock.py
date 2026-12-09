"""Critic check 5: (a) fee flag by event start month from the Gamma full-field dump (report 09 vs 01/08),
(b) kworb daily-page refresh hour inferred from Wayback CDX digests (report 07's ~19:00 UTC claim vs the 14:00 UTC market clock)."""
import pandas as pd, numpy as np, os
from c00_common import *
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 60)
g = pd.read_csv(os.path.join(ST, "data_ext/probe_polymarket/gamma_song_markets_full_fields.csv"))
for c in ["ev_start", "start"]: g[c + "_dt"] = pd.to_datetime(g[c], utc=True, errors="coerce", format="mixed")
real = g[g.label.notna() & ~g.label.astype(str).str.match(r"^Song [A-Z0-9]+$") & ~g.label.astype(str).str.lower().eq("other")].copy()
ev = real.groupby(["family", "event_id"]).agg(start=("ev_start_dt", "first"), mstart=("start_dt", "min"),
        fee_any=("fees", lambda s: s.astype(str).str.lower().eq("true").any()), fee_all=("fees", lambda s: s.astype(str).str.lower().eq("true").all())).reset_index()
ev["st"] = ev.start.fillna(ev.mstart); ev["mon"] = ev.st.dt.strftime("%Y-%m")
print("(a) events by start month: n, with fee on any named market, on all named markets")
print(ev.groupby("mon").agg(n=("fee_any", "size"), fee_any=("fee_any", "sum"), fee_all=("fee_all", "sum")).to_string())
print("first fee event start", ev[ev.fee_any].st.min(), "| fee-free events starting on/after it:", int((~ev.fee_any & (ev.st >= ev[ev.fee_any].st.min())).sum()))
print(ev[(~ev.fee_any) & (ev.st >= ev[ev.fee_any].st.min())][["family", "event_id", "st"]].to_string(index=False))
print("fee events by family:", ev.groupby("family").fee_any.agg(["size", "sum"]).to_dict("index"))

def contains(a, b, H):
    x = a.normalize() + pd.Timedelta(hours=H)
    return any(a < x + pd.Timedelta(days=k) <= b for k in (0, 1))
for page in ["global_daily", "us_daily"]:
    c = pd.read_csv(os.path.join(ST, f"data_ext/probe_spotify/cdx_{page}.csv"), dtype=str)
    c["t"] = pd.to_datetime(c.timestamp, format="%Y%m%d%H%M%S"); c = c.sort_values("t").reset_index(drop=True)
    same, diff = [], []
    for i in range(1, len(c)):
        if (c.t[i] - c.t[i - 1]).total_seconds() / 3600 >= 24: continue
        (same if c.digest[i] == c.digest[i - 1] else diff).append((c.t[i - 1], c.t[i]))
    print(f"\n(b) {page}: captures {len(c)}, consecutive pairs <24h apart: {len(same)} with identical content, {len(diff)} with changed content")
    print("   candidate single daily refresh hour (UTC) -> pairs contradicting it (unchanged pair spans the hour / changed pair does not)")
    out = []
    for H in [0, 3, 6, 9, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23]:
        out.append((H, sum(contains(a, b, H) for a, b in same), sum(not contains(a, b, H) for a, b in diff)))
    print(pd.DataFrame(out, columns=["hour", "unchanged_pairs_spanning", "changed_pairs_not_spanning"]).assign(total=lambda d: d.iloc[:, 1] + d.iloc[:, 2]).T.to_string(header=False))
    s = [(a, b) for a, b in same if a.date() == b.date()]
    late = [round(b.hour + b.minute / 60, 1) for a, b in s if a.hour < 13 and b.hour >= 14]
    print("   same-day unchanged pairs that start before 13:00 and end at/after 14:00 UTC (page still old at the end hour):", sorted(late))
    d = [(round(a.hour + a.minute / 60, 1), round(b.hour + b.minute / 60, 1)) for a, b in diff if a.date() == b.date() and a.hour >= 12]
    print("   same-day changed pairs starting after 12:00 UTC (refresh happened between):", d)
