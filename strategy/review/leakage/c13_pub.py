import pandas as pd
pd.set_option("display.width", 300); pd.set_option("display.max_columns", 60); pd.set_option("display.max_rows", 400); pd.set_option("display.max_colwidth", 60)
ROOT = r"C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy"
f = pd.read_csv(ROOT + "/data_ext/live/publication_first_seen.csv")
print(f.columns.tolist()); print(len(f))
print(f.source.value_counts().to_string())
x = f[f.first_seen_quality.astype(str).str.contains("observed")]
keep = [c for c in ["source","chart_date","first_seen_utc","last_poll_before_utc","bracket_minutes","first_seen_quality","source_updated_at_utc"] if c in f.columns]
print(x[x.source.str.contains("daily|global", case=False)][keep].sort_values(["source","chart_date"]).to_string())
