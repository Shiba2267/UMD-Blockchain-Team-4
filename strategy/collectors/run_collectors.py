"""Forward-only collectors, single entry point (worklist G05, G06, G18).

  python run_collectors.py --once                      one pass of everything: books, publication poll, daily charts
  python run_collectors.py --once --only books         one order-book snapshot (what a 1-minute scheduler should call)
  python run_collectors.py --once --only publication   one publication poll (5-minute scheduler, 12:00-22:00 UTC)
  python run_collectors.py --once --only daily         daily chart snapshots not yet taken today (UTC)
  python run_collectors.py --loop                      foreground loop: books every 60 s, publication every 300 s
                                                       inside 12:00-22:00 UTC, daily charts once per UTC day
Options: --force (ignore "already collected today" and the Billboard throttle), --books-interval, --pub-interval,
         --pub-hours 12-22, --daily-hour 20, --max-minutes N (stop the loop after N minutes), --no-g02,
         --window-only (with --once: skip the publication poll outside --pub-hours UTC; for schedulers)

The loop runs in the foreground and stops with Ctrl+C; nothing is installed or scheduled by this script.
"""
import argparse
import os
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import books  # noqa: E402
import daily_charts  # noqa: E402
import publication  # noqa: E402
from common import log, utcnow  # noqa: E402

TASKS = ("books", "publication", "daily")


def safe(name, fn, *a, **k):
    try:
        return fn(*a, **k)
    except Exception as e:
        log.error("%s: FAILED %r", name, e)
        return None


def run_once(only, force, with_g02, pub_hours=None):
    out = {}
    if "books" in only:
        out["books"] = safe("books", books.snapshot)
    if "publication" in only:
        if pub_hours and not (pub_hours[0] <= utcnow().hour < pub_hours[1]):
            out["publication"] = "outside window, skipped"
        else:
            # scheduled runs (--window-only) keep the Billboard throttle; a manual --once polls everything
            out["publication"] = safe("publication", publication.poll, force=not pub_hours or force)
    if "daily" in only:
        out["daily"] = safe("daily", daily_charts.collect, force=force, with_g02=with_g02)
    return out


def slow_worker(stop, args, only):
    """Publication polls and the daily snapshot run here so that slow hosts never delay a book snapshot."""
    h0, h1 = (int(x) for x in args.pub_hours.split("-"))
    next_pub = next_daily = 0.0
    while not stop.is_set():
        now = utcnow()
        if "publication" in only and h0 <= now.hour < h1 and time.time() >= next_pub:
            next_pub = time.time() + args.pub_interval
            safe("publication", publication.poll)
        if "daily" in only and now.hour >= args.daily_hour and time.time() >= next_daily:
            # sources already collected today are skipped inside collect(); failed ones are retried every 30 min
            next_daily = time.time() + 1800
            safe("daily", daily_charts.collect, with_g02=not args.no_g02)
        stop.wait(5)


def run_loop(args, only):
    stop = threading.Event()
    th = threading.Thread(target=slow_worker, args=(stop, args, only), daemon=True)
    th.start()
    t_end = time.time() + args.max_minutes * 60 if args.max_minutes else None
    log.info("loop started (tasks=%s, books every %ss, publication every %ss in %s UTC, daily at >= %02d:00 UTC)",
             ",".join(only), args.books_interval, args.pub_interval, args.pub_hours, args.daily_hour)
    try:
        while t_end is None or time.time() < t_end:
            t0 = time.time()
            if "books" in only:
                safe("books", books.snapshot)
            time.sleep(max(1.0, args.books_interval - (time.time() - t0)))
    except KeyboardInterrupt:
        log.info("loop interrupted by user")
    finally:
        stop.set()
        th.join(timeout=120)
        log.info("loop stopped")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--once", action="store_true")
    g.add_argument("--loop", action="store_true")
    ap.add_argument("--only", default=",".join(TASKS), help="comma list of: books,publication,daily")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--no-g02", action="store_true")
    ap.add_argument("--books-interval", type=float, default=60)
    ap.add_argument("--pub-interval", type=float, default=300)
    ap.add_argument("--pub-hours", default="12-22")
    ap.add_argument("--daily-hour", type=int, default=20)
    ap.add_argument("--max-minutes", type=float, default=0)
    ap.add_argument("--window-only", action="store_true",
                    help="with --once: skip the publication poll outside --pub-hours (UTC); for 5-minute schedulers")
    args = ap.parse_args()
    only = [t for t in args.only.split(",") if t]
    bad = [t for t in only if t not in TASKS]
    if bad:
        ap.error(f"unknown task(s): {bad}")
    if args.once:
        hrs = tuple(int(x) for x in args.pub_hours.split("-")) if args.window_only else None
        out = run_once(only, args.force, not args.no_g02, hrs)
        failed = [k for k, v in out.items() if v is None]
        if isinstance(out.get("daily"), dict):
            for k, v in out["daily"].items():
                print(f"  daily {k}: {v}")
            failed += [f"daily:{k}" for k, v in out["daily"].items() if str(v).startswith("ERR")]
        print("books:", out.get("books"), "| publication rows:", out.get("publication"), "| failed:", failed or "none")
        sys.exit(1 if failed else 0)
    run_loop(args, only)


if __name__ == "__main__":
    main()
