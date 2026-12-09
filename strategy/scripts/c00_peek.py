import pandas as pd, glob, os
R=r"C:\Users\Sheam\Blockchain Project\UMD-Blockchain-Team-4\strategy"
for f in ["data_ext/derived/prices_all.parquet","data_ext/derived/trades_all.parquet","data_ext/tape_enriched_roles.parquet","data_ext/probe_polymarket/gap_fill/markets.parquet","data_ext/probe_polymarket/gap_fill/prices_fid10.parquet","data_ext/event_ref.csv","data_ext/probe_polymarket/gamma_song_markets_full_fields.csv","data_ext/probe_billboard/hot100_weekly_2025-10_to_2026-11.csv","audit/02_tables/samples.csv","audit/tables_01/event_timeline.csv","data_ext/04_spotify_global_event_reconstruction.csv","data_ext/04_leader_price_lag24h.csv","data_ext/probe_spotify/validate_weekly_vs_polymarket.csv"]:
    p=os.path.join(R,f)
    d=pd.read_parquet(p) if p.endswith("parquet") else pd.read_csv(p,nrows=2000)
    print("\n==",f,d.shape); print(d.dtypes.to_string()[:1500]); print(d.head(2).to_string()[:1200])
print(sorted(os.listdir(os.path.join(R,"data_ext/probe_spotify")))[:40])
print(sorted(os.listdir(os.path.join(R,"data_ext/probe_spotify/wb")))[:10])
for sub in ["global_weekly","us_weekly","us_daily"]:
    L=sorted(os.listdir(os.path.join(R,"data_ext/probe_spotify/wb",sub))); print(sub,len(L),L[:4])
for c in glob.glob(os.path.join(R,"data_ext/probe_spotify/cdx_*.csv")):
    d=pd.read_csv(c); print(c,d.shape,list(d.columns)); print(d.head(3).to_string())
