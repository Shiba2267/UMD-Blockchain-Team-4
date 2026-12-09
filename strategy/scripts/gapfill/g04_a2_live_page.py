"""G04 step a2: one GET of the live kworb global_daily.html (newest chart day, with D-1 and D-7 derivable).
Saved as data_ext/spotify/raw_kworb/charts/<UTC stamp>/global_daily.html is G02's layout; to stay out of G02's folders
this script writes data_ext/spotify/raw/g04_kworb_live/global_daily_<UTC stamp>.html. Skips if a copy younger than 6 h exists."""
import os, glob, time, datetime as dt
from g03_common import RAW, polite_get

D = os.path.join(RAW, "g04_kworb_live"); os.makedirs(D, exist_ok=True)
fs = sorted(glob.glob(os.path.join(D, "global_daily_*.html")))
if fs and time.time() - os.path.getmtime(fs[-1]) < 6 * 3600:
    print("fresh copy exists", fs[-1])
else:
    r = polite_get("https://kworb.net/spotify/country/global_daily.html")
    ts = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%d%H%M%S")
    fp = os.path.join(D, f"global_daily_{ts}.html")
    open(fp, "wb").write(r.content)
    print("saved", fp, len(r.content), "Last-Modified:", r.headers.get("Last-Modified"))
