import requests, time, sys, os, re
UA={'User-Agent':'Mozilla/5.0 (compatible; research-probe/1.0)'}
D=r"strategy/data_ext/probe_leading/raw"
os.makedirs(D,exist_ok=True)
def wb(url,ts,name):
    p=os.path.join(D,name)
    if os.path.exists(p) and os.path.getsize(p)>500: return open(p,encoding='utf-8',errors='replace').read()
    for a in range(3):
        try:
            r=requests.get(f'https://web.archive.org/web/{ts}id_/{url}',headers=UA,timeout=90)
            if r.status_code==200:
                open(p,'wb').write(r.content); time.sleep(2)
                return r.content.decode('utf-8','replace')
            print('  http',r.status_code,url); time.sleep(5)
        except Exception as e:
            print('  err',str(e)[:100]); time.sleep(8)
    return ''
if __name__=='__main__':
    jobs=[
     ('https://music.apple.com/us/playlist/top-100-usa/pl.606afcbb70264d2eb2b51d8dbcfa6a12','20260315','am_top100_usa_20260315.html'),
     ('https://music.apple.com/us/playlist/top-100-global/pl.d25f5d1181894928af76c85c967f8f31','20251220','am_top100_global_20251220.html'),
     ('https://kworb.net/radio/','20260315','kworb_radio_20260315.html'),
     ('https://kworb.net/pop/','20260315','kworb_pop_20260315.html'),
     ('https://kworb.net/charts/apple_s/us.html','20260215','kworb_apple_us_20260215.html'),
     ('https://kworb.net/apple_songs/','20260515','kworb_apple_songs_20260515.html'),
     ('https://open.spotify.com/playlist/37i9dQZF1DXcBWIGoYBM5M','20260315','sp_tth_20260315.html'),
     ('https://genius.com/','20260315','genius_20260315.html'),
     ('https://www.last.fm/charts','20260315','lastfm_charts_20260315.html'),
     ('https://www.shazam.com/charts/top-200/united-states','20260415','shazam_us_20260415.html'),
     ('https://kworb.net/spotify/listeners.html','20260315','kworb_listeners_20260315.html'),
     ('https://www.billboard.com/charts/billboard-global-200/','20260315','bb_global200_20260315.html'),
     ('https://www.billboard.com/charts/hot-100/','20260315','bb_hot100_20260315.html'),
     ('https://kworb.net/spotify/country/us_daily.html','20260315','kworb_us_daily_20260315.html'),
     ('https://ads.tiktok.com/business/creativecenter/inspiration/popular/music/pc/en','20260215','tiktok_cc_20260215.html'),
     ('https://charts.youtube.com/charts/TopSongs/us/weekly','20260315','yt_charts_us_20260315.html'),
     ('https://kworb.net/youtube/insights/us.html','20260315','kworb_yt_us_20260315.html'),
     ('https://www.melon.com/chart/index.htm','20260315','melon_20260315.html'),
    ]
    for u,ts,n in jobs:
        t=wb(u,ts,n)
        print(n,len(t)); sys.stdout.flush()
