"""One-time: keep the 68 harness-v1 rows of the comparisons log (cumulative count stays honest), add the v2 columns."""
import sys
sys.path.insert(0, r"C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy")
import pandas as pd
from backtest import evaluate as E
old = pd.read_csv(E.LOG_PATH)
if "harness_version" in old.columns:
    print("already migrated", len(old)); sys.exit()
old["harness_version"] = "v1"
old["timing"] = "base"
old = old.reindex(columns=E._LOG_COLS)
old.to_csv(E.LOG_PATH, index=False)
print("migrated", len(old), "rows;", old.model_name.nunique(), "model names")
