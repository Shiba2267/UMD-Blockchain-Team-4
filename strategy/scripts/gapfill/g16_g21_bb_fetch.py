"""G16 step 2 + G21 step 1: fetch from billboard.com at ONE request / >=4.2 s (single process so the rate is shared):
  (a) the Hot 100 announcement article per chart Saturday (selected from article_candidates.csv, see select_articles)
      -> data_ext/billboard/raw/articles/<chart_date>.html ; selection table -> data_ext/billboard/article_selected.csv
  (b) component chart pages radio-songs / streaming-songs / digital-song-sales for each chart Saturday
      -> data_ext/billboard/raw/component/<chart>_<chart_date>.html
Re-runnable: cached files are skipped. Stops on 3 consecutive hard failures or any 401/403 (block) and reports.
Usage: python g16_g21_bb_fetch.py [first_chart_date] [last_chart_date] [--only articles|component]"""
import sys, os, re, time, shutil, unicodedata, datetime as dt, requests, pandas as pd
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
S = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
B = os.path.join(S, "data_ext", "billboard")
RA = os.path.join(B, "raw", "articles"); RC = os.path.join(B, "raw", "component")
os.makedirs(RA, exist_ok=True); os.makedirs(RC, exist_ok=True)
PROBE = os.path.join(S, "data_ext", "probe_billboard")
H = {"User-Agent": "Mozilla/5.0 research-script", "Accept": "text/html"}
GAP = 4.2
args = [a for a in sys.argv[1:] if not a.startswith("--")]
only = sys.argv[sys.argv.index("--only") + 1] if "--only" in sys.argv else None
first = dt.date.fromisoformat(args[0]) if len(args) > 0 else dt.date(2025, 10, 4)
today = dt.datetime.now(dt.timezone.utc).date()
last = dt.date.fromisoformat(args[1]) if len(args) > 1 else today + dt.timedelta(days=6)
CHARTS = ["streaming-songs", "radio-songs", "digital-song-sales"]


def norm(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


SPANISH = re.compile(r"\b(de|del|el|los|las|semanas?|canciones|éxitos|exitos|tras|cima|lidera|debuta|llega|regresa)\b")
LISTICLE = re.compile(r"^(here|every|all |the |these|which|why|will|after |ahead |from |\d+ |songwriter)|biggest|year-end|ranked|records that|greatest|top \d+ .*hits|honor roll|staff|critic", re.I)
CHARTY = re.compile(r"no\. ?1|atop|tops|leads|rules|top 2|top 12", re.I)


def select_articles():
    """One article per chart week. score = +3 title names that week's Hot 100 #1 song, +2 chart-news verb,
    -5 Spanish edition, -3 listicle pattern; ties -> earliest published. select_quality records how it was chosen."""
    c = pd.read_csv(os.path.join(B, "article_candidates.csv"))
    h = pd.read_parquet(os.path.join(B, "hot100_weekly.parquet"))
    h1 = {str(r.chart_date.date()): norm(r.title) for r in h[h["rank"] == 1].itertuples()}
    out = []
    for cd, g in c.groupby("chart_date"):
        g = g.copy(); n1 = h1.get(cd)
        def score(t):
            tl = t.lower(); s = 0
            if n1 and n1 in norm(t): s += 3
            if CHARTY.search(t): s += 2
            if SPANISH.search(tl): s -= 5
            if LISTICLE.search(t.strip()): s -= 3
            return s
        g["score"] = g.title.map(score)
        g = g.sort_values(["score", "published_utc"], ascending=[False, True])
        r = g.iloc[0]
        q = "ok" if (r.score >= 5) else ("no_hot100_ref_yet" if n1 is None and r.score >= 2 else "review")
        out.append(dict(chart_date=cd, url=r.url, wp_id=r.wp_id, wp_published_utc=r.published_utc, title=r.title,
                        select_score=r.score, n_candidates=len(g), select_quality=q))
    s = pd.DataFrame(out)
    s.to_csv(os.path.join(B, "article_selected.csv"), index=False)
    return s


state = {"last": 0.0, "fails": 0, "n": 0}


def polite_get(url):
    """returns (status, bytes|None). Raises SystemExit when the host blocks."""
    wait = 20
    for attempt in range(5):
        dtm = time.time() - state["last"]
        if dtm < GAP: time.sleep(GAP - dtm)
        try:
            r = requests.get(url, headers=H, timeout=60); code = r.status_code; body = r.content
        except Exception as e:
            code = -1; body = None; print("  ERR", repr(e)[:120], flush=True)
        state["last"] = time.time(); state["n"] += 1
        if code == 200: state["fails"] = 0; return code, body
        if code == 404: return code, None
        if code in (401, 403):
            print("BLOCKED", code, url, "- stopping", flush=True); raise SystemExit(2)
        print("  status", code, "retry in", wait, flush=True); time.sleep(wait); wait *= 2
    state["fails"] += 1
    if state["fails"] >= 3: print("host keeps refusing - stopping", flush=True); raise SystemExit(3)
    return code, None


sats = []; d = first
while d <= last:
    if d.weekday() == 5: sats.append(d)
    d += dt.timedelta(days=1)

if only in (None, "articles"):
    sel = select_articles()
    print("selected", len(sel), "articles;", (sel.select_quality != "ok").sum(), "not 'ok'", flush=True)
    for r in sel.itertuples():
        if not (str(first) <= r.chart_date <= str(last)): continue
        p = os.path.join(RA, r.chart_date + ".html")
        if os.path.exists(p) and os.path.getsize(p) > 20000: continue
        code, body = polite_get(r.url)
        if code == 200 and len(body) > 20000:
            open(p, "wb").write(body); print("article", r.chart_date, 200, len(body), flush=True)
        else:
            print("article", r.chart_date, "FAILED", code, flush=True)

if only in (None, "component"):
    for d in sats:
        for ch in CHARTS:
            p = os.path.join(RC, f"{ch}_{d}.html")
            if os.path.exists(p) and os.path.getsize(p) > 20000: continue
            pp = os.path.join(PROBE, f"bb_{ch.replace('-', '_')}_{d}.html")
            if os.path.exists(pp): shutil.copyfile(pp, p); continue
            # the page for a chart date is public from the Tuesday before (S-4); earlier it redirects to the latest chart
            if d - dt.timedelta(days=4) > today: continue
            code, body = polite_get(f"https://www.billboard.com/charts/{ch}/{d}/")
            want = f"Week of {d.strftime('%B')} {d.day}, {d.year}".encode()
            if code == 200 and (b"o-chart-results-list-row-container" not in body or want not in body):
                # billboard.com answers 200 with an empty chart shell until the chart is posted (Tuesday S-4): do not cache it
                print("chart", ch, d, "NOT_PUBLISHED_YET (200, no rows for this week)", len(body), flush=True)
            elif code == 200 and len(body) > 20000:
                open(p, "wb").write(body); print("chart", ch, d, 200, len(body), flush=True)
            else:
                print("chart", ch, d, "FAILED", code, flush=True)
print("done; requests made:", state["n"], flush=True)
