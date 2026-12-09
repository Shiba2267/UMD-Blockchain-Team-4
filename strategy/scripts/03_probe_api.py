"""Probe Polymarket Data API: (1) taker_only=true to label maker/taker, validate tx heuristic; (2) positions for one wallet to understand reported PnL.
Public endpoints, no auth. Saves raw samples to strategy/data_ext/probe_top_traders/."""
import requests, json, os, pandas as pd, numpy as np, sys
O = 'strategy/data_ext/'; PD_ = O + 'probe_top_traders/'; os.makedirs(PD_, exist_ok=True)
DATA = 'https://data-api.polymarket.com/v2'; S = requests.Session(); S.headers.update({'User-Agent': 'curl/8.4.0', 'Accept': '*/*'})
def get_all(url, maxpages=60):
    rows, cur = [], None
    for _ in range(maxpages):
        r = S.get(url + ('&cursor=' + requests.utils.quote(cur) if cur else ''), timeout=60); r.raise_for_status(); p = r.json()
        rows += p['data']
        if not p['pagination'].get('has_more'): break
        cur = p['pagination']['next_cursor']
    return rows
a = pd.read_parquet(O + 'tape_enriched.parquet')
eid = int(sys.argv[1]) if len(sys.argv) > 1 else 438485
try:
    tk = get_all(f'{DATA}/trades?event_id={eid}&limit=1000&taker_only=true')
    json.dump(tk, open(PD_ + f'trades_taker_only_{eid}.json', 'w'))
    tk = pd.DataFrame(tk); print('taker_only rows', len(tk), 'cols', list(tk.columns)[:12])
    loc = a[a.event_id == eid]; print('cached tape rows for event (maker+taker)', len(loc), 'distinct tx', loc.tx.nunique(), ' taker-only distinct tx', tk.transaction_hash.nunique())
    key = lambda d, tx, w: set(zip(d[tx], d[w]))
    tkset = key(tk, 'transaction_hash', 'proxy_wallet')
    loc = loc.assign(api_taker=[(x, y) in tkset for x, y in zip(loc.tx, loc.wallet)])
    print('share of tape rows flagged taker by API', round(loc.api_taker.mean(), 3), ' tx with exactly one api-taker wallet', round((loc[loc.api_taker].groupby('tx').wallet.nunique() == 1).reindex(loc.tx.unique()).fillna(False).mean(), 3))
    print('heuristic role vs API taker flag (rows):'); print(pd.crosstab(loc.role, loc.api_taker))
    loc[['tx', 'wallet', 'api_taker']].drop_duplicates().to_csv(PD_ + f'taker_flags_{eid}.csv', index=False)
    amb = loc[loc.role == 'ambig']; amb = amb.assign(c0=amb.dir * (amb.pe - amb.p0))
    print('ambiguous 2-row tx: mean signed (trade px - prior sampled px) cents, api taker vs maker:', (100 * amb.groupby('api_taker').c0.mean()).round(2).to_dict())
except Exception as e:
    print('TAKER PROBE FAILED', repr(e))
try:
    w = '0x805a922574d7d6b158b7bbb49a6fa8925eb60635'  # Snoorrason (public address from top10_traders.csv)
    evs = sorted(a[a.wallet == w].event_id.unique()); out = []
    for i in range(0, len(evs), 10):
        ids = ','.join(str(x) for x in evs[i:i + 10])
        for status in ['OPEN', 'CLOSED', 'open', 'closed']:
            try: out += [dict(p, _status=status) for p in get_all(f'{DATA}/positions?user={w}&event_id={ids}&status={status}&limit=1000')]
            except Exception as e: print('  status', status, 'err', repr(e)[:100])
    json.dump(out, open(PD_ + 'positions_snoorrason.json', 'w')); p = pd.DataFrame(out); print('positions rows', len(p)); print(list(p.columns))
    if len(p):
        num = [c for c in p.columns if any(k in c.lower() for k in ['pnl', 'bought', 'size', 'price', 'value'])]
        print(p[num].apply(pd.to_numeric, errors='coerce').sum().round(1).to_dict())
        pc = [c for c in p.columns if 'total_pnl' in c.lower() or c == 'totalPnl']
        if pc:
            p['_tp'] = pd.to_numeric(p[pc[0]], errors='coerce'); show = [c for c in ['title', 'outcome', 'size', 'avg_price', 'total_bought', 'realized_pnl', 'cash_pnl', '_tp', '_status'] if c in p.columns]
            print(p.sort_values('_tp', ascending=False)[show].head(12).to_string()); print(p.sort_values('_tp')[show].head(6).to_string())
except Exception as e:
    print('POSITIONS PROBE FAILED', repr(e))
