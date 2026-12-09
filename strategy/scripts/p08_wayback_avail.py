"""Wayback availability probe (archive.org/wayback/available) - web.archive.org itself is unreachable from this network."""
import requests,time,pandas as pd,os,sys
D=r"C:\Users\Sheam\Blockchain Project\UMD-Blockchain-Team-4\strategy\data_ext\probe_billboard"
H={'User-Agent':'chart-research-script/0.1'}
pages={'kworb_spotify_us_daily':('kworb.net/spotify/country/us_daily.html',3),'kworb_spotify_us_weekly':('kworb.net/spotify/country/us_weekly.html',7),
 'kworb_itunes_us':('kworb.net/charts/itunes/us.html',7),'kworb_apple_us':('kworb.net/charts/apple_s/us.html',7),'kworb_youtube_us_weekly':('kworb.net/youtube/insights/us.html',7),
 'hdd_song_revenue':('hitsdailydouble.com/charts/song-revenue',14),'billboard_hot100':('billboard.com/charts/hot-100/',7)}
out=[]
for name,(url,step) in pages.items():
    for d in pd.date_range('2025-10-03','2026-11-27',freq=f'{step}D'):
        ts=d.strftime('%Y%m%d')+'120000'
        for attempt in range(3):
            try:
                r=requests.get('http://archive.org/wayback/available',params={'url':url,'timestamp':ts},headers=H,timeout=30); j=r.json(); break
            except Exception as e: j=None; time.sleep(3)
        c=(j or {}).get('archived_snapshots',{}).get('closest') if j else None
        out.append(dict(page=name,target=ts[:8],snap=c['timestamp'] if c else None,ok=j is not None)); time.sleep(0.35)
    print(name,'done',flush=True)
df=pd.DataFrame(out); df.to_csv(os.path.join(D,'wayback_availability_probe.csv'),index=False)
df['gap_days']=(pd.to_datetime(df.snap.str[:8])-pd.to_datetime(df.target)).dt.total_seconds().abs()/86400
print(df.groupby('page').agg(n=('target','size'),api_ok=('ok','sum'),has_snap=('snap',lambda s:s.notna().sum()),within1d=('gap_days',lambda s:(s<=1).sum()),within3d=('gap_days',lambda s:(s<=3).sum()),median_gap=('gap_days','median'),max_gap=('gap_days','max'),distinct_snaps=('snap','nunique')).round(1).to_string())
