R = r"C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy/models/"
def patch(path, pairs):
    s = open(path, encoding="utf-8").read()
    for old, new in pairs:
        assert s.count(old) == 1, (path, old[:60], s.count(old))
        s = s.replace(old, new)
    open(path, "w", encoding="utf-8", newline="\n").write(s)

patch(R + "m2_dynamics/model.py", [(
'''        for sk in listed:
            i = H.kidx.get(sk)''',
'''        for sk in sorted(listed):       # sorted: a set of str iterates in PYTHONHASHSEED order (review finding)
            i = H.kidx.get(sk)''')])

patch(R + "m1_projection/model.py", [(
'''    path = RAW_TRAIN_PATH if approx_policy == "keep" else HERE / f"raw_train_{approx_policy}.parquet"
    if path.exists() and not force:''',
'''    # one cache per (timing scenario, approx policy): the raw predictions depend on the grid's decision times
    timing = grid_mod.active_timing()
    tag = ("" if timing == "base" else f"_{timing}") + ("" if approx_policy == "keep" else f"_{approx_policy}")
    path = RAW_TRAIN_PATH if not tag else HERE / f"raw_train{tag}.parquet"
    if path.exists() and not force:''')])
print("ok")
