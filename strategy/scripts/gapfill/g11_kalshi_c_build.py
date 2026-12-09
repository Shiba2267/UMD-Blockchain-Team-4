"""G11 step C - build events.parquet, markets.parquet, event_map.csv from the cached list snapshot (no requests).
Usage: python g11_kalshi_c_build.py [YYYYMMDD]
"""
import sys, re, os
import pandas as pd, numpy as np
from g11_kalshi_common import *
sys.path.insert(0, str(ST / "scripts"))
import c00_common as c00

days = sorted(p.name for p in (RAW / "lists").iterdir() if p.is_dir())
DAY = sys.argv[1] if len(sys.argv) > 1 else days[-1]
D = RAW / "lists" / DAY
SRC = f"kalshi_api_v2:{DAY}"
HOLDOUT_AFTER = pd.Timestamp("2026-11-13")
FULLMON = {m.lower()[:3]: i + 1 for i, m in enumerate(c00.MONTHS)}


def text_date(s):
    """first 'Mon D, YYYY' / 'Month DD, YYYY' in a rules/title string -> Timestamp or NaT"""
    m = re.search(r"\b([A-Z][a-z]{2,8})\.? (\d{1,2}),? (\d{4})\b", s or "")
    if m and m.group(1).lower()[:3] in FULLMON:
        try:
            return pd.Timestamp(int(m.group(3)), FULLMON[m.group(1).lower()[:3]], int(m.group(2)))
        except ValueError:
            pass
    return pd.NaT


def tick_date(et):
    suf = et.split("-", 1)[1] if "-" in et else ""
    m = re.match(r"^(\d{1,2})([A-Z]{3})(\d{4})", suf)
    if m and m.group(2) in MON:
        return pd.Timestamp(int(m.group(3)), MON[m.group(2)], int(m.group(1)))
    m = re.match(r"^(\d{2})([A-Z]{3})(\d{1,2})(?!\d)", suf)
    if m and m.group(2) in MON:
        return pd.Timestamp(2000 + int(m.group(1)), MON[m.group(2)], int(m.group(3)))
    return pd.NaT


def T(x):
    return pd.to_datetime(x, utc=True, format="ISO8601", errors="coerce")


