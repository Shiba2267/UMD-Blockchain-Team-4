import hashlib, json, sys
from pathlib import Path
root = Path(__file__).resolve().parents[1]
files = sorted([p for p in (root/"backtest").glob("*.py")] + [root/"backtest/out/spread_table.csv"] +
               [root/"models"/m/"model.py" for m in ("m1_projection","m2_dynamics","m3_market_blend")] +
               [root/"models/m1_projection/raw_train.parquet", root/"models/m1_projection/raw_train_late.parquet"])
out = {str(p.relative_to(root)).replace("\\","/"): hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
(root/"report"/sys.argv[1]).write_text(json.dumps(out, indent=1))
print(json.dumps(out, indent=1))
