"""G17 step 3: parse every cached capture -> data_ext/apple/top100_daily.parquet, itunes_us_daily.parquet,
kworb_apple_us_daily.parquet, captures.csv (one row per capture) and coverage_by_month.csv. No network.
Usage: python g17_build.py"""
import os, sys, re, json
import pandas as pd, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import g17_lib as L

START = pd.Timestamp('2025-10-01')


def caps(area):
    d = os.path.join(L.RAW, area)
    return sorted(f[:14] for f in os.listdir(d) if f.endswith('.html.gz')) if os.path.isdir(d) else []


def cdx_index(names):
    ix = {}
    for n in names:
        for r in L.cdx_rows(n):
            ix[r[0]] = r[1]
    return ix


def ts_utc(ts):
    return pd.to_datetime(ts, format='%Y%m%d%H%M%S', utc=True)


# ---------------- Apple Music Top 100 ----------------
frames, capmeta = [], []
for area, chart in (('am_usa', 'usa'), ('am_global', 'global')):
    ix = cdx_index([f'am_{chart}_{sf}' for sf in L.SF_ALL])
    for ts in caps(area):
        meta, rows = L.parse_apple(L.read_cached(area, ts))
        orig = ix.get(ts, '')
        m = re.search(r'music\.apple\.com/([a-z]{2})/', orig)
        sf = m.group(1) if m else 'us'
        upd = pd.to_datetime(meta.get('playlist_updated_utc'), utc=True, errors='coerce') if rows else pd.NaT
        capmeta.append({'dataset': 'apple_top100', 'chart': chart, 'wayback_ts': ts, 'capture_ts_utc': ts_utc(ts), 'storefront': sf,
                        'n_rows': len(rows), 'playlist_name': meta.get('playlist_name'), 'playlist_updated_utc': upd})
        if not rows:
            continue
        df = pd.DataFrame(rows)
        df.insert(0, 'chart', chart)
        df.insert(0, 'capture_ts_utc', ts_utc(ts))
        df['playlist_updated_utc'] = upd
        df['storefront'] = sf
        df['wayback_ts'] = ts
        df['n_tracks'] = len(rows)
        frames.append(df)
am = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
if len(am):
    am['capture_date_utc'] = am.capture_ts_utc.dt.strftime('%Y-%m-%d')
    # chart_date = UTC date on which Apple published this playlist version (JSON-LD datePublished)
    am['chart_date'] = am.playlist_updated_utc.dt.strftime('%Y-%m-%d')
    am['staleness_hours'] = ((am.capture_ts_utc - am.playlist_updated_utc).dt.total_seconds() / 3600).round(2)
    q = np.where(am.playlist_updated_utc.isna(), 'no_version_date',
        np.where(am.n_tracks != 100, 'partial_list',
        np.where(am.staleness_hours > 30, 'stale_version',
        np.where(am.staleness_hours < -0.1, 'version_after_capture',
        np.where(am.storefront != 'us', 'non_us_storefront', 'ok')))))
    am['quality'] = q
    am.loc[am.artist.isna() & (am.quality == 'ok'), 'quality'] = 'artist_missing'
    first = am.groupby(['chart', 'chart_date']).capture_ts_utc.transform('min')
    am['is_first_capture_of_version'] = am.capture_ts_utc.eq(first) & am.chart_date.notna()
    am['source'] = 'wayback:music.apple.com/' + am.storefront + '/playlist/top-100-' + am.chart
    am['rank'] = am['rank'].astype('int16'); am['n_tracks'] = am.n_tracks.astype('int16')
    am = am[['capture_ts_utc', 'chart', 'rank', 'title', 'artist', 'apple_id', 'chart_date', 'playlist_updated_utc',
             'capture_date_utc', 'staleness_hours', 'is_first_capture_of_version', 'duration_iso', 'storefront', 'n_tracks',
             'wayback_ts', 'source', 'quality']].sort_values(['chart', 'capture_ts_utc', 'rank']).reset_index(drop=True)
    am.to_parquet(os.path.join(L.APPLE, 'top100_daily.parquet'), index=False)

