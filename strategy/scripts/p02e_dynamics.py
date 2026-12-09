"""02: price dynamics - momentum vs mean reversion at 10m/1h/6h/1d, jump sizes, jump timing (UTC + US/Eastern), post-jump drift."""
import pandas as pd, numpy as np, sys, os, warnings
warnings.filterwarnings('ignore')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import p02_common as C
import statsmodels.api as sm
pd.set_option('display.width', 250); pd.set_option('display.max_columns', 60); pd.set_option('display.max_rows', 600)
pd.set_option('display.float_format', lambda x: f'{x:.4f}')
m, P, ev = C.load(); pan = C.panel(P)
evx = ev.set_index('event_id')
mk_by_ev = m[m.has_px].groupby('event_id').market_id.apply(list)
HS = {'10m': 1, '1h': 6, '6h': 36, '1d': 144}
recs = {k: [] for k in HS}
hourly = []       # event-hour max abs move
jrec = []         # market-level 1h jumps with forward path
abs10 = []; abs1h = []
for eid, mids in mk_by_ev.items():
    b0 = min(pan[x][0] for x in mids); b1 = max(pan[x][0] + len(pan[x][1]) for x in mids)
    T = b1 - b0
    W = np.full((T, len(mids)), np.nan)
    live = np.zeros((T, len(mids)), bool)
    for j, x in enumerate(mids):
        s, a = pan[x]
        W[s - b0:s - b0 + len(a), j] = a; live[s - b0:s - b0 + len(a), j] = True
        W[s - b0 + len(a):, j] = a[-1]          # carry terminal price forward (so resolution moves are not dropped)
    ssum = np.nansum(np.where(live, W, np.nan), axis=1)
    coh = (ssum >= 0.9) & (ssum <= 1.1)
    gb = np.arange(T) + b0
    fam = evx.loc[eid, 'family']; rk = evx.loc[eid, 'rank']
    for k, h in HS.items():
        idx = np.where(gb % h == 0)[0]; idx = idx[(idx - h >= 0) & (idx + h < T)]
        if len(idx) == 0: continue
        for j in range(len(mids)):
            p = W[idx, j]; dp = p - W[idx - h, j]; dn = W[idx + h, j] - p
            ok = live[idx, j] & live[idx - h, j] & (p >= .05) & (p <= .95)
            if ok.any():
                recs[k].append(pd.DataFrame(dict(event_id=eid, family=fam, rank=rk, p=p[ok], dprev=dp[ok], dnext=dn[ok], coh=coh[idx][ok] & coh[idx - h][ok])))
    # abs change distributions (coherent, interior prices)
    d10 = np.abs(W[1:] - W[:-1]); ok = live[1:] & live[:-1] & (W[:-1] >= .05) & (W[:-1] <= .95) & coh[:-1, None]
    abs10.append(d10[ok])
    # clock-hour grid
    hidx = np.where(gb % 6 == 0)[0]; hidx = hidx[hidx + 6 < T]
    for i in hidx:
        okm = live[i] & live[i + 6]
        if not okm.any() or not coh[i]: continue
        d = W[i + 6] - W[i]
        inter = okm & (W[i] >= .05) & (W[i] <= .95)
        if inter.any(): abs1h.append(np.abs(d[inter]))
        mx = np.nanmax(np.abs(np.where(okm, d, np.nan)))
        hourly.append((eid, fam, rk, int(gb[i]) * 600, mx))
        for j in np.where(inter & (np.abs(d) >= .05))[0]:
            f = lambda kk: W[min(i + 6 + kk, T - 1), j] - W[i + 6, j]
            jrec.append((eid, fam, rk, mids[j], int(gb[i]) * 600, W[i, j], d[j], f(6), f(36), f(144)))

print('=== A. autocorrelation of price changes: dnext = a + b*dprev (non-overlapping, p_t in [.05,.95]); cluster-robust by event')
out = []
for k in HS:
    R = pd.concat(recs[k], ignore_index=True)
    for lab, d in [('all', R), ('coherent', R[R.coh]), ('coherent & dprev!=0', R[R.coh & (R.dprev != 0)]), ('coherent & |dprev|>=.03', R[R.coh & (R.dprev.abs() >= .03)]),
                   ('coh rank1', R[R.coh & (R['rank'] == 1)])] + [(f'coh {f}', R[R.coh & (R.family == f)]) for f in C.FAMS]:
        if len(d) < 30: continue
        r = sm.OLS(d.dnext.values, sm.add_constant(d.dprev.values)).fit(cov_type='cluster', cov_kwds={'groups': pd.factorize(d.event_id)[0]})
        out.append(dict(h=k, subset=lab, n=len(d), events=d.event_id.nunique(), b=r.params[1], se=r.bse[1], t=r.tvalues[1], corr=np.corrcoef(d.dprev, d.dnext)[0, 1],
                        sd_dprev=d.dprev.std(), sd_dnext=d.dnext.std()))
A = pd.DataFrame(out); print(A.to_string(index=False)); A.to_csv(os.path.join(C.OUT, 'autocorr.csv'), index=False)

