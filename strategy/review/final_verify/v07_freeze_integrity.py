import hashlib, json, os, datetime as dt
from pathlib import Path
R = Path("C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy")
def ut(p): return dt.datetime.fromtimestamp(p.stat().st_mtime, dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
for f in ["report/FREEZE.md", "report/frozen_spec.json", "report/_hashes_at_freeze.json", "report/_hashes_before_scoring.json", "report/_hashes_after_holdout.json", "report/build/hashes_after_report.json", "report/HOLDOUT.md", "report/REPORT.md", "report/holdout_a_predict.py", "report/holdout_b_score.py", "report/_freeze_view.py", "report/_holdout_view.py", "report/_holdout_view2.py", "report/_holdout_view3.py"]:
    p = R / f; print(f, "mtime UTC", ut(p), "sha256", hashlib.sha256(p.read_bytes()).hexdigest()[:8], "ctime", dt.datetime.fromtimestamp(p.stat().st_ctime, dt.timezone.utc).strftime("%H:%M:%S"))
hs = {k: json.loads((R / "report" / k).read_text()) for k in ["_hashes_at_freeze.json", "_hashes_before_scoring.json", "_hashes_after_holdout.json"]}
hs["after_report"] = json.loads((R / "report/build/hashes_after_report.json").read_text())
base = hs["_hashes_at_freeze.json"]
for k, v in hs.items(): print(k, "identical to at_freeze:", v == base)
now = {f: hashlib.sha256((R / f).read_bytes()).hexdigest() for f in base}
print("current files identical to at_freeze:", now == base, [f for f in base if now[f] != base[f]])
fz = (R / "report/FREEZE.md").stat().st_mtime
print("\nfiles under models/ and backtest/ modified AFTER FREEZE.md mtime:")
allf = []
for d in ["models", "backtest"]:
    for p in (R / d).rglob("*"):
        if p.is_file():
            allf.append(p)
            if p.stat().st_mtime > fz: print("  ", p.relative_to(R), ut(p), p.stat().st_size)
print("total files", len(allf), "in hash list", len(base))
code = [p for p in allf if p.suffix in (".py",) and "__pycache__" not in str(p)]
print("code files NOT in hash list:", [str(p.relative_to(R)) for p in code if str(p.relative_to(R)).replace("\\", "/") not in base])
print("\nlatest 12 mtimes among non-pyc files in models/ + backtest/ before freeze:")
for p in sorted([p for p in allf if p.stat().st_mtime <= fz and "__pycache__" not in str(p)], key=lambda p: -p.stat().st_mtime)[:12]: print("  ", p.relative_to(R), ut(p))
print("\ndata_ext files modified in the 3h before freeze or after (top-level pm/spotify/xwalk):")
for d in ["data_ext/pm", "data_ext/spotify", "data_ext/xwalk"]:
    for p in (R / d).glob("*"):
        if p.is_file() and p.stat().st_mtime > fz - 3 * 3600: print("  ", p.relative_to(R), ut(p))
for f in ["data_ext/pm/event_master.csv", "data_ext/pm/market_master.csv", "data_ext/pm/tape_all_roles.parquet", "data_ext/pm/prices_10m_all.parquet", "data_ext/pm/prices_1m/spotify_global.parquet", "data_ext/spotify/global_daily_song.parquet", "data_ext/spotify/weekly_top200_global.parquet"]:
    print("  ", f, ut(R / f))
