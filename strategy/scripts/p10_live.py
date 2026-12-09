import requests, time, json, os, re
UA={'User-Agent':'Mozilla/5.0 (compatible; research-probe/1.0)'}
D=r"strategy/data_ext/probe_leading"
def g(name,url,save=None,**kw):
    try:
        r=requests.get(url,headers=UA,timeout=40,**kw)
        print(f'\n[{name}] {r.status_code} len={len(r.content)} ct={r.headers.get("content-type","")[:40]}')
        if save and r.status_code==200: open(os.path.join(D,save),'wb').write(r.content[:400000])
        return r
    except Exception as e:
        print(f'\n[{name}] ERR {str(e)[:150]}'); return None
def safe(f):
    try: f()
    except Exception as e: print('  parse-err',str(e)[:120])
def P(x): print(str(x).encode('ascii','replace').decode()[:700])

r=g('wiki pageviews song','https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/en.wikipedia/all-access/user/Choosin%27_Texas/daily/20251001/20261129','wiki_pv_choosin_texas.json')
if r is not None and r.ok:
    it=r.json()['items']; P((len(it),it[0]['timestamp'],it[-1]['timestamp'],max(x['views'] for x in it)))
r=g('musicbrainz release-groups','https://musicbrainz.org/ws/2/release-group?query=firstreleasedate:[2026-03-01 TO 2026-03-31] AND primarytype:album&limit=5&fmt=json','musicbrainz_rg_202603.json')
if r is not None and r.ok:
    j=r.json(); safe(lambda: P(('count',j.get('count'),[(x['title'],x.get('first-release-date'),x['artist-credit'][0]['name']) for x in j['release-groups'][:5]])))
time.sleep(1.2)
r=g('musicbrainz recording','https://musicbrainz.org/ws/2/recording?query=recording:"Janice STFU" AND artist:Drake&limit=3&fmt=json','musicbrainz_rec_janice.json')
if r is not None and r.ok: safe(lambda: P([(x['title'],x.get('first-release-date')) for x in r.json().get('recordings',[])]))
r=g('itunes search','https://itunes.apple.com/search?term=Janice+STFU+Drake&entity=song&limit=3','itunes_search_janice.json')
if r is not None and r.ok: safe(lambda: P([(x['trackName'],x['artistName'],x['releaseDate'],x['collectionName']) for x in r.json()['results']]))
r=g('apple rss most-played us','https://rss.applemarketingtools.com/api/v2/us/music/most-played/100/songs.json','apple_rss_us_live.json')
if r is not None and r.ok:
    j=r.json()['feed']; safe(lambda: P((j['updated'],[(x['name'],x['artistName'],x.get('releaseDate')) for x in j['results'][:5]])))
r=g('itunes rss topsongs us','https://itunes.apple.com/us/rss/topsongs/limit=100/json','itunes_rss_us_live.json')
if r is not None and r.ok:
    e=r.json()['feed']['entry']; safe(lambda: P((len(e),[(x['im:name']['label'],x['im:artist']['label']) for x in e[:5]])))
r=g('lastfm api nokey','https://ws.audioscrobbler.com/2.0/?method=chart.gettoptracks&format=json')
if r is not None: P(r.text[:150])
r=g('lastfm track page','https://www.last.fm/music/Ella+Langley/_/Choosin%27+Texas','lastfm_track_page.html')
if r is not None and r.ok:
    t=r.text; P(('listeners',re.findall(r'<abbr[^>]*title="([\d,]+)"',t)[:4],'trend' , 'listener-trend' in t, t.count('data-series')))
