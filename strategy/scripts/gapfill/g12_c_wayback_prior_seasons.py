"""G12 (c): Wayback captures of kworb Spotify chart pages for prior holiday seasons.
Pages: global_daily, us_daily (15 Nov .. 5 Jan) and global_weekly, us_weekly (15 Nov .. 20 Jan) for seasons 2023-24 and 2024-25.
Step 1: CDX inventory  -> data_ext/holiday/raw/cdx/cdx_<page>_<season>.json   (cached)
Step 2: download one capture per distinct digest (raw, id_ modifier) -> data_ext/holiday/raw/wb/<page>/<timestamp>.html (cached)
Re-runnable; >= 6.5 s between web.archive.org requests; exponential back-off; gives up on a capture after 6 tries and reports it.
Usage: python g12_c_wayback_prior_seasons.py            (parse step is g12_d_parse_prior_seasons.py)
"""
import os, sys, time, json
import requests

ST = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
RAW = os.path.join(ST, "data_ext", "holiday", "raw")
CDXD = os.path.join(RAW, "cdx"); os.makedirs(CDXD, exist_ok=True)
H = {"User-Agent": "Mozilla/5.0 research-script"}
GAP = 6.5
SEASONS = {"2023-24": ("2023", "2024"), "2024-25": ("2024", "2025")}
PAGES = {"global_daily": "0105", "us_daily": "0105", "global_weekly": "0120", "us_weekly": "0120"}
_last = [0.0]


def wb_get(url, params=None, timeout=90):
    """polite GET with spacing + back-off. returns Response or None"""
    wait = 15
    for attempt in range(6):
        dt = time.time() - _last[0]
        if dt < GAP:
            time.sleep(GAP - dt)
        try:
            r = requests.get(url, params=params, headers=H, timeout=timeout)
            _last[0] = time.time()
            if r.status_code == 200:
                return r
            print("  status", r.status_code, url[-70:], flush=True)
            if r.status_code == 404:
                return None
        except Exception as e:
            _last[0] = time.time()
            print("  err", repr(e)[:90], flush=True)
        time.sleep(wait); wait = min(wait * 2, 300)
    return None


def main():
    todo = []
    for page, end_md in PAGES.items():
        for season, (y0, y1) in SEASONS.items():
            fp = os.path.join(CDXD, f"cdx_{page}_{season}.json")
            if not os.path.exists(fp):
                r = wb_get("https://web.archive.org/cdx/search/cdx",
                           params={"url": f"kworb.net/spotify/country/{page}.html", "output": "json",
                                   "from": y0 + "1115", "to": y1 + end_md,
                                   "fl": "timestamp,original,statuscode,digest,length,mimetype"})
                if r is None:
                    print("CDX FAILED", page, season, flush=True); continue
                txt = r.text.strip() or "[]"
                json.loads(txt)
                open(fp, "w", encoding="utf-8").write(txt)
            js = json.load(open(fp, encoding="utf-8"))
            rows = [dict(zip(js[0], x)) for x in js[1:]] if len(js) > 1 else []
            ok = [x for x in rows if x["statuscode"] == "200"]
            seen = set(); uniq = []
            for x in ok:
                if x["digest"] in seen:
                    continue
                seen.add(x["digest"]); uniq.append(x)
            days = {x["timestamp"][:8] for x in ok}
            print(f"CDX {page} {season}: rows {len(rows)} status200 {len(ok)} distinct_digests {len(uniq)} distinct_capture_days {len(days)}", flush=True)
            todo += [(page, x["timestamp"]) for x in uniq]
    print("captures wanted:", len(todo), flush=True)
    have = fail = 0
    for i, (page, ts) in enumerate(todo):
        d = os.path.join(RAW, "wb", page); os.makedirs(d, exist_ok=True)
        fp = os.path.join(d, ts + ".html")
        if os.path.exists(fp) and os.path.getsize(fp) > 5000:
            have += 1; continue
        r = wb_get(f"https://web.archive.org/web/{ts}id_/https://kworb.net/spotify/country/{page}.html", timeout=60)
        if r is not None and len(r.content) > 5000:
            open(fp, "wb").write(r.content); have += 1
        else:
            fail += 1; print("  FAILED", page, ts, flush=True)
        if i % 20 == 0:
            print(f"progress {i}/{len(todo)} have {have} fail {fail}", flush=True)
    print(f"DONE wanted {len(todo)} have {have} failed {fail}", flush=True)


if __name__ == "__main__":
    main()
