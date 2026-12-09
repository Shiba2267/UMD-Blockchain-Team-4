import os, json
S="C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy"
sizes={}; counts={}
for root,dirs,files in os.walk(S):
    tot=0
    for f in files:
        try: tot+=os.path.getsize(os.path.join(root,f))
        except OSError: pass
    rel=os.path.relpath(root,S).replace("\\","/")
    parts=[] if rel=="." else rel.split("/")
    for i in range(len(parts)+1):
        k="/".join(parts[:i]) or "."
        sizes[k]=sizes.get(k,0)+tot; counts[k]=counts.get(k,0)+len(files)
json.dump({"sizes":sizes,"counts":counts},open(S+"/report/build/sizes.json","w"))
print("TOTAL",sizes["."]/1e6,counts["."])
for k in sorted(sizes):
    d=k.count("/")
    if k!="." and d<=2 and sizes[k]>2e6: print(f"{sizes[k]/1e6:9.1f} MB {counts[k]:7d} files  {k}")
print("--- raw-like dirs")
for k in sorted(sizes):
    b=k.split("/")[-1].lower()
    if (b.startswith("raw") or b in("interim","cache","wb","work","__pycache__","logs","tmp") or "probe" in b) and not any((p.lower().startswith("raw") or "probe" in p.lower()) for p in k.split("/")[:-1]):
        print(f"{sizes[k]/1e6:9.1f} MB {counts[k]:7d} files  {k}")