print('\n=== B. size of moves (coherent events, start price in [.05,.95])')
a10 = np.concatenate(abs10); a1h = np.concatenate(abs1h)
for nm, a in [('10-min', a10), ('1-hour', a1h)]:
    print(nm, 'n', len(a), 'share zero', (a == 0).mean(), 'quantiles', {q: round(float(np.quantile(a, q)), 4) for q in [.5, .75, .9, .95, .99, .999]}, 'share>=.05', (a >= .05).mean(), 'share>=.10', (a >= .10).mean())
    v = a ** 2; print('   share of total squared variation coming from moves >= .05:', v[a >= .05].sum() / v.sum(), ' >= .10:', v[a >= .10].sum() / v.sum())

Hh = pd.DataFrame(hourly, columns=['event_id', 'family', 'rank', 'ts', 'mx'])
Hh['utc'] = pd.to_datetime(Hh.ts, unit='s', utc=True); Hh['et'] = Hh.utc.dt.tz_convert('America/New_York')
Hh['dow_utc'] = Hh.utc.dt.day_name().str[:3]; Hh['hr_utc'] = Hh.utc.dt.hour; Hh['dow_et'] = Hh.et.dt.day_name().str[:3]; Hh['hr_et'] = Hh.et.dt.hour
Hh['fam2'] = Hh.family.str.replace('spotify_global', 'spotify').str.replace('spotify_us', 'spotify')
Hh['j5'] = Hh.mx >= .05; Hh['j10'] = Hh.mx >= .10
Hh.to_csv(os.path.join(C.OUT, 'event_hour_moves.csv'), index=False)
print('\n=== C. jump timing. unit = event-hour (coherent at start); jump = largest 1h move of any song in the event >= 5c / 10c')
print(Hh.groupby('family').agg(event_hours=('mx', 'size'), events=('event_id', 'nunique'), j5=('j5', 'sum'), j10=('j10', 'sum'), rate5=('j5', 'mean'), rate10=('j10', 'mean')).to_string())
days = ['Fri', 'Sat', 'Sun', 'Mon', 'Tue', 'Wed', 'Thu']
for fam in ['spotify', 'billboard_hot100']:
    d = Hh[Hh.fam2 == fam]
    print(f'\n-- {fam}: jump(>=5c) rate per event-hour by day-of-week (UTC) and by hour (UTC / US-Eastern)')
    print(d.groupby('dow_utc').agg(event_hours=('j5', 'size'), jumps5=('j5', 'sum'), rate5=('j5', 'mean'), jumps10=('j10', 'sum'), share_of_sqvar=('mx', lambda s: (s ** 2).sum() / (d.mx ** 2).sum())).reindex(days).to_string())
    hu = d.groupby('hr_utc').agg(n=('j5', 'size'), j5=('j5', 'sum'), rate5=('j5', 'mean'), j10=('j10', 'sum'))
    he = d.groupby('hr_et').agg(j5_et=('j5', 'sum'), rate5_et=('j5', 'mean'), j10_et=('j10', 'sum'))
    print(hu.join(he).to_string())
    cell = d.groupby(['dow_et', 'hr_et']).agg(n=('j5', 'size'), j5=('j5', 'sum'), rate5=('j5', 'mean'), j10=('j10', 'sum')).reset_index().sort_values('j5', ascending=False)
    print('top (dow, hour) cells in US-Eastern time:'); print(cell.head(14).to_string(index=False))
    pv = d.pivot_table(index='hr_et', columns='dow_et', values='j5', aggfunc='sum').reindex(columns=days).fillna(0).astype(int)
    print('count of >=5c event-hours, rows = hour US-Eastern, cols = day:'); print(pv.to_string())

J = pd.DataFrame(jrec, columns=['event_id', 'family', 'rank', 'market_id', 'ts', 'p0', 'jump', 'f1h', 'f6h', 'f1d'])
J.to_csv(os.path.join(C.OUT, 'jumps_market_level.csv'), index=False)
print('\n=== D. after a >=5c 1-hour move (coherent, start price in [.05,.95]): signed continuation = sign(jump) * subsequent change')
out = []
for lab, d in [('all jumps', J), ('up jumps', J[J.jump > 0]), ('down jumps', J[J.jump < 0]), ('|jump|>=.10', J[J.jump.abs() >= .10]), ('rank1', J[J['rank'] == 1])] + [(f, J[J.family == f]) for f in C.FAMS]:
    for k in ['f1h', 'f6h', 'f1d']:
        mu, lo, hi, n, G = C.cboot_mean(np.sign(d.jump) * d[k], d.event_id)
        out.append(dict(subset=lab, horizon=k, n=n, events=G, mean_abs_jump=d.jump.abs().mean(), continuation=mu, lo=lo, hi=hi, share_continue=(np.sign(d.jump) * d[k] > 0).mean(), share_reverse=(np.sign(d.jump) * d[k] < 0).mean()))
Dd = pd.DataFrame(out); print(Dd.to_string(index=False)); Dd.to_csv(os.path.join(C.OUT, 'post_jump.csv'), index=False)
