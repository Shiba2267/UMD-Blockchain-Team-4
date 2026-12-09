import pathlib
d = pathlib.Path(r"C:/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy/models/m2_dynamics")
p = d / "RESULTS_tail.md"
s = p.read_text(encoding="utf-8")
a = """with a real fill, and on tape fills only the result is +0.0c to +5.0c on 5-13 trades with intervals of +-15c or
more."""
b = """with a real fill, and on tape fills only the result is +0.0c to +14.1c on 3-13 trades, every interval spanning zero
(lower bounds -3c to -20c)."""
assert a in s; s = s.replace(a, b)
a = "(p10-p90 interval covers 81-87%\n  of realised weekly totals for incumbent, catalyst and debut songs)"
b = "(p10-p90 interval covers 80-87%\n  of realised weekly totals for incumbent, catalyst and debut songs)"
assert a in s; s = s.replace(a, b)
p.write_text(s, encoding="utf-8")
