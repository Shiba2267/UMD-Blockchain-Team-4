import requests, time, json, sys, os
UA={'User-Agent':'Mozilla/5.0 (compatible; research-probe/1.0)'}
OUT=r"strategy/data_ext/probe_leading/cdx_availability.json"
urls=sys.argv[1:] or [l.strip() for l in open(r"strategy/scripts/p10_cdx_urls.txt") if l.strip() and not l.startswith('#')]
res=json.load(open(OUT)) if os.path.exists(OUT) else {}
for u in urls:
    if u in res and 'error' not in res[u]: continue
    q={'url':u,'output':'json','fl':'timestamp,statuscode,length','filter':'statuscode:200','collapse':'timestamp:8','from':'20251001','to':'20261130','limit':'2000'}
    for attempt in range(3):
        try:
            r=requests.get('https://web.archive.org/cdx/search/cdx',params=q,headers=UA,timeout=90)
            if r.status_code!=200: raise Exception('http %s'%r.status_code)
            rows=r.json()[1:] if r.text.strip() else []
            days=sorted({x[0][:8] for x in rows})
            import collections
            bym=collections.Counter(d[:6] for d in days)
            res[u]={'days':len(days),'first':days[0] if days else None,'last':days[-1] if days else None,'by_month':dict(sorted(bym.items())),'median_len':sorted(int(x[2]) for x in rows)[len(rows)//2] if rows else None}
            break
        except Exception as e:
            res[u]={'error':str(e)[:200]}; time.sleep(8)
    print(u, json.dumps(res[u])); sys.stdout.flush()
    json.dump(res,open(OUT,'w'),indent=1)
    time.sleep(2)
