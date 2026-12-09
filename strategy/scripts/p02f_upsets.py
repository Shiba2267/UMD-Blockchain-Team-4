"""02: how often does the mid-week favourite lose, and what did the price path look like. Also DST check on jump clock, winner persistence."""
import pandas as pd, numpy as np, sys, os, warnings
warnings.filterwarnings('ignore')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import p02_common as C
pd.set_option('display.width', 280); pd.set_option('display.max_columns', 60); pd.set_option('display.max_rows', 600); pd.set_option('display.max_colwidth', 34)
pd.set_option('display.float_format', lambda x: f'{x:.3f}')
m, P, ev = C.load(); pan = C.panel(P)
S = pd.read_csv(os.path.join(C.OUT, 'samples.csv'))
S = S.merge(m[['market_id', 'label']], on='market_id')
evx = ev.set_index('event_id')
cal = [p for p in ['cal-T1_Sat12', 'cal-T2_Sun12', 'cal-T3_Mon12', 'cal-T4_Tue12', 'cal-T5_Wed12', 'cal-T6_Thu12', 'cal-T7_Fri00', 'cal-P1_Fri12', 'cal-P2_Sat12', 'cal-P3_Sun12', 'cal-P4_Mon12']]
fav = S.loc[S.groupby(['pt', 'event_id']).p.idxmax()].copy()
second = S.sort_values('p', ascending=False).groupby(['pt', 'event_id']).p.nth(1)
fav['p2'] = [S[(S.pt == a) & (S.event_id == b)].p.nlargest(2).iloc[-1] if ((S.pt == a) & (S.event_id == b)).sum() > 1 else np.nan for a, b in zip(fav.pt, fav.event_id)]
fav['winner_px'] = [S[(S.pt == a) & (S.event_id == b) & (S.won == 1)].p.max() for a, b in zip(fav.pt, fav.event_id)]

print('=== A. favourite at fixed points of the tracking week: how often does it lose? (cluster = event; all price states, then coherent only)')
from scipy.stats import beta
def cp(k, n, a=.05):
    lo = 0 if k == 0 else beta.ppf(a / 2, k, n - k + 1); hi = 1 if k == n else beta.ppf(1 - a / 2, k + 1, n - k)
    return lo, hi
out = []
for coh in [False, True]:
    d0 = fav[fav.coh] if coh else fav
    for pt in cal:
        for key, g in [('rank1 all', d0[(d0.pt == pt) & (d0['rank'] == 1)]), ('rank2 all', d0[(d0.pt == pt) & (d0['rank'] == 2)])] + [(f'{f}#{r}', g) for (f, r), g in d0[d0.pt == pt].groupby(['family', 'rank'])]:
            if len(g) == 0: continue
            k = int((g.won == 0).sum()); lo, hi = cp(k, len(g))
            out.append(dict(coherent_only=coh, pt=pt, grp=key, n=len(g), fav_lost=k, loss_rate=k / len(g), cp_lo=lo, cp_hi=hi, mean_fav_price=g.p.mean(), implied_loss=1 - g.p.mean(),
                            n_fav_ge90=int((g.p >= .9).sum()), lost_ge90=int(((g.p >= .9) & (g.won == 0)).sum()), n_fav_lt70=int((g.p < .7).sum()), lost_lt70=int(((g.p < .7) & (g.won == 0)).sum())))
U = pd.DataFrame(out); U.to_csv(os.path.join(C.OUT, 'favourite_loss_rates.csv'), index=False)
print(U[U.grp.isin(['rank1 all', 'rank2 all'])].to_string(index=False))
print(U[~U.grp.isin(['rank1 all', 'rank2 all']) & U.coherent_only & U.pt.isin(['cal-T3_Mon12', 'cal-T5_Wed12', 'cal-T7_Fri00', 'cal-P3_Sun12'])].to_string(index=False))

print('\n=== B. list of events where the favourite at Mon-12 / Wed-12 UTC of the tracking week lost (coherent prices only)')
ep = lambda t: int(t.timestamp())
def path(eid, mid):
    return {pt.replace('cal-', ''): S[(S.pt == pt) & (S.market_id == mid)].p.max() for pt in cal}
