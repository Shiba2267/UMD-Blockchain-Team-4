"""G15 fetch: kworb radio archive pages kworb.net/radio/archives/<YYYYMMDD>.html -> data_ext/billboard/raw/kworb_radio/.
Re-runnable: skips cached days; seeds the cache from the probe samples. >=2.5s between requests, back-off on 429/5xx.
Usage: python g15_radio_fetch.py [start YYYY-MM-DD] [end YYYY-MM-DD]"""
import sys, os, time, shutil, glob, datetime as dt, requests
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
S = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
RAW = os.path.join(S, "data_ext", "billboard", "raw", "kworb_radio"); os.makedirs(RAW, exist_ok=True)
PROBE = os.path.join(S, "data_ext", "probe_billboard")
H = {"User-Agent": "Mozilla/5.0 research-script"}
start = dt.date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else dt.date(2025, 10, 1)
end = dt.date.fromisoformat(sys.argv[2]) if len(sys.argv) > 2 else dt.datetime.utcnow().date()
# seed from probe
for p in glob.glob(os.path.join(PROBE, "kworb_radio", "*.html")) + glob.glob(os.path.join(PROBE, "kworb_radio_2*.html")):
    day = os.path.basename(p).replace("kworb_radio_", "")
    q = os.path.join(RAW, day)
    if not os.path.exists(q): shutil.copyfile(p, q)
miss404 = os.path.join(RAW, "_missing_404.txt")
known404 = set(open(miss404).read().split()) if os.path.exists(miss404) else set()
d = start; n_get = 0; fails = 0
while d <= end:
    day = d.strftime("%Y%m%d"); p = os.path.join(RAW, day + ".html"); d += dt.timedelta(days=1)
    if os.path.exists(p) and os.path.getsize(p) > 5000: continue
    # 404s are retried only for the last 5 days (page may not exist yet)
    if day in known404 and (end - dt.datetime.strptime(day, "%Y%m%d").date()).days > 5: continue
    if os.path.exists(os.path.join(RAW, "_empty_at_source", day + ".html")) and "--retry-empty" not in sys.argv: continue
    wait = 10
    for attempt in range(6):
        try:
            r = requests.get(f"https://kworb.net/radio/archives/{day}.html", headers=H, timeout=40); code = r.status_code
        except Exception as e:
            code = -1; print(day, "ERR", repr(e)[:120], flush=True)
        n_get += 1
        if code == 200 and len(r.content) > 5000:
            open(p, "wb").write(r.content); print(day, 200, len(r.content), flush=True); fails = 0; break
        if code == 200 and b"Billboard Radio Songs Estimates" in r.content and attempt >= 1:
            # kworb serves a valid page shell with no table for some days (seen twice in a row) -> empty at source, keep the raw shell
            os.makedirs(os.path.join(RAW, "_empty_at_source"), exist_ok=True)
            open(os.path.join(RAW, "_empty_at_source", day + ".html"), "wb").write(r.content)
            print(day, "EMPTY_AT_SOURCE", len(r.content), flush=True); fails = 0; break
        if code == 404:
            known404.add(day); open(miss404, "w").write("\n".join(sorted(known404))); print(day, 404, flush=True); break
        print(day, "status", code, "retry in", wait, flush=True); time.sleep(wait); wait *= 2
    else:
        fails += 1; print(day, "GAVE UP", flush=True)
        if fails >= 3: print("host keeps refusing - stopping", flush=True); break
    time.sleep(2.6)
print("done; requests made:", n_get, "| cached files:", len(glob.glob(os.path.join(RAW, "2*.html"))), flush=True)
