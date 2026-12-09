p = r"C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy/review/RESOLUTION.md"
s = open(p, encoding="utf-8").read()
a = "- The 16 logged calls of family C per model re-fit m3 on each timing grid (it reads the mid); m1 and m2 do not read\n  prices, so their predictions differ across timings only through late listings."
b = "- m3 reads the mid, so it is re-fitted on each timing grid; m1 and m2 do not read prices, so their predictions\n  differ across timings only through markets listed between the decision times."
assert a in s; s = s.replace(a, b)
a = "primary rule is $2 to $8."; assert a in s; s = s.replace(a, "primary rule is $2 to $9.")
open(p, "w", encoding="utf-8", newline="\n").write(s)