# ---------------- iTunes US ----------------
MON = {m: i + 1 for i, m in enumerate(['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September',
                                       'October', 'November', 'December'])}


def pv_time(s):
    """'Tuesday, April 14, 2026 11:16 pm Eastern Time' -> tz-aware UTC timestamp"""
    m = re.search(r'([A-Z][a-z]+) (\d{1,2}), (\d{4}) (\d{1,2}):(\d{2}) ?([ap]m)', s or '')
    if not m or m.group(1) not in MON:
        return pd.NaT
    h = int(m.group(4)) % 12 + (12 if m.group(6) == 'pm' else 0)
    t = pd.Timestamp(year=int(m.group(3)), month=MON[m.group(1)], day=int(m.group(2)), hour=h, minute=int(m.group(5)))
    try:
        return t.tz_localize('America/New_York', ambiguous=True, nonexistent='shift_forward').tz_convert('UTC')
    except Exception:
        return pd.NaT


frames = []
for pv_area, ts in [('popvortex', t) for t in caps('popvortex')] + [('popvortex_replay', t) for t in caps('popvortex_replay')]:
    kind = L.body_kind(pv_area, ts)
    meta, rows = L.parse_popvortex(L.read_cached(pv_area, ts)) if kind == 'html' else ({}, [])
    if not rows:
        meta['page_updated_text'] = 'UNPARSED:' + kind
    upd = pv_time(meta.get('page_updated_text'))
    capmeta.append({'dataset': 'itunes_us', 'chart': 'popvortex', 'wayback_ts': ts, 'capture_ts_utc': ts_utc(ts), 'storefront': 'us',
                    'n_rows': len(rows), 'playlist_name': meta.get('page_updated_text'), 'playlist_updated_utc': upd})
    if rows:
        df = pd.DataFrame(rows); df['capture_ts_utc'] = ts_utc(ts); df['page_updated_utc'] = upd
        df['page_updated_text'] = meta.get('page_updated_text'); df['wayback_ts'] = ts; df['n_tracks'] = len(rows)
        df['source'] = 'wayback:popvortex.com/music/charts/top-100-songs.php'
        df['wayback_mode'] = 'replay' if pv_area == 'popvortex_replay' else 'id_'
        frames.append(df)
for ts in caps('kworb_itunes_us'):
    meta, rows = L.parse_kworb_chart(L.read_cached('kworb_itunes_us', ts))
    capmeta.append({'dataset': 'itunes_us', 'chart': 'kworb_itunes_us', 'wayback_ts': ts, 'capture_ts_utc': ts_utc(ts), 'storefront': 'us',
                    'n_rows': len(rows), 'playlist_name': None, 'playlist_updated_utc': pd.NaT})
    if rows:
        df = pd.DataFrame(rows)
        df = df[['rank', 'title', 'artist', 'apple_id'] + [c for c in df.columns if c == 'kworb_p']].rename(columns={'kworb_p': 'kworb_pos_change'})
        df['capture_ts_utc'] = ts_utc(ts); df['page_updated_utc'] = pd.NaT; df['wayback_ts'] = ts; df['n_tracks'] = len(rows)
        df['source'] = 'wayback:kworb.net/charts/itunes/us.html'
        frames.append(df)
it = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
if len(it):
    it['page_updated_utc'] = pd.to_datetime(it.page_updated_utc, utc=True)
    it['capture_date_utc'] = it.capture_ts_utc.dt.strftime('%Y-%m-%d')
    et = it.page_updated_utc.dt.tz_convert('America/New_York')
    # chart_date = US Eastern calendar date of the chart refresh; kworb pages print no time, so the capture time is used
    it['chart_date'] = np.where(it.page_updated_utc.notna(), et.dt.strftime('%Y-%m-%d'),
                                it.capture_ts_utc.dt.tz_convert('America/New_York').dt.strftime('%Y-%m-%d'))
    it['staleness_hours'] = ((it.capture_ts_utc - it.page_updated_utc).dt.total_seconds() / 3600).round(2)
    pv = it.source.str.contains('popvortex')
    it['quality'] = np.where(~pv, 'chart_date_from_capture_time',
                    np.where(it.page_updated_utc.isna(), 'no_page_time_chart_date_from_capture',
                    np.where(it.staleness_hours > 30, 'stale_page',
                    np.where(it.n_tracks < 95, 'partial_list', 'ok'))))
    for c in ['release_date', 'genre', 'kworb_pos_change', 'page_updated_text']:
        if c not in it: it[c] = None
    it['release_date'] = pd.to_datetime(it.release_date, format='%B %d, %Y', errors='coerce').dt.strftime('%Y-%m-%d')
    it['rank'] = it['rank'].astype('int16'); it['n_tracks'] = it.n_tracks.astype('int16')
    it = it[['capture_ts_utc', 'rank', 'title', 'artist', 'apple_id', 'chart_date', 'page_updated_utc', 'capture_date_utc',
             'staleness_hours', 'release_date', 'genre', 'kworb_pos_change', 'n_tracks', 'wayback_ts', 'source', 'quality']]
    it = it.sort_values(['capture_ts_utc', 'source', 'rank']).reset_index(drop=True)
    it.to_parquet(os.path.join(L.APPLE, 'itunes_us_daily.parquet'), index=False)

# ---------------- kworb Apple Music US mirror (top 200) ----------------
frames = []
for ts in caps('kworb_apple_us'):
    meta, rows = L.parse_kworb_chart(L.read_cached('kworb_apple_us', ts))
    capmeta.append({'dataset': 'kworb_apple_us', 'chart': 'kworb_apple_us', 'wayback_ts': ts, 'capture_ts_utc': ts_utc(ts), 'storefront': 'us',
                    'n_rows': len(rows), 'playlist_name': None, 'playlist_updated_utc': pd.NaT})
    if rows:
        df = pd.DataFrame(rows)[['rank', 'title', 'artist']]
        df.insert(0, 'capture_ts_utc', ts_utc(ts)); df['wayback_ts'] = ts; df['n_tracks'] = len(rows)
        frames.append(df)
if frames:
    ka = pd.concat(frames, ignore_index=True)
    ka['chart_date'] = ka.capture_ts_utc.dt.strftime('%Y-%m-%d')
    ka['source'] = 'wayback:kworb.net/charts/apple_s/us.html'
    ka['quality'] = 'chart_date_from_capture_time'
    ka.to_parquet(os.path.join(L.APPLE, 'kworb_apple_us_daily.parquet'), index=False)

cm = pd.DataFrame(capmeta)
cm.to_csv(os.path.join(L.APPLE, 'captures.csv'), index=False)

# ---------------- coverage report ----------------
today = pd.Timestamp.now(tz='UTC').normalize().tz_localize(None)
months = pd.period_range(START, today, freq='M')
dim = {str(p): len(pd.date_range(max(p.start_time, START), min(p.end_time.normalize(), today))) for p in months}
cov = pd.DataFrame({'month': [str(p) for p in months], 'days_in_window': [dim[str(p)] for p in months]}).set_index('month')


def per_month(dates):
    d = pd.Series(sorted(set(x for x in dates if isinstance(x, str) and x >= '2025-10-01')))
    return d.str[:7].value_counts().reindex(cov.index).fillna(0).astype(int)


def med_hour(ts):
    if not len(ts): return None
    h = ts.dt.hour + ts.dt.minute / 60
    m = float(h.median()); return f'{int(m):02d}:{int(round((m % 1) * 60)) % 60:02d}'


