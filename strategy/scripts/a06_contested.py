import warnings; warnings.filterwarnings('ignore')
from a01_common import *
R=pd.read_csv(T+r"\event_timeline.csv",parse_dates=['t_open','t_res','trk_start','trk_end','tdate'])
rs=R[R.closed==1].copy()
# mid-week reference: trk+3.5d if market had been open >=24h by then, else first point >=24h after open (so we never use empty-book mids)
def ref(r):
    for k in ['trk+3.5d','trk+4d','trk+5d','trk+6d','trk_end','trk_end+1d','trk_end+2d']:
        off={'trk+3.5d':3.5,'trk+4d':4,'trk+5d':5,'trk+6d':6,'trk_end':7,'trk_end+1d':8,'trk_end+2d':9}[k]
        t=r.trk_start+pd.Timedelta(days=off)
        if t>=r.t_open+pd.Timedelta(hours=24) and pd.notna(r.get(f'wp@{k}')): return pd.Series({'ref_pt':k,'wp_ref':r[f'wp@{k}'],'favp_ref':r[f'favp@{k}'],'fav2_ref':r[f'fav2p@{k}'],'favwon_ref':r[f'favwon@{k}'],'sum_ref':r[f'sum@{k}']})
    return pd.Series({'ref_pt':None,'wp_ref':np.nan,'favp_ref':np.nan,'fav2_ref':np.nan,'favwon_ref':np.nan,'sum_ref':np.nan})
rs=pd.concat([rs,rs.apply(ref,axis=1)],axis=1)
print("ref point used:\n",pd.crosstab(rs.family,rs.ref_pt.fillna('none')))
def cls(r):
    if not r.win_priced: return 'unlisted_winner(Other)'
    if pd.isna(r.wp_ref): return 'n/a'
    if r.wp_ref>=0.95: return 'foregone(>=.95)'
    if r.wp_ref>=0.8: return 'leaning(.8-.95)'
    if r.wp_ref>=0.5: return 'contested(.5-.8)'
    return 'upset(<.5)'
rs['cls']=rs.apply(cls,axis=1)
print(pd.crosstab([rs.family,rs['rank']],rs.cls,margins=True))
print("pooled share:",rs.cls.value_counts(normalize=True).round(3).to_dict())
rs['q']=pd.PeriodIndex(rs.tdate,freq='Q').astype(str)
print(pd.crosstab(rs.q,rs.cls))
print("contested = winner<0.8 at ref or unlisted:", ((rs.wp_ref<0.8)|(~rs.win_priced)).sum(),"of",len(rs))
print("alt definition - favourite price at ref <0.8:",(rs.favp_ref<0.8).sum(),"; fav<0.8 by family:",rs.groupby('family').apply(lambda g:(g.favp_ref<0.8).mean()).round(3).to_dict())
print("favourite at ref won:",rs.favwon_ref.mean().round(3),"by fav price bucket:")
rs['fb']=pd.cut(rs.favp_ref,[0,.5,.65,.8,.9,.95,.99,1]); print(rs.groupby('fb',observed=True).agg(n=('favwon_ref','size'),won=('favwon_ref','mean'),favp=('favp_ref','mean')).round(3))
rs['contested']=((rs.wp_ref<0.8)|(~rs.win_priced))
print("volume by contested flag (median event vol, sum):\n",rs.groupby(['family','contested']).vol.agg(['count','median','sum']).round(0))
c=rs[rs.contested].sort_values(['family','rank','tdate'])
cols=['family','rank','tdate','win_label','ref_pt','wp_ref','favp_ref','fav2_ref','wp@trk_end','wp@res-24h','wp@res-6h','wp@res-1h','h_conv95','vol']
c[cols].to_csv(T+r"\contested_events.csv",index=False); rs.to_csv(T+r"\event_classified.csv",index=False)
pd.set_option('display.max_colwidth',34)
print(c[cols].round(2).to_string(index=False))
print("LATE surprises: winner <0.8 at res-6h:"); print(rs[(rs['wp@res-6h']<0.8)][['family','rank','tdate','win_label','wp@trk_end','wp@res-24h','wp@res-6h','wp@res-3h','wp@res-1h','favp@res-6h','vol']].round(2).to_string(index=False))
