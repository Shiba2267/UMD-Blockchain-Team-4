import warnings; warnings.filterwarnings('ignore')
from a01_common import *
R=pd.read_csv(T+r"\event_classified.csv",parse_dates=['tdate','t_open','trk_start'])
off={'trk+3.5d':3.5,'trk+5d':5,'trk+6d':6,'trk_end':7}
for k in ['trk+3.5d','trk+5d','trk+6d','trk_end','res-24h','res-6h','res-3h']:
    x=R[R[f'favp@{k}'].notna()]
    if k in off: x=x[x.trk_start+pd.to_timedelta(off[k],unit='D')>=x.t_open+pd.Timedelta(hours=24)]
    for lo in (0.9,0.95,0.98):
        y=x[x[f'favp@{k}']>=lo]; print(k,f"fav>={lo}: n={len(y)} lost={int((y[f'favwon@{k}']==0).sum())} mean_px={y[f'favp@{k}'].mean():.3f} win={y[f'favwon@{k}'].mean():.3f}",end=' | ')
    print()
y=R[(R['favp@res-6h']>=0.9)&(R['favwon@res-6h']==0)]; print(y[['family','rank','tdate','win_label','favp@res-6h','wp@res-6h']].to_string(index=False))
y=R[(R['favp@trk_end']>=0.9)&(R['favwon@trk_end']==0)]; print(y[['family','rank','tdate','win_label','favp@trk_end','wp@trk_end']].to_string(index=False))
print("events by rank resolved:",R.groupby(['family','rank']).size().to_dict())
print("contested by rank:",R.groupby('rank').contested.agg(['mean','sum','count']).round(3).to_dict('index'))
print("n ref wp<0.8 among events where winner was priced:",((R.wp_ref<0.8)&R.win_priced).sum())
