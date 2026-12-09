"""Mid-tracking-week Apple Music Top 100 USA rank + kworb radio audience vs Billboard Hot 100 / Spotify US winners."""
import pandas as pd, numpy as np, re
pd.set_option('display.width',260,'display.max_rows',200)
D=r"strategy/data_ext/probe_leading"
def norm(x):
    x=re.sub(r'\(.*?\)|\[.*?\]','',str(x).replace('�',"'")); return re.sub(r'[^a-z0-9]','',x.lower())
m=pd.read_csv(r"polymarket-history/data/markets.csv"); m=m[(m.volume_shares>0)&(m['rank']==1)].copy()
m['wed']=pd.to_datetime(m.week_end_date).dt.tz_localize(None).dt.normalize(); m['ns']=m.song.map(norm)
m=m[~m.song.str.match(r'^(Song [A-Z]$|Other)',na=True)]
def track_thu(d):
    t=d-pd.Timedelta(days=4)
    while t.dayofweek!=3: t-=pd.Timedelta(days=1)
    return t
am=pd.read_csv(D+'/apple_top100_usa_weekly_samples.csv',dtype={'snap_ts':str}); am['ns']=am.name.map(norm); am['pos']=am.pos.astype(int)
rd=pd.read_csv(D+'/kworb_radio_weekly_samples.csv',dtype={'snap_ts':str}); rd['ns']=rd['Artist and Title'].str.split(' - ',n=1).str[1].map(norm); rd['Aud']=pd.to_numeric(rd.Aud,errors='coerce'); rd['Pos']=pd.to_numeric(rd.Pos,errors='coerce')
for c in ['iTunes','Spotify','Apple M','Shazam']: rd[c]=pd.to_numeric(rd[c],errors='coerce')
# snapshot timing sanity
am['snap']=pd.to_datetime(am.snap_ts.str[:8]); am['tt']=pd.to_datetime(am.track_thu)
off=(am.drop_duplicates('track_thu').snap-am.drop_duplicates('track_thu').tt).dt.days
print('Apple snapshot day minus tracking-Thursday (days):',off.value_counts().sort_index().to_dict())
rd['snap']=pd.to_datetime(rd.snap_ts.str[:8]); rd['tt']=pd.to_datetime(rd.track_thu)
off=(rd.drop_duplicates('track_thu').snap-rd.drop_duplicates('track_thu').tt).dt.days
print('Radio snapshot day minus tracking-Thursday (days):',off.value_counts().sort_index().to_dict())
bb=m[m.family=='billboard_hot100'].copy(); bb['tt']=bb.wed.apply(track_thu)
rows=[]; prev=None
for tt,g in bb.groupby('tt'):
    if g.won.notna().sum()==0 or g.won.sum()!=1: continue
    win=g[g.won==1].ns.iloc[0]
    a=am[am.tt==tt]; r=rd[rd.tt==tt]
    ar=a.groupby('ns').pos.min(); rr=r.groupby('ns').Pos.min(); ra=r.groupby('ns').Aud.max()
    c=g.assign(ap=g.ns.map(ar),rp=g.ns.map(rr),aud=g.ns.map(ra))
    best_ap=c.sort_values('ap').ns.iloc[0] if c.ap.notna().any() else None
    best_rd=c.sort_values('rp').ns.iloc[0] if c.rp.notna().any() else None
    # kworb radio page's own cross-platform rank columns for the winner
    wr=r[r.ns==win]
    rows.append(dict(tt=tt.date(),winner=g[g.won==1].song.iloc[0][:22],n_cont=len(g),cont_in_apple=int(c.ap.notna().sum()),win_apple_pos=ar.get(win,np.nan),apple_no1=a[a.pos==1].name.iloc[0][:22] if len(a) else None,
        apple_pick_hit=best_ap==win,win_radio_pos=rr.get(win,np.nan),win_aud=ra.get(win,np.nan),radio_pick_hit=best_rd==win,persist_hit=(prev==win) if prev else np.nan,changed=(prev!=win) if prev else np.nan,
        win_itunes=wr.iTunes.min() if len(wr) else np.nan,win_spot=wr.Spotify.min() if len(wr) else np.nan))
    prev=win
R=pd.DataFrame(rows)
print(R.to_string().encode('ascii','replace').decode())
print('\nBillboard Hot 100 #1 events with snapshots: n=%d'%len(R))
print('hit rate: best Apple-Music-USA rank among contenders (Mon of tracking week) = %.3f'%R.apple_pick_hit.mean())
print('hit rate: best radio rank among contenders = %.3f'%R.radio_pick_hit.mean())
print('hit rate: persistence (last week winner) = %.3f (n=%d)'%(R.persist_hit.dropna().mean(),R.persist_hit.notna().sum()))
ch=R[R.changed==True]; st=R[R.changed==False]
print('weeks where winner CHANGED: n=%d  apple pick hit=%.3f  radio pick hit=%.3f'%(len(ch),ch.apple_pick_hit.mean(),ch.radio_pick_hit.mean()))
print('weeks where winner same: n=%d  apple pick hit=%.3f  radio pick hit=%.3f'%(len(st),st.apple_pick_hit.mean(),st.radio_pick_hit.mean()))
print('winner Apple pos distribution:',R.win_apple_pos.describe().round(1).to_dict(),' winner not in Apple top100:',int(R.win_apple_pos.isna().sum()))
print('winner radio pos distribution:',R.win_radio_pos.describe().round(1).to_dict(),' winner not on radio page:',int(R.win_radio_pos.isna().sum()))
R.to_csv(D+'/bb_winner_vs_apple_radio.csv',index=False)
# Spotify US winners vs Apple #1 at same tracking week (Spotify US week is also Fri-Thu)
su=m[m.family=='spotify_us'].copy()
def thu_on_before(d):
    while d.dayofweek!=3: d-=pd.Timedelta(days=1)
    return d
su['tt']=su.wed.apply(thu_on_before)
rows=[]
for tt,g in su.groupby('tt'):
    if g.won.sum()!=1: continue
    a=am[am.tt==tt]
    if len(a)==0: continue
    win=g[g.won==1].ns.iloc[0]; ar=a.groupby('ns').pos.min(); c=g.assign(ap=g.ns.map(ar))
    rows.append((tt.date(),g[g.won==1].song.iloc[0][:25],ar.get(win,np.nan),(c.sort_values('ap').ns.iloc[0]==win) if c.ap.notna().any() else False))
U=pd.DataFrame(rows,columns=['tt','winner','win_apple_pos','apple_pick_hit'])
print('\nSpotify US #1 events with an Apple snapshot in same Fri-Thu week: n=%d  apple pick hit=%.3f  winner apple pos median=%s'%(len(U),U.apple_pick_hit.mean(),U.win_apple_pos.median()))
print(U[~U.apple_pick_hit].to_string().encode('ascii','replace').decode())
# radio audience levels for #1s: how slow is radio? week-over-week change of top-song audience
top=rd[rd.Pos==1].drop_duplicates('track_thu')[['track_thu','Artist and Title','Aud']]
print('\nradio #1 by sampled week:'); print(top.to_string().encode('ascii','replace').decode())
x=rd.sort_values('tt').groupby('ns').apply(lambda g: g.drop_duplicates('tt').set_index('tt').Aud.pct_change().abs()).dropna()
print('abs week-over-week %% change in radio audience (songs w/ consecutive samples): median %.3f  p90 %.3f  n=%d'%(x.median(),x.quantile(.9),len(x)))
