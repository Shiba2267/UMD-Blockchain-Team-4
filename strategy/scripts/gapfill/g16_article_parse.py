"""G16 step 3: parse cached Billboard Hot 100 announcement articles -> data_ext/billboard/article_components.csv
(one row per chart week x song x sentence with a streams / airplay-audience / sales figure) and
data_ext/billboard/article_times.csv (one row per chart week: URL, published / modified UTC, stated tracking week).
No network. Numbers come from free text by regex: every row keeps raw_sentence for hand-checking."""
import sys, os, re, json, glob, unicodedata, datetime as dt
import pandas as pd, numpy as np
from bs4 import BeautifulSoup
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
S = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
B = os.path.join(S, "data_ext", "billboard"); RA = os.path.join(B, "raw", "articles")


def norm(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower().replace("&", "and")
    return re.sub(r"[^a-z0-9]+", "", s)


ABBR = r"(?:Nos?|Jan|Feb|Mar|Apr|Aug|Sept?|Oct|Nov|Dec|U\.S|vs|feat|Jr|Sr|St|Dr|Mr|Mrs|Ms|p\.m|a\.m|Inc|Vol|approx|D\.C|L\.A)"


def sentences(p):
    x = re.sub(r"\b(" + ABBR + r")\.\s", lambda m: m.group(1) + ".\x00", p)
    parts = re.split(r"(?<=[.!?])[”’\")]*\s+(?=[“‘\"(A-Z0-9])", x)
    out = []; pos = 0
    for s in parts:
        s2 = s.replace("\x00", " ")
        i = p.find(s2[:25], pos) if s2 else pos
        if i < 0: i = pos
        out.append((i, s2)); pos = i + len(s2)
    return out


NUM = r"(\d[\d,]*(?:\.\d+)?)"
PCT_AFTER = re.compile(r"^(?:\s*(?:downloads|copies|units))?[\s,;]*(?:in [a-z ]{3,40})?[\s,;]*\(?\s*(?:—\s*)?(up|down)\s+(?:by\s+)?" + NUM + r"%")
EVEN_AFTER = re.compile(r"^(?:\s*(?:downloads|copies|units))?[\s,;]*\(\s*essentially even")
PCT_BEFORE = re.compile(r"(?:(up|down|by|and|,)\s+)" + NUM + r"%\s+to\s+$")
DOWNV = re.compile(r"\b(dropp?ed|fell|falls?|declin\w+|slid\w*|dipp?\w*|down|decreas\w+|eased|slip\w*|reced\w+)\b", re.I)
UPV = re.compile(r"\b(bound\w*|surg\w*|soar\w*|jump\w*|up|gain\w*|increas\w+|climb\w*|rose|rise\w*|vault\w*|leap\w*|grew|rocket\w*|spik\w*|swell\w*)\b", re.I)
PAT = {
    "streams": re.compile(NUM + r" (million|billion) (?:official |U\.S\. |on-demand |total |weekly )*streams"),
    "airplay": re.compile(NUM + r" (million|billion) (?:in )?(?:all-format |total |weekly )*(?:radio airplay audience impressions|airplay audience impressions|radio audience impressions|audience impressions|radio airplay audience|airplay audience|radio audience|radio reach|radio airplay|airplay reach|audience|reach|impressions)"),
    "sales_a": re.compile(r"(?:sold|selling|sells|sales of|sale of)\s+" + NUM + r"(?! million)(?!%)"),
    "sales_b": re.compile(NUM + r"(?:\s+(?:first-week|physical|digital|vinyl|CD|copies|downloads|units|singles)){0,3}\s+(?:sold|in sales|sales\b)"),
    "radio_songs_paren": re.compile(r"Radio Songs[^.()]{0,60}\(" + NUM + r" million"),
    "streaming_songs_paren": re.compile(r"Streaming Songs[^.()]{0,60}\(" + NUM + r" million"),
    "sales_c": re.compile(r"sales(?: for the week)?: " + NUM),
}
PRIOR = re.compile(r"a week earlier|a week ago|last week|previous week|prior week|week before|first week|second week|opening week|debut week|since|record|most for|highest|biggest|year ago|in 20\d\d|\b(19|20)\d\d\b", re.I)
QUOTE = re.compile(r"[“\"]([^“”\"]{1,90}?)[,.]?[”\"]")
WEEK = re.compile(r"((?:Jan|Feb|March|Mar|April|Apr|May|June|Jun|July|Jul|Aug|Sept|Sep|Oct|Nov|Dec)[a-z]*\.? \d{1,2})\s*[-–]\s*((?:(?:Jan|Feb|March|Mar|April|Apr|May|June|Jun|July|Jul|Aug|Sept|Sep|Oct|Nov|Dec)[a-z]*\.? )?\d{1,2})")


def f(x): return float(x.replace(",", ""))


def pct(txt, a, b, nxt):
    """percent change attached to a value spanning [a,b): '(up 5%...)' after, or 'by 92% to ' before."""
    seg = txt[b:min(len(txt), b + 110, nxt if nxt > b else len(txt))]
    both = "_both" if re.search(r"^[^)]{0,80}(each metric|both metrics)", seg) else ""
    if EVEN_AFTER.match(seg): return 0.0, "after" + both
    m = PCT_AFTER.match(seg)
    if m: return (1 if m.group(1) == "up" else -1) * f(m.group(2)), "after" + both
    m = PCT_BEFORE.search(txt[max(0, a - 30):a])
    if m:
        w = m.group(1); v = f(m.group(2))
        if w == "up": return v, "before"
        if w == "down": return -v, "before"
        ctx = txt[max(0, a - 160):a]
        dn = [x.start() for x in DOWNV.finditer(ctx)]; up = [x.start() for x in UPV.finditer(ctx)]
        if dn and (not up or dn[-1] > up[-1]): return -v, "before_verb"
        if up: return v, "before_verb"
        return v, "before_sign_unknown"
    return np.nan, ""


h = pd.read_parquet(os.path.join(B, "hot100_weekly.parquet")); h["cd"] = h.chart_date.dt.strftime("%Y-%m-%d")
sel = pd.read_csv(os.path.join(B, "article_selected.csv"))
rows = []; times = []
for r in sel.itertuples():
    p = os.path.join(RA, r.chart_date + ".html")
    S9 = pd.Timestamp(r.chart_date)
    t = dict(chart_date=r.chart_date, tracking_week_fri=str((S9 - pd.Timedelta(days=15)).date()), tracking_week_thu=str((S9 - pd.Timedelta(days=9)).date()),
             article_url=r.url, article_title=r.title, wp_published_utc=r.wp_published_utc, select_quality=r.select_quality,
             holdout=r.chart_date > "2026-11-13", fetched=os.path.exists(p))
    if not t["fetched"]:
        t["quality"] = "article_not_fetched"; times.append(t); continue
    s = BeautifulSoup(open(p, encoding="utf-8", errors="replace").read(), "lxml")
    mp = s.find("meta", property="article:published_time"); mm = s.find("meta", property="article:modified_time")
    t["published_utc"] = mp["content"] if mp else ""; t["modified_utc"] = mm["content"] if mm else ""
    h1 = s.find("h1"); t["page_headline"] = h1.get_text(" ", strip=True) if h1 else ""
    if t["published_utc"]:
        pu = pd.Timestamp(t["published_utc"]).tz_convert("UTC")
        t["published_et"] = pu.tz_convert("America/New_York").strftime("%Y-%m-%d %H:%M")
        t["published_weekday_et"] = pu.tz_convert("America/New_York").day_name()
        t["publish_lead_days_before_chart_date"] = (S9.date() - pu.tz_convert("America/New_York").date()).days
        t["wp_vs_meta_published_diff_s"] = (pu.tz_localize(None) - pd.Timestamp(r.wp_published_utc)).total_seconds()
    hw = h[h.cd == r.chart_date]
    titles = {norm(x.title): (int(x.rank), x.title, x.artist) for x in hw.itertuples()}
    t["hot100_available"] = len(hw) > 0
    # ordered blocks: h2 section headings + body paragraphs
    blocks = []; sec = ""
    for el in s.find_all(["h2", "p"]):
        cls = " ".join(el.get("class", [])); tx = re.sub(r"\s+", " ", el.get_text(" ", strip=True)).replace(" ,", ",").replace(" .", ".").replace(" ’", "’")
        if el.name == "h2" and not cls: sec = tx; continue
        if el.name == "p" and "paragraph" in cls and len(tx) > 20: blocks.append((sec, tx))
    full = " ".join(b[1] for b in blocks)
    # stated tracking week: first date range that follows 'United States' / 'U.S.' / 'tracking week', else first range
    wk = ""
    for b in blocks:
        m = re.search(r"(?:United States|U\.S\.|tracking week(?: of)?|week of)\s+" + WEEK.pattern, b[1])
        if m: wk = m.group(1) + "-" + m.group(2); break
    if not wk:
        m = re.search(r"\(?ending ((?:Jan|Feb|March|April|May|June|July|Aug|Sept|Oct|Nov|Dec)[a-z]*\.? \d{1,2})\)?", full)
        if m: wk = "ending " + m.group(1)
    if not wk:
        m = re.search(r"release through ((?:Jan|Feb|March|April|May|June|July|Aug|Sept|Oct|Nov|Dec)[a-z]*\.? \d{1,2})", full)
        if m: wk = "ending " + m.group(1)
    # does the stated week end on the expected tracking Thursday (chart Saturday - 9)?
    t["tracking_week_text_end_ok"] = ""
    if wk:
        e = wk.split("-")[-1].replace("ending ", "").strip(); thu = S9 - pd.Timedelta(days=9)
        if re.fullmatch(r"\d{1,2}", e): t["tracking_week_text_end_ok"] = int(e) == thu.day
        else:
            dm = re.search(r"([A-Z][a-z]+)\.? (\d{1,2})", e)
            t["tracking_week_text_end_ok"] = bool(dm) and dm.group(1)[:3] == thu.strftime("%b") and int(dm.group(2)) == thu.day
    t["tracking_week_text"] = wk
    m = re.search(r"All charts \(?dated ([A-Z][a-z]+\.? \d{1,2}(?:, \d{4})?)\)?,? will update on Billboard\.com ([^.]*?\b[A-Z][a-z]+\.? \d{1,2})", full)
    t["chart_dated_text"] = m.group(1) if m else ""; t["chart_page_update_text"] = m.group(2) if m else ""
    n_before = len(rows); last_song = None
    for bi, (sec, tx) in enumerate(blocks):
        if tx.startswith("The Hot 100 blends") or tx.startswith("Luminate, the independent"): continue
        primary = bool(re.search(r"Streams, Airplay|Airplay, Streams|Streams & Airplay|Streams, Sales|Sales, Streams|Airplay & Sales|Streams and Airplay", sec, re.I))
        quotes = [(m.start(), m.group(1).strip(" ,.")) for m in QUOTE.finditer(tx)]
        ms = []
        for k, rx in PAT.items():
            for m in rx.finditer(tx):
                v = f(m.group(1)); kind = k
                if k in ("streams", "airplay"):
                    if m.group(2) == "billion": v *= 1000
                if k == "radio_songs_paren": kind = "airplay"
                if k == "streaming_songs_paren": kind = "streams"
                if k in ("sales_a", "sales_b", "sales_c"):
                    kind = "sales"
                    if v < 500 and "," not in m.group(1): continue  # '10 sold'-type noise, years etc.
                    if re.match(r"\s*(million|billion|%)", tx[m.end(1):m.end(1) + 9]): continue
                ms.append([m.start(1), m.end(), kind, v, k])
        # drop duplicates (sales_a & sales_b on the same number; airplay generic inside radio_songs_paren)
        ms.sort(); ded = []
        for x in ms:
            if ded and x[0] == ded[-1][0]: continue
            ded.append(x)
        if not ded:
            if quotes: last_song = quotes[-1][1]
            continue
        sents = sentences(tx)
        # group matches by (song reference, sentence)
        groups = {}
        pcs = []
        for j, (a, b_, kind, v, k) in enumerate(ded):
            nxt = ded[j + 1][0] if j + 1 < len(ded) else len(tx)
            pcs.append(list(pct(tx, a, b_, nxt)))
        for j in range(1, len(ded)):  # '(down 2% week over week in each metric)' applies to the value just before as well
            if pcs[j][1].endswith("_both") and np.isnan(pcs[j - 1][0]) and ded[j][0] - ded[j - 1][1] < 12:
                pcs[j - 1] = [pcs[j][0], "after_shared"]
        for j, (a, b_, kind, v, k) in enumerate(ded):
            q = [x for x in quotes if x[0] < a]
            song = q[-1][1] if q else last_song
            ref = "quote_in_paragraph" if q else ("carried_from_previous_paragraph" if last_song else "none")
            si = max([i for i, (p0, _) in enumerate(sents) if p0 <= a] or [0])
            pc, how = pcs[j]
            groups.setdefault((song, si, ref), []).append((kind, v, pc, how, a))
        for (song, si, ref), g in groups.items():
            sent = sents[si][1].strip()
            row = dict(chart_date=r.chart_date, song_in_text=song, song_ref=ref, section_heading=sec, paragraph_no=bi,
                       is_no1_components_section=primary, raw_sentence=sent, raw_paragraph=tx if len(tx) < 1500 else tx[:1500])
            flags = []
            for kind in ("streams", "airplay", "sales"):
                vv = [x for x in g if x[0] == kind]
                if vv:
                    row[kind] = vv[0][1]; row[kind + "_pct"] = vv[0][2]
                    if vv[0][3] in ("before_verb", "before_sign_unknown"): flags.append(kind + "_pct_" + vv[0][3].replace("before_", ""))
                    if len(vv) > 1: flags.append("multi_" + kind + "_values:" + "/".join(str(x[1]) for x in vv))
            if PRIOR.search(sent): flags.append("context_words")
            if ref != "quote_in_paragraph": flags.append("song_" + ref)
            row["flags"] = ";".join(flags)
            rows.append(row)
        if quotes: last_song = quotes[-1][1]
    first_primary = next((x for x in rows[n_before:] if x["is_no1_components_section"]), None)
    for row in rows[n_before:]:
        k = norm(row["song_in_text"] or "")
        hit = titles.get(k)
        if hit is None and not len(hw) and row is first_primary and row["song_ref"] == "quote_in_paragraph":
            # Hot 100 file for this week not in the mirror yet: the '<song> Streams, Airplay & Sales' section is about the #1 song
            hit = (1, row["song_in_text"], ""); row["flags"] = (row["flags"] + ";rank_from_article_section_no_hot100_file_yet").strip(";")
        if hit is None and k:
            c = [v for kk, v in titles.items() if len(k) >= 4 and (kk.startswith(k) or k.startswith(kk) or k in kk)]
            if len(c) == 1: hit = c[0]; row["flags"] = (row["flags"] + ";title_partial_match").strip(";")
        row["hot100_rank"] = hit[0] if hit else np.nan; row["hot100_title"] = hit[1] if hit else ""; row["hot100_artist"] = hit[2] if hit else ""
    t["n_component_rows"] = len(rows) - n_before
    t["quality"] = "ok" if t["published_utc"] else "no_published_time"
    times.append(t)

T = pd.DataFrame(times)
c = pd.DataFrame(rows)
c = c.rename(columns={"streams": "streams_m", "airplay": "airplay_audience_m", "sales": "sales_units"})
for k in ["streams_m", "streams_pct", "airplay_audience_m", "airplay_pct", "sales_units", "sales_pct"]:
    if k not in c: c[k] = np.nan
c = c.merge(T[["chart_date", "tracking_week_fri", "tracking_week_thu", "tracking_week_text", "published_utc", "article_url", "holdout"]], on="chart_date", how="left")
c["n_metrics"] = c[["streams_m", "airplay_audience_m", "sales_units"]].notna().sum(axis=1)


def qual(x):
    fl = x["flags"] or ""
    if pd.isna(x.hot100_rank): return "check_song_not_matched_to_hot100"
    if "multi_" in fl or "song_" in fl: return "check_ambiguous"
    if x.is_no1_components_section and x.hot100_rank == 1 and x.n_metrics >= 2: return "auto_no1_main_sentence"
    if "context_words" in fl: return "check_context"
    return "auto"


c["quality"] = c.apply(qual, axis=1) if len(c) else ""
c["source"] = "billboard.com article text (regex)"
cols = ["chart_date", "tracking_week_fri", "tracking_week_thu", "holdout", "hot100_rank", "hot100_title", "hot100_artist", "song_in_text",
        "streams_m", "streams_pct", "airplay_audience_m", "airplay_pct", "sales_units", "sales_pct", "n_metrics", "quality", "flags",
        "is_no1_components_section", "section_heading", "tracking_week_text", "published_utc", "article_url", "raw_sentence", "raw_paragraph", "paragraph_no", "song_ref", "source"]
c = c[cols].sort_values(["chart_date", "paragraph_no"]).reset_index(drop=True)
c.to_csv(os.path.join(B, "article_components_auto.csv"), index=False, encoding="utf-8-sig")
T.to_csv(os.path.join(B, "article_times.csv"), index=False, encoding="utf-8-sig")

print("weeks selected", len(T), "| fetched", int(T.fetched.sum()), "| with published time", int((T.quality == "ok").sum()))
print("publish weekday (ET):", T.published_weekday_et.value_counts().to_dict())
pu = pd.to_datetime(T.published_utc, utc=True); hh = pu.dt.hour + pu.dt.minute / 60
print("publish hour UTC min/median/max: %.2f %.2f %.2f" % (hh.min(), hh.median(), hh.max()))
print("wp vs meta published diff (s) abs max:", T.wp_vs_meta_published_diff_s.abs().max())
print("tracking_week_text present:", int((T.tracking_week_text != "").sum()), "| weeks with 0 component rows:", list(T[T.n_component_rows == 0].chart_date))
print("component rows", len(c), "| quality", c.quality.value_counts().to_dict())

# ---- apply the hand-check file (g16_article_review_seed.py / edited by hand) -> article_components.csv
f_ = c.copy()
f_["sales_digital_units"] = np.nan; f_["sales_physical_units"] = np.nan; f_["review_note"] = ""
f_["quality"] = "unreviewed_" + f_.quality
rp = os.path.join(B, "article_components_review.csv")
n_applied = 0
if os.path.exists(rp):
    rv = pd.read_csv(rp, dtype=str).fillna("")
    key = f_.chart_date + "|" + f_.paragraph_no.astype(str) + "|" + f_.raw_sentence.str[:40]
    for x in rv.itertuples():
        ix = f_.index[key == f"{x.chart_date}|{x.paragraph_no}|{x.sentence_prefix}"]
        if len(ix) != 1: print("  review row not matched:", x.chart_date, x.paragraph_no, x.sentence_prefix[:30]); continue
        i = ix[0]; n_applied += 1
        f_.loc[i, "quality"] = {"ok": "hand_checked", "fix": "hand_corrected", "reject": "hand_rejected", "duplicate": "hand_duplicate"}[x.verdict]
        f_.loc[i, "review_note"] = x.note
        if x.verdict == "fix":
            if x.set_hot100_rank: f_.loc[i, ["hot100_rank", "hot100_title", "hot100_artist"]] = [float(x.set_hot100_rank), x.set_hot100_title, x.set_hot100_artist]
            for k in ("sales_units", "sales_digital_units", "sales_physical_units"):
                v = getattr(x, "set_" + k)
                if v: f_.loc[i, k] = float(v)
# use_row: rows a model may consume. Rejected / duplicate / unreviewed 'check_*' rows are kept only for the audit trail.
f_["use_row"] = f_.quality.isin(["hand_checked", "hand_corrected", "unreviewed_auto"])
cols2 = ["chart_date", "tracking_week_fri", "tracking_week_thu", "holdout", "hot100_rank", "hot100_title", "hot100_artist", "song_in_text",
         "streams_m", "streams_pct", "airplay_audience_m", "airplay_pct", "sales_units", "sales_pct", "sales_digital_units", "sales_physical_units",
         "n_metrics", "use_row", "quality", "flags", "review_note", "is_no1_components_section", "section_heading", "tracking_week_text",
         "published_utc", "article_url", "raw_sentence", "raw_paragraph", "paragraph_no", "song_ref", "source"]
f_ = f_[cols2]
f_.to_csv(os.path.join(B, "article_components.csv"), index=False, encoding="utf-8-sig")
print("review rows applied:", n_applied, "| final quality:", f_.quality.value_counts().to_dict(), "| use_row:", int(f_.use_row.sum()))
u = f_[f_.use_row]
for rk in (1, 2):
    g = u[u.hot100_rank == rk].groupby("chart_date")[["streams_m", "airplay_audience_m", "sales_units"]].max()
    print(f"usable #{rk}: weeks", len(g), "| streams", int(g.streams_m.notna().sum()), "airplay", int(g.airplay_audience_m.notna().sum()), "sales", int(g.sales_units.notna().sum()),
          "| all three", int(g.notna().all(axis=1).sum()))
print("usable rows by Hot 100 rank:", u.hot100_rank.value_counts().sort_index().to_dict())
print("holdout weeks in file:", sorted(f_[f_.holdout].chart_date.unique()))