def F(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return np.nan


# ---------- markets ----------
rows, seen = [], {}
for tk, (fam, rank, freq) in ALL.items():
    for kind in ("hist", "live", "byevent"):
        f = D / f"markets_{kind}_{tk}.json.gz"
        if not f.exists():
            continue
        for m in rjson(f):
            k = m.get("_list", kind)
            if m["ticker"] in seen:
                rows[seen[m["ticker"]]]["listing"] = "hist+live"
                continue
            sub = m.get("subtitle") or ""
            cs = m.get("custom_strike") or {}
            seen[m["ticker"]] = len(rows)
            rows.append(dict(
                ticker=m["ticker"], event_ticker=m["event_ticker"], series_ticker=tk, family=fam, chart_rank=rank, frequency=freq,
                scope="core" if tk in CORE else "adjacent",
                label=(m.get("yes_sub_title") or "").strip(),
                artist=sub.split("::", 1)[1].strip() if "::" in sub else "",
                market_title=m.get("title"), rules_primary=m.get("rules_primary"), rules_secondary=m.get("rules_secondary"),
                custom_strike=json.dumps(cs, ensure_ascii=False) if cs else "",
                strike_type=m.get("strike_type"), floor_strike=F(m.get("floor_strike")), cap_strike=F(m.get("cap_strike")),
                status=m.get("status"), result=m.get("result") or "", expiration_value=m.get("expiration_value") or "",
                settlement_value_dollars=F(m.get("settlement_value_dollars")),
                volume_contracts=F(m.get("volume_fp", m.get("volume"))), open_interest_contracts=F(m.get("open_interest_fp", m.get("open_interest"))),
                last_price=F(m.get("last_price_dollars")),
                yes_bid_at_pull=F(m.get("yes_bid_dollars")), yes_ask_at_pull=F(m.get("yes_ask_dollars")),
                created_time=T(m.get("created_time")), open_time=T(m.get("open_time")), close_time=T(m.get("close_time")),
                settle_time=T(m.get("settlement_ts")), expected_expiration_time=T(m.get("expected_expiration_time")),
                can_close_early=m.get("can_close_early"), listing=k))
mk = pd.DataFrame(rows)
mk["won"] = np.where(mk.result.eq("yes"), 1, np.where(mk.result.eq("no"), 0, np.nan))

# ---------- events ----------
erows = []
for tk in ALL:
    for e in rjson(D / f"events_{tk}.json.gz"):
        ss = e.get("settlement_sources") or []
        erows.append(dict(event_ticker=e["event_ticker"], series_ticker=tk, event_title=e.get("title"), event_sub_title=e.get("sub_title"),
                          mutually_exclusive=e.get("mutually_exclusive"), settlement_source=(ss[0].get("url") if ss else ""),
                          event_last_updated=T(e.get("last_updated_ts"))))
ev = pd.DataFrame(erows).drop_duplicates("event_ticker")
ev["family"] = ev.series_ticker.map(lambda s: ALL[s][0]); ev["chart_rank"] = ev.series_ticker.map(lambda s: ALL[s][1])
ev["frequency"] = ev.series_ticker.map(lambda s: ALL[s][2]); ev["scope"] = np.where(ev.series_ticker.isin(CORE), "core", "adjacent")
g = mk.groupby("event_ticker")
agg = g.agg(n_markets=("ticker", "size"), n_markets_traded=("volume_contracts", lambda x: int((x > 0).sum())),
            volume_contracts=("volume_contracts", "sum"), open_time=("open_time", "min"), close_time=("close_time", "max"),
            settle_time=("settle_time", "max"), n_yes=("won", lambda x: int((x == 1).sum())),
            n_unresolved=("won", lambda x: int(x.isna().sum())), rules_example=("rules_primary", "first"))
win = mk[mk.won == 1].groupby("event_ticker").agg(winner_ticker=("ticker", lambda x: "|".join(x)), winner_label=("label", lambda x: "|".join(x)),
                                                  winner_artist=("artist", lambda x: "|".join(x)))
ev = ev.merge(agg, on="event_ticker", how="left").merge(win, on="event_ticker", how="left")
ev["status"] = np.where(ev.n_markets.isna(), "no_markets_listed", np.where(ev.n_unresolved > 0, "open_or_unsettled", "settled"))

# dates: rules text first (authoritative wording), then event title, then ticker
ev["date_rules"] = ev.rules_example.map(text_date)
ev["date_title"] = (ev.event_title.fillna("") + " | " + ev.event_sub_title.fillna("")).map(text_date)
ev["date_ticker"] = ev.event_ticker.map(tick_date)
ev["event_date"] = ev.date_rules.fillna(ev.date_title).fillna(ev.date_ticker)
ev["date_source"] = np.where(ev.date_rules.notna(), "rules_text", np.where(ev.date_title.notna(), "event_title", np.where(ev.date_ticker.notna(), "ticker", "none")))
# when the three disagree and title and ticker agree with each other, the rules text is the odd one out (copy error) -> majority wins
maj = ev.date_title.notna() & (ev.date_title == ev.date_ticker) & ev.date_rules.notna() & (ev.date_rules != ev.date_ticker)
ev.loc[maj, "event_date"] = ev.loc[maj, "date_ticker"]
ev.loc[maj, "date_source"] = "ticker+event_title(majority)"
q = []
for r in ev.itertuples():
    f = []
    if pd.isna(r.event_date):
        f.append("date_unparsed")
    else:
        ds = [d for d in (r.date_rules, r.date_title, r.date_ticker) if pd.notna(d)]
        if len(set(ds)) > 1:
            f.append("date_sources_disagree")
    q.append(f)

# chart-week key (same convention as Polymarket, audit section 8.2):
#   Billboard: chart date Saturday S -> tracking Fri S-15 .. Thu S-9 ; key = S-9.
#              (Jun-Jul 2023 events are dated by the tracking-week-end Thursday itself -> key = that Thursday, chart date = +9.)
#   Spotify weekly: key = last Thursday on or before the event date ; tracking Fri key-6 .. Thu key.
#   Daily series: stream_date = event date ; key = the Thursday ending the Fri-Thu week that contains the stream date.
cd, sd, thu, conv = [], [], [], []
for i, r in enumerate(ev.itertuples()):
    d = r.event_date
    if pd.isna(d):
        cd.append(pd.NaT); sd.append(pd.NaT); thu.append(pd.NaT); conv.append("none"); continue
    wd = d.weekday()
    if r.frequency == "daily":
        cd.append(d); sd.append(d); thu.append(d + pd.Timedelta(days=(3 - wd) % 7)); conv.append("daily:stream_date")
    elif r.family.startswith("billboard") and r.frequency == "weekly":
        if wd == 5:
            cd.append(d); sd.append(pd.NaT); thu.append(d - pd.Timedelta(days=9)); conv.append("billboard:chart_saturday_minus_9")
        elif wd == 3:
            cd.append(d + pd.Timedelta(days=9)); sd.append(pd.NaT); thu.append(d); conv.append("billboard:tracking_thursday_legacy_2023")
            q[i].append("legacy_thursday_dated")
        else:
            s = d + pd.Timedelta(days=(5 - wd) % 7)
            cd.append(s); sd.append(pd.NaT); thu.append(s - pd.Timedelta(days=9)); conv.append("billboard:rolled_to_next_saturday")
            q[i].append("date_not_saturday")
    elif r.family.startswith(("spotify", "youtube")) and r.frequency == "weekly":
        t = c00.last_thu_on_or_before(d)
        cd.append(t); sd.append(pd.NaT); thu.append(t); conv.append("spotify_weekly:last_thu_on_or_before")
        if wd != 3:
            q[i].append("date_not_thursday")
    else:
        cd.append(d); sd.append(pd.NaT); thu.append(pd.NaT); conv.append("none:not_a_chart_week_series")
ev["chart_date"] = cd; ev["stream_date"] = sd; ev["tracking_week_thu"] = thu
ev["tracking_week_fri"] = ev.tracking_week_thu - pd.Timedelta(days=6)
ev["week_key_convention"] = conv
for i, r in enumerate(ev.itertuples()):
    if r.status == "settled" and r.mutually_exclusive and r.n_yes != 1:
        q[i].append("no_listed_winner" if r.n_yes == 0 else f"n_yes={int(r.n_yes)}")
    if re.search(r"-\d\d[A-Z]{3}\d\d[A-Z]+$", r.event_ticker) and r.series_ticker in ("KXTOPSONG", "KXBILLBOARDRUNNERUPSONG", "KXSPOTIFYW"):
        q[i].append("variant_question")       # e.g. KXTOPSONG-26OCT10B = artist head-to-head, not "which song"
    if r.status == "no_markets_listed":
        q[i].append("no_markets")
ev["quality"] = [";".join(x) if x else "ok" for x in q]
ev["holdout"] = ev.event_date > HOLDOUT_AFTER
ev["source"] = SRC
ev = ev.drop(columns=["rules_example", "n_unresolved"]).sort_values(["series_ticker", "event_date", "event_ticker"]).reset_index(drop=True)

keys = ["event_date", "chart_date", "stream_date", "tracking_week_fri", "tracking_week_thu", "holdout"]
mk = mk.merge(ev[["event_ticker"] + keys], on="event_ticker", how="left")
mk["source"] = SRC
mk["quality"] = np.where(mk.event_date.isna(), "date_unparsed", "ok")
mk = mk.sort_values(["series_ticker", "event_date", "event_ticker", "ticker"]).reset_index(drop=True)

# ---------- Polymarket events: G01 event master (canonical team table), fall back to history repo + probe gap fill ----------
EM = ST / "data_ext" / "pm" / "event_master.csv"
if EM.exists():
    x = pd.read_csv(EM, parse_dates=["title_date", "tracking_week_thu"])
    pm = pd.DataFrame(dict(event_id=x.event_id.astype(str), family=x.family, rank=x["rank"].astype(int), title=x.event_title,
                           title_date=x.title_date, pm_week_master=x.tracking_week_thu, pm_source="data_ext/pm/event_master.csv"))
else:
    m0 = c00.load_markets()
    p0 = c00.events_table(m0)[["event_id", "family", "rank", "title", "title_date"]].assign(pm_source="polymarket-history/data/markets.csv")
    p0["event_id"] = p0.event_id.astype(str)
    g1 = pd.read_parquet(ST / "data_ext" / "probe_polymarket" / "gap_fill" / "markets.parquet").drop_duplicates("event_id")

    def gdate(r):
        mm = re.search(r"(?:\(|Week of )([A-Z][a-z]+ \d+)", r.event_title)
        end = pd.Timestamp(r.event_end).tz_localize(None)
        best = None
        for yr in (end.year - 1, end.year, end.year + 1):
            d = pd.to_datetime(f"{mm.group(1)} {yr}")
            if best is None or abs((d - end).days) < abs((best - end).days):
                best = d
        return best

    p1 = pd.DataFrame(dict(event_id=g1.event_id.astype(str), family=g1.family, rank=g1["rank"], title=g1.event_title,
                           title_date=g1.apply(gdate, axis=1), pm_source="probe_polymarket/gap_fill/markets.parquet"))
    pm = pd.concat([p0, p1[~p1.event_id.isin(p0.event_id)]], ignore_index=True)
    pm["pm_week_master"] = pd.NaT
# week key recomputed here with the audit convention (section 8.2); must agree with the master's own key
pm["pm_week_thu"] = [d - pd.Timedelta(days=9) if f == "billboard_hot100" else c00.last_thu_on_or_before(d) for d, f in zip(pm.title_date, pm.family)]
dis = pm.pm_week_master.notna() & (pm.pm_week_master != pm.pm_week_thu)
print("Polymarket source:", pm.pm_source.iloc[0], "| events:", len(pm), "| week key differs from event master:", int(dis.sum()))
if dis.any():
    print(pm[dis].to_string())
    pm.loc[dis, "pm_week_thu"] = pm.loc[dis, "pm_week_master"]     # the master wins
pm = pm.drop(columns=["pm_week_master"])
pm["rank"] = pm["rank"].astype(int)
dup = pm.duplicated(["family", "rank", "pm_week_thu"], keep=False)
print("rows sharing a (family, rank, week) key:", int(dup.sum()))
if dup.any():
    print(pm[dup].sort_values(["family", "rank", "pm_week_thu"]).to_string())
pm.to_csv(OUT / "polymarket_event_weeks.csv", index=False)
pmk = pm.groupby(["family", "rank", "pm_week_thu"]).agg(pm_event_id=("event_id", lambda x: "|".join(x)), pm_title=("title", "first"),
                                                         pm_title_date=("title_date", "first")).reset_index()

# ---------- event map ----------
em = ev[ev.tracking_week_thu.notna()][["event_ticker", "series_ticker", "family", "chart_rank", "frequency", "scope", "event_title", "event_date", "chart_date",
        "stream_date", "tracking_week_fri", "tracking_week_thu", "week_key_convention", "status", "n_markets", "n_markets_traded", "volume_contracts",
        "open_time", "close_time", "settle_time", "winner_label", "holdout", "quality", "source"]].copy()
SAMEQ = ["KXTOPSONG", "KXHOT100", "KXBILLBOARDRUNNERUPSONG", "KXSPOTIFYW"]
a = em.merge(pmk.rename(columns={"rank": "chart_rank", "pm_week_thu": "tracking_week_thu"}), on=["family", "chart_rank", "tracking_week_thu"], how="left")
same_q = a.series_ticker.isin(SAMEQ) & ~a.quality.str.contains("variant_question")
a.loc[~same_q, "pm_event_id"] = np.nan
a.loc[~same_q, "pm_title"] = np.nan
a.loc[~same_q, "pm_title_date"] = pd.NaT
# related weekly Polymarket #1 event for daily Kalshi series (same family, same Fri-Thu week) - a different question, context only
rel = pmk[pmk["rank"] == 1].rename(columns={"pm_event_id": "pm_related_weekly_rank1_event_id", "pm_week_thu": "tracking_week_thu"})[["family", "tracking_week_thu", "pm_related_weekly_rank1_event_id"]]
a = a.merge(rel, on=["family", "tracking_week_thu"], how="left")
a.loc[a.frequency.ne("daily"), "pm_related_weekly_rank1_event_id"] = np.nan
first_pm = pmk.groupby(["family", "rank"]).pm_week_thu.min().rename("pm_first_week_thu").reset_index().rename(columns={"rank": "chart_rank"})
a = a.merge(first_pm, on=["family", "chart_rank"], how="left")
a["match_type"] = np.where(a.pm_event_id.notna(), "same_question_same_week",
                   np.where(a.pm_related_weekly_rank1_event_id.notna(), "daily_within_pm_week",
                    np.where(same_q, "no_polymarket_event", "no_polymarket_equivalent")))
a["predates_polymarket"] = same_q & (a.pm_first_week_thu.isna() | (a.tracking_week_thu < a.pm_first_week_thu))

ev.to_parquet(OUT / "events.parquet", index=False)
mk.to_parquet(OUT / "markets.parquet", index=False)
a.to_csv(OUT / "event_map.csv", index=False)
print("events", ev.shape, "markets", mk.shape, "event_map", a.shape)
print(ev.quality.value_counts().to_string())
print(a.match_type.value_counts().to_string())
