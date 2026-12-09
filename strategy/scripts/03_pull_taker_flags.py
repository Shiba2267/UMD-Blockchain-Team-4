"""Pull taker_only=true trades for every cached (closed) event to label each (tx, wallet) row maker/taker.
Output: strategy/data_ext/03_taker_flags.parquet (tx, wallet). Public Data API, no auth."""
import requests, json, os, glob, time, pandas as pd
from concurrent.futures import ThreadPoolExecutor
O = 'strategy/data_ext/'; C = O + 'probe_top_traders/taker_only/'; os.makedirs(C, exist_ok=True)
DATA = 'https://data-api.polymarket.com/v2'
def fetch(eid):
    f = C + f'{eid}.json'
    if os.path.exists(f): return json.load(open(f))
    s = requests.Session(); s.headers.update({'User-Agent': 'curl/8.4.0', 'Accept': '*/*'}); rows, cur = [], None
    while True:
        for att in range(6):
            try:
                r = s.get(f'{DATA}/trades?event_id={eid}&limit=1000&taker_only=true' + ('&cursor=' + requests.utils.quote(cur) if cur else ''), timeout=60)
                if r.status_code in (429, 500, 502, 503, 504): raise IOError(r.status_code)
                r.raise_for_status(); p = r.json(); break
            except Exception as e:
                if att == 5: raise
                time.sleep(1.5 * 2 ** att)
        rows += [(x['transaction_hash'], x['proxy_wallet']) for x in p['data']]
        if not p['pagination'].get('has_more'): break
        cur = p['pagination']['next_cursor']
    json.dump(rows, open(f, 'w')); return rows
eids = sorted(int(os.path.basename(f)[:-5]) for f in glob.glob('polymarket-history/cache/trades/*.json'))
with ThreadPoolExecutor(4) as ex: res = list(ex.map(fetch, eids))
df = pd.DataFrame([r for lst in res for r in lst], columns=['tx', 'wallet']).drop_duplicates()
df.to_parquet(O + '03_taker_flags.parquet', index=False)
a = pd.read_parquet(O + 'tape_enriched.parquet'); k = set(zip(df.tx, df.wallet)); a['api_taker'] = [(x, y) in k for x, y in zip(a.tx, a.wallet)]
g = a.groupby('tx').api_taker.sum()
print('events', len(eids), 'taker rows', len(df), 'tape tx', a.tx.nunique(), 'tx with >=1 taker-flagged wallet row', int((g > 0).sum()), 'tx with none', int((g == 0).sum()))
print(pd.crosstab(a.role, a.api_taker))
