"""Finding 7: m2 predictions must not depend on PYTHONHASHSEED. Usage: python t03_m2_repro.py  (spawns 2 children)"""
import os, subprocess, sys
R = r"C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy"
if len(sys.argv) > 1:
    sys.path.insert(0, R); sys.path.insert(0, R + "/models/m2_dynamics")
    import pandas as pd, model
    p = model.predict([1242681, 98168])
    s = pd.read_parquet(R + "/models/m2_dynamics/preds_variants/preds_base_keep.parquet")
    m = p.merge(s, on=["event_id", "market_id", "feed", "days_known"], suffixes=("", "_stored"))
    print("PYTHONHASHSEED", os.environ.get("PYTHONHASHSEED"), "rows", len(m), "max |diff| vs stored (seed 0):", float((m.p_model - m.p_model_stored).abs().max()))
else:
    for seed in ("1", "12345"):
        subprocess.run([sys.executable, __file__, "child"], env=dict(os.environ, PYTHONHASHSEED=seed))
