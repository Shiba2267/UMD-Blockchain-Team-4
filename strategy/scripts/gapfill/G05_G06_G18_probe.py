"""One-off endpoint probe for the forward collectors (G05/G06/G18). Caches raw bodies; skips cached."""
import requests, time, pathlib, json, sys
OUT = pathlib.Path(__file__).resolve().parents[2] / "data_ext" / "live" / "raw_probe"
OUT.mkdir(parents=True, exist_ok=True)
UA = {"User-Agent": "Mozilla/5.0 research-script"}
T = {
 "kworb_global_daily.html": "https://kworb.net/spotify/country/global_daily.html",
 "kworb_radio.html": "https://kworb.net/radio/",
 "kworb_apple_us.html": "https://kworb.net/charts/apple_s/us.html",
 "kworb_itunes_us.html": "https://kworb.net/charts/itunes/us.html",
 "kworb_apple_songs.html": "https://kworb.net/apple_songs/",
 "spotify_public.json": "https://charts-spotify-com-service.spotify.com/public/v0/charts",
 "billboard_hot100.html": "https://www.billboard.com/charts/hot-100/",
 "shazam_us.csv": "https://www.shazam.com/services/charts/csv/top-200/united-states",
 "shazam_world.csv": "https://www.shazam.com/services/charts/csv/top-200/world",
 "apple_rss_us.json": "https://rss.applemarketingtools.com/api/v2/us/music/most-played/100/songs.json",
 "itunes_rss_us.json": "https://itunes.apple.com/us/rss/topsongs/limit=100/json",
 "gamma_open.json": "https://gamma-api.polymarket.com/events?tag_id=100&closed=false&limit=50&offset=0&order=id&ascending=true",
}
for name, url in T.items():
    p = OUT / name
    if p.exists():
        print("cached", name, p.stat().st_size); continue
    try:
        r = requests.get(url, headers=UA, timeout=60)
        print(name, r.status_code, len(r.content), {k: v for k, v in r.headers.items() if k.lower() in ("last-modified", "content-type", "etag", "date", "age", "cache-control")})
        if r.status_code == 200:
            p.write_bytes(r.content)
    except Exception as e:
        print(name, "ERR", repr(e))
    time.sleep(2.6 if "kworb" in url else 0.5)