rows = []
ups = fav[fav.coh & fav.pt.isin(['cal-T3_Mon12', 'cal-T5_Wed12']) & (fav.won == 0)]
for eid, g in ups.groupby('event_id'):
    e = evx.loc[eid]; r = g.sort_values('pt').iloc[-1]   # latest anchor at which the favourite still was a loser
    wid = e.winner_id; fid = r.market_id
    # crossover: last 10-min bin where winner price <= ex-favourite price
    tx = np.nan; jump1h = np.nan; wmin = np.nan
    if e.winner_has_px and wid in pan:
        b0w, aw = pan[wid]; b0f, af = pan[fid]
        lo = max(b0w, b0f); hi = min(b0w + len(aw), b0f + len(af))
        w = aw[lo - b0w:hi - b0w]; f = af[lo - b0f:hi - b0f]
        below = np.where(w <= f)[0]
        if len(below):
            kx = below[-1]; tx = (lo + kx) * 600
            jump1h = (w[min(kx + 6, len(w) - 1)] - w[max(kx - 6, 0)])   # winner move in the 2h window around the crossover
        k0 = int(ep(e.A) // 600) - 4 * 144 - lo                          # from Mon 00 UTC of tracking week
        wmin = np.nanmin(w[max(k0, 0):]) if len(w[max(k0, 0):]) else np.nan
    rows.append(dict(family=e.family, rank=e['rank'], week=e.week_end_date, last_wrong_pt=r.pt.replace('cal-', ''), fav=r.label, fav_p=r.p, winner=e.winner, winner_p_then=r.winner_px,
                     cross_hrs_before_res=(ep(e.t_res) - tx) / 3600 if tx == tx else np.nan, cross_utc=pd.to_datetime(tx, unit='s') if tx == tx else pd.NaT,
                     winner_move_2h_at_cross=jump1h, winner_min_since_Mon=wmin))
UP = pd.DataFrame(rows).sort_values(['rank', 'family', 'week']); UP.to_csv(os.path.join(C.OUT, 'upset_events.csv'), index=False)
print(UP.to_string(index=False))
print('\nprice paths (fav | winner) at each anchor for those events:')
for eid, g in ups.groupby('event_id'):
    e = evx.loc[eid]; r = g.sort_values('pt').iloc[-1]
    pf = path(eid, r.market_id); pw = path(eid, e.winner_id) if e.winner_has_px else {}
    print(f"{e.family}#{e['rank']} {e.week_end_date} fav={r.label[:28]!r} win={str(e.winner)[:28]!r}")
    print('   fav   : ' + '  '.join(f"{k}={v:.2f}" for k, v in pf.items() if v == v))
    print('   winner: ' + '  '.join(f"{k}={v:.2f}" for k, v in pw.items() if v == v))

print('\n=== C. lowest coherent price of the eventual winner at each anchor (rank 1) - how deep do winners come back from?')
W = S[(S.won == 1) & S.coh & (S['rank'] == 1) & S.pt.isin(cal)]
print(W.groupby('pt').p.describe(percentiles=[.05, .1, .25, .5]).reindex(cal).to_string())
print('share of rank-1 winners priced < 0.5 :'); print(W.groupby('pt').p.apply(lambda s: f'{(s < .5).sum()}/{len(s)}').reindex(cal).to_string())
print('"Other" (unpriced) winners: implied Other price = 1 - sum(listed) at anchors')
for eid in ev[(ev.winner == 'Other')].event_id:
    e = evx.loc[eid]; d = S[(S.event_id == eid) & S.pt.isin(cal)].groupby('pt').p.agg(['sum', 'max']).reindex(cal).dropna()
    print(e.family, e['rank'], e.week_end_date, '  '.join(f"{k.replace('cal-', '')}: sum={r['sum']:.2f} fav={r['max']:.2f}" for k, r in d.iterrows()))

print('\n=== D. winner persistence (effective sample size warning)')
r1 = ev[ev.resolved & (ev['rank'] == 1)].sort_values(['family', 't_res']).copy()
r1['song'] = r1.winner.str.replace(' by ', ' - ').str.lower().str.replace('[^a-z0-9 -]', '', regex=True)
r1['prev'] = r1.groupby('family').song.shift()
r1['repeat'] = r1.song == r1.prev
print(r1.groupby('family').agg(events=('song', 'size'), distinct_winners=('song', 'nunique'), repeat_rate=('repeat', lambda s: s[1:].mean()), top_song_share=('song', lambda s: s.value_counts().iloc[0] / len(s))).to_string())
# naive "last week's winner" forecaster vs market favourite at T1/T3 (rank 1)
f1 = fav[(fav['rank'] == 1)].merge(r1[['event_id', 'prev', 'song']], on='event_id')
f1['fav_song'] = f1.label.str.replace(' by ', ' - ').str.lower().str.replace('[^a-z0-9 -]', '', regex=True)
f1['fav_is_prev'] = f1.fav_song == f1.prev
f1['prev_won'] = f1.song == f1.prev
print(f1[f1.pt.isin(['cal-T1_Sat12', 'cal-T3_Mon12', 'cal-T5_Wed12']) & f1.prev.notna()].groupby(['pt', 'family']).agg(n=('won', 'size'), fav_hit=('won', 'mean'), prev_winner_hit=('prev_won', 'mean'), fav_is_prev_winner=('fav_is_prev', 'mean')).to_string())

print('\n=== E. DST check: is the Spotify jump clock fixed in UTC or in US-Eastern?')
Hh = pd.read_csv(os.path.join(C.OUT, 'event_hour_moves.csv'))
Hh['utc'] = pd.to_datetime(Hh.ts, unit='s', utc=True); Hh['et'] = Hh.utc.dt.tz_convert('America/New_York')
Hh['dst'] = Hh.et.apply(lambda t: t.dst() != pd.Timedelta(0)); Hh['hr_utc'] = Hh.utc.dt.hour
for fam in [['spotify_global', 'spotify_us'], ['billboard_hot100']]:
    d = Hh[Hh.family.isin(fam)]
    t = d.pivot_table(index='hr_utc', columns='dst', values='j5', aggfunc=['sum', 'mean']).loc[10:21]
    print(fam, '(cols: dst False=EST winter / True=EDT summer; sum = # event-hours with >=5c move, mean = rate)'); print(t.to_string())
# Spotify: per tracking day, which UTC hour holds the day's largest 1h move?
d = Hh[Hh.family.str.startswith('spotify')].copy(); d['date'] = d.utc.dt.date
big = d.loc[d.groupby(['event_id', 'date']).mx.idxmax()]; big = big[big.mx >= .05]
print('Spotify: hour (UTC) of the largest >=5c move of each event-day, by DST regime'); print(big.groupby(['dst', 'hr_utc']).size().unstack(0).fillna(0).astype(int).T.to_string())
