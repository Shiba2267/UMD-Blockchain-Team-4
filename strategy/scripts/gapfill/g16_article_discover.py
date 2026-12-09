"""G16 step 1: discover the Billboard Hot 100 top-10 announcement article for every chart Saturday.
Source: Billboard WordPress REST, post type pmc_list, filtered by publish window (Sun S-6 .. Thu S-2, UTC).
(The `search` parameter of this API is broken, date filtering works.) Raw JSON cached per week in
data_ext/billboard/raw/wp_pmc_list/<chart_date>.json. Output: data_ext/billboard/article_candidates.csv
Usage: python g16_article_discover.py [first_chart_date] [last_chart_date]"""
import sys, os, json, time, html, re, datetime as dt, requests, pandas as pd
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
S = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
B = os.path.join(S, "data_ext", "billboard"); RAW = os.path.join(B, "raw", "wp_pmc_list"); os.makedirs(RAW, exist_ok=True)
H = {"User-Agent": "Mozilla/5.0 research-script"}
first = dt.date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else dt.date(2025, 10, 4)
today = dt.datetime.utcnow().date()
last = dt.date.fromisoformat(sys.argv[2]) if len(sys.argv) > 2 else today + dt.timedelta(days=6)
def get(url):
    wait = 15
    for a in range(5):
        try:
            r = requests.get(url, headers=H, timeout=60)
            if r.status_code == 200: return r
            print("  status", r.status_code, "retry in", wait, flush=True)
            if r.status_code in (401, 403): return r
        except Exception as e: print("  ERR", repr(e)[:100], flush=True)
        time.sleep(wait); wait *= 2
    return None
rows = []; d = first
while d <= last:
    if d.weekday() != 5: d += dt.timedelta(days=1); continue
    lo, hi = d - dt.timedelta(days=6), d - dt.timedelta(days=2)
    if lo > today: break
    p = os.path.join(RAW, f"{d}.json")
    complete = hi < today  # window fully in the past -> cache is final
    if not (os.path.exists(p) and (complete and json.load(open(p, encoding="utf-8")).get("complete"))):
        items = []; page = 1
        while True:
            u = (f"https://www.billboard.com/wp-json/wp/v2/pmc_list?after={lo}T00:00:00&before={hi}T23:59:59"
                 f"&per_page=100&page={page}&_fields=id,date_gmt,modified_gmt,link,slug,title")
            r = get(u); time.sleep(4.0)
            if r is None or r.status_code != 200: print(d, "FAILED"); items = None; break
            j = r.json(); items += j
            if len(j) < 100: break
            page += 1
        if items is None: d += dt.timedelta(days=7); continue
        json.dump({"chart_date": str(d), "window": [str(lo), str(hi)], "complete": complete, "fetched_utc": dt.datetime.utcnow().isoformat(), "items": items}, open(p, "w", encoding="utf-8"))
        print(d, "fetched", len(items), flush=True)
    for x in json.load(open(p, encoding="utf-8"))["items"]:
        t = html.unescape(x["title"]["rendered"]).replace("\xa0", " ")
        if re.search(r"hot[ -]100", t + " " + x["slug"], re.I):
            rows.append(dict(chart_date=str(d), wp_id=x["id"], published_utc=x["date_gmt"], modified_utc=x["modified_gmt"], url=x["link"], slug=x["slug"], title=t))
    d += dt.timedelta(days=7)
c = pd.DataFrame(rows)
c.to_csv(os.path.join(B, "article_candidates.csv"), index=False)
print(len(c), "candidates over", c.chart_date.nunique(), "weeks")