r=g('lastfm listener trend','https://www.last.fm/music/Ella+Langley/_/Choosin%27+Texas/+listeners?date_preset=LAST_365_DAYS')
if r is not None: P(r.text[:100].replace('\n',' '))
r=g('deezer chart api','https://api.deezer.com/chart/0/tracks?limit=5')
if r is not None and r.ok: safe(lambda: P([(x['title'],x['artist']['name'],x.get('rank')) for x in r.json()['data']]))
r=g('shazam csv world','https://www.shazam.com/services/charts/csv/top-200/world','shazam_world_live.csv')
if r is not None: P(r.text[:300])
r=g('shazam csv us','https://www.shazam.com/services/charts/csv/top-200/united-states','shazam_us_live.csv')
r=g('tokboard','https://tokboard.com/')
if r is not None: P(r.text[:200].replace('\n',' '))
r=g('google trends explore','https://trends.google.com/trends/api/explore?hl=en-US&tz=0&req={"comparisonItem":[{"keyword":"Choosin Texas","geo":"US","time":"today 12-m"}],"category":0,"property":""}')
if r is not None: P(r.text[:200])
r=g('wiki rev history list of 2026 albums','https://en.wikipedia.org/w/api.php?action=query&prop=revisions&titles=List_of_2026_albums&rvlimit=3&rvprop=timestamp|size|ids&rvstart=2026-03-01T00:00:00Z&rvdir=older&format=json')
if r is not None and r.ok: P(json.dumps(r.json())[:400])
r=g('wiki list 2026 albums wikitext','https://en.wikipedia.org/w/api.php?action=parse&page=List_of_2026_albums&prop=wikitext&format=json','wiki_list_2026_albums.json')
if r is not None and r.ok:
    w=r.json().get('parse',{}).get('wikitext',{}).get('*',''); P(len(w)); P(w[:600])
r=g('wiki hot100 2026','https://en.wikipedia.org/w/api.php?action=parse&page=List_of_Billboard_Hot_100_number_ones_of_2026&prop=wikitext&format=json','wiki_hot100_no1_2026.json')
if r is not None and r.ok:
    w=r.json().get('parse',{}).get('wikitext',{}).get('*',''); P(len(w)); P(w[:300])
r=g('kworb radio live','https://kworb.net/radio/','kworb_radio_live.html')
r=g('kworb apple us live','https://kworb.net/charts/apple_s/us.html','kworb_apple_us_live.html')
r=g('kworb pop live','https://kworb.net/pop/','kworb_pop_live.html')
r=g('kworb listeners live','https://kworb.net/spotify/listeners.html')
r=g('tiktok cc api','https://ads.tiktok.com/creative_radar_api/v1/popular_trend/sound/rank_list?period=7&page=1&limit=20&rank_type=popular&new_on_board=false&commercial_music=false&country_code=US')
if r is not None: P(r.text[:200])
r=g('billboard tiktok top50','https://www.billboard.com/charts/tiktok-billboard-top-50/')
r=g('billboard hot100 dated','https://www.billboard.com/charts/hot-100/2026-03-14/','bb_hot100_20260314_live.html')
if r is not None and r.ok:
    from bs4 import BeautifulSoup
    s=BeautifulSoup(r.text,'html.parser'); P([h.get_text(strip=True) for h in s.select('h3#title-of-a-story')[:8]])
r=g('billboard radio songs dated','https://www.billboard.com/charts/radio-songs/2026-03-14/')
r=g('billboard streaming songs dated','https://www.billboard.com/charts/streaming-songs/2026-03-14/')
r=g('genius api chart','https://genius.com/api/songs/chart?time_period=day&chart_genre=all&per_page=10','genius_chart_live.json')
if r is not None and r.ok: safe(lambda: P([(x['item']['title'],x['item'].get('stats',{}).get('pageviews')) for x in r.json()['response']['chart_items'][:5]]))
r=g('spotify embed playlist TTH','https://open.spotify.com/embed/playlist/37i9dQZF1DXcBWIGoYBM5M','spotify_embed_tth_live.html')
if r is not None and r.ok: P(('trackList' in r.text, r.text.count('"title"')))
r=g('hitsdailydouble','https://hitsdailydouble.com/')
r=g('wiki pageviews top','https://wikimedia.org/api/rest_v1/metrics/pageviews/top/en.wikipedia/all-access/2026/03/20')
if r is not None and r.ok: safe(lambda: P([(a['article'],a['views']) for a in r.json()['items'][0]['articles'][2:8]]))
