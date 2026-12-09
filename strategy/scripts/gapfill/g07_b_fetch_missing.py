"""G07 step b (optional, <= 6 requests): look up Spotify track ids for the Polymarket songs that have no track id anywhere on disk.

Source: kworb artist song lists  https://kworb.net/spotify/artist/<artist_id>_songs.html  (artist ids taken from chart pages on disk).
Polite: generic UA, >= 3s between requests, cached in data_ext/xwalk/raw/, cached files are never re-fetched.
Output: data_ext/xwalk/work/kworb_artist_song_hits.csv
"""
import re, time, html
import pandas as pd, requests
from g07_common import XW, WORK, tbase

RAW = XW / "raw"
RAW.mkdir(exist_ok=True)
UA = {"User-Agent": "Mozilla/5.0 research-script"}
# (artist name, Spotify artist id as printed on kworb chart pages on disk, title wanted)
WANT = [("Cardi B", "4kYSro6naA4h99UJvo89HB", "Don't Chart"),
        ("Drake", "3TVXtAsR1Inumwj472S9r4", "Hate Sleeping Alone"),
        ("Gunna", "2hlmm7s2ICUX0LVIhVFlZQ", "Pop It")]
rows = []
last = 0
for artist, aid, title in WANT:
    p = RAW / f"kworb_artist_{aid}_songs.html"
    if not p.exists():
        for i in range(4):
            time.sleep(max(0, 3.0 - (time.time() - last)))
            r = requests.get(f"https://kworb.net/spotify/artist/{aid}_songs.html", headers=UA, timeout=60)
            last = time.time()
            if r.status_code == 200:
                p.write_bytes(r.content)
                break
            print("HTTP", r.status_code, artist, "back-off", 10 * 2 ** i)
            if r.status_code == 404:
                break
            time.sleep(10 * 2 ** i)
    if not p.exists():
        print("no page for", artist)
        continue
    t = p.read_bytes().decode("utf-8", "replace")
    found = re.findall(r'open\.spotify\.com/track/([A-Za-z0-9]{22})"[^>]*>([^<]*)</a>(.*?)</tr>', t, re.S)
    if not found:
        found = [(a, b, c) for a, b, c in re.findall(r'track/([A-Za-z0-9]{22})[^>]*>([^<]*)</a>(.*?)</tr>', t, re.S)]
    print(artist, "page rows:", len(found))
    for tid, ti, rest in found:
        ti = html.unescape(ti)
        if tbase(ti) == tbase(title) or tbase(title) in tbase(ti):
            nums = re.findall(r"<td>([\d,]+)</td>", rest)
            rows.append(dict(artist=artist, artist_id=aid, wanted=title, track_id=tid, title=ti,
                             total_streams=nums[0].replace(",", "") if nums else "", daily_streams=nums[1].replace(",", "") if len(nums) > 1 else "",
                             source=f"kworb.net/spotify/artist/{aid}_songs.html", file=p.name))
out = pd.DataFrame(rows)
out.to_csv(WORK / "kworb_artist_song_hits.csv", index=False, encoding="utf-8-sig")
print(out.to_string() if len(out) else "no hits")
