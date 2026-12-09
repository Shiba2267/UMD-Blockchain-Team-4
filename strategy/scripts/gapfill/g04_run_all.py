"""G04 driver, no network: parse -> cells -> build (normal) -> cells + build without the official files (validation
variant) -> validate -> README section. Re-run it whenever new files arrive in spotify/official/raw/ (G20), in
spotify/raw/wb/global_daily/ (g04_a_fetch_global_daily.py), in spotify/raw/g04_wb_track/ (g04_f_trackpage_fill.py) or after
G02 / G03 / G07 / G01 were rebuilt. Everything is recomputed from the raw files; parsed pages are cached.
Usage: python g04_run_all.py"""
import os, sys, subprocess
HERE = os.path.dirname(os.path.abspath(__file__))


def run(script, variant=""):
    env = dict(os.environ)
    if variant:
        env["G04_VARIANT"] = variant
    else:
        env.pop("G04_VARIANT", None)
    print(f"=== {script} {variant}", flush=True)
    r = subprocess.run([sys.executable, os.path.join(HERE, script)], env=env, cwd=HERE)
    if r.returncode != 0:
        sys.exit(f"{script} failed ({variant})")


run("g04_b_parse.py")
run("g04_c_cells.py")
run("g04_d_build.py")
run("g04_c_cells.py", "noofficial")
run("g04_d_build.py", "noofficial")
run("g04_e_validate.py")
if os.path.exists(os.path.join(HERE, "g04_g_readme.py")):
    run("g04_g_readme.py")
