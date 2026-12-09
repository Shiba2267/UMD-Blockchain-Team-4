"""Raw walk-forward predictions of all training events. Usage: python run_fit.py [keep|mask]"""
import sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import model as M
pol = sys.argv[1] if len(sys.argv) > 1 else "keep"
t = time.time()
raw = M.fit(approx_policy=pol, force=True, verbose=True)
print(pol, raw.shape, raw["event_id"].nunique(), "events", round(time.time() - t), "s")