out = {}
if len(am):
    for ch in ('usa', 'global'):
        a = am[(am.chart == ch) & (am['rank'] == 1)]
        cov[f'apple_{ch}_capture_days'] = per_month(a.capture_date_utc)
        cov[f'apple_{ch}_chart_dates'] = per_month(a.chart_date)
        cov[f'apple_{ch}_chart_dates_full100'] = per_month(a[a.n_tracks == 100].chart_date)
        out[f'apple_{ch}'] = {
            'captures': int(len(a)), 'capture_days': int(a.capture_date_utc.nunique()),
            'chart_dates': int(a.chart_date.nunique()), 'first_chart_date': a.chart_date.min(), 'last_chart_date': a.chart_date.max(),
            'median_capture_time_utc': med_hour(a.capture_ts_utc),
            'median_capture_time_utc_first_capture_per_day': med_hour(a.sort_values('capture_ts_utc').drop_duplicates('capture_date_utc').capture_ts_utc),
            'median_playlist_publish_time_utc': med_hour(a.drop_duplicates('chart_date').playlist_updated_utc.dropna()),
            'publish_hour_utc_counts': {int(k): int(v) for k, v in a.drop_duplicates('chart_date').playlist_updated_utc.dropna().dt.hour.value_counts().sort_index().items()},
            'median_staleness_hours': float(a.staleness_hours.median()),
            'quality_counts': a.quality.value_counts().to_dict(),
            'rows_missing_artist': int(am[(am.chart == ch)].artist.isna().sum())}
if len(it):
    for nm, mask in (('popvortex', it.source.str.contains('popvortex')), ('kworb_itunes', it.source.str.contains('kworb'))):
        a = it[mask & (it['rank'] == 1)]
        cov[f'itunes_{nm}_capture_days'] = per_month(a.capture_date_utc)
        cov[f'itunes_{nm}_chart_dates'] = per_month(a.chart_date)
        out[f'itunes_{nm}'] = {'captures': int(len(a)), 'capture_days': int(a.capture_date_utc.nunique()), 'chart_dates': int(a.chart_date.nunique()),
                               'median_capture_time_utc': med_hour(a.capture_ts_utc),
                               'median_page_update_time_utc': med_hour(a.page_updated_utc.dropna()) if a.page_updated_utc.notna().any() else None,
                               'median_staleness_hours': float(a.staleness_hours.median()) if a.staleness_hours.notna().any() else None,
                               'median_rows_per_capture': float(a.n_tracks.median()), 'quality_counts': a.quality.value_counts().to_dict()}
    a = it[it['rank'] == 1]
    cov['itunes_any_chart_dates'] = per_month(a.chart_date)
    out['itunes_any'] = {'chart_dates': int(a.chart_date.nunique()), 'median_capture_time_utc': med_hour(a.capture_ts_utc)}
if frames:
    a = ka[ka['rank'] == 1]
    cov['kworb_apple_us_capture_days'] = per_month(a.chart_date)
    out['kworb_apple_us'] = {'captures': int(len(a)), 'capture_days': int(a.chart_date.nunique()), 'median_capture_time_utc': med_hour(a.capture_ts_utc)}
cov.loc['TOTAL'] = cov.sum()
cov.to_csv(os.path.join(L.APPLE, 'coverage_by_month.csv'))
out['rows'] = {'top100_daily': int(len(am)), 'itunes_us_daily': int(len(it)), 'kworb_apple_us_daily': int(len(ka)) if frames else 0}
out['unparsed_captures'] = cm[cm.n_rows == 0][['dataset', 'chart', 'wayback_ts', 'playlist_name']].rename(columns={'playlist_name': 'reason'}).to_dict('records')
json.dump(out, open(os.path.join(L.APPLE, 'coverage_summary.json'), 'w'), indent=1, default=str)
pd.set_option('display.width', 250); pd.set_option('display.max_columns', 30)
print(cov.to_string())
print(json.dumps(out, indent=1, default=str))
