#!/usr/bin/env python3
"""Score the huge-page analysis against HUGEPAGE_PREDICTIONS.md. Writes results/HUGEPAGE.md."""
import csv
R = "results/hugepage"
TRACES = [("redis-deletes", False), ("sqlite", False), ("gcc", False), ("redis-conn", True), ("nginx", True),
          ("python-batch", True), ("py-compileall", False), ("py-zipfile", False), ("git-gc", False), ("jq", False),
          ("redis-lists", True), ("nginx-large", True)]
CONSTRUCTED = {"python-batch"}

def rows(name, mode):
    return list(csv.DictReader(open(f"{R}/{name}_{mode}.summary.csv")))

def scored(rs, troughs):
    if troughs:
        return [r for r in rs if r["phase"] in ("2", "5")]
    return rs[1:]

def mean(xs):
    xs = list(xs); return sum(xs) / len(xs) if xs else float("nan")

out, h1, h2_hits = [], [], []
for name, troughs in TRACES:
    m, o = rows(name, "mixed"), rows(name, "oracle")
    om = {r["event"]: r for r in o}
    ms = [r for r in scored(m, troughs) if r["event"] in om]
    p_m = mean(float(r["arenaA_pactive"]) + float(r["arenaB_pactive"]) for r in ms)
    p_o = mean(float(om[r["event"]]["arenaA_pactive"]) + float(om[r["event"]]["arenaB_pactive"]) for r in ms)
    g_m = mean(float(r["reg2m"]) for r in ms)
    g_o = mean(float(om[r["event"]]["reg2m"]) for r in ms)
    s4 = (p_m - p_o) / p_m if p_m else float("nan")
    s2 = (g_m - g_o) / g_m if g_m else float("nan")
    ok1 = s2 >= s4 - 0.02
    h1.append(ok1)
    if name not in CONSTRUCTED and s4 < 0.10 and s2 >= 0.20:
        h2_hits.append(name)
    out.append(f"| {name}{' (constructed)' if name in CONSTRUCTED else ''} | {len(ms)} | {p_m:.0f} -> {p_o:.0f} | {100*s4:.1f}% | "
               f"{g_m:.1f} -> {g_o:.1f} | {100*s2:.1f}% | {'yes' if ok1 else 'NO'} |")
L = ["# Huge-page results", "",
     "Scored by `score_hugepage.py` against `HUGEPAGE_PREDICTIONS.md` (committed before the run).", "",
     f"**H1 (savings at 2 MiB >= savings at 4 KiB - 2 points): {sum(h1)} of {len(h1)} traces.** "
     f"**H2 (a real trace with < 10% savings at 4 KiB and >= 20% at 2 MiB): {'held' if h2_hits else 'did not hold'}"
     f"{' (' + ', '.join(h2_hits) + ')' if h2_hits else ''}.**", "",
     "| trace | scored samples | 4 KiB pages held, mixed -> oracle | savings at 4 KiB | 2 MiB regions held, mixed -> oracle | savings at 2 MiB | H1 |",
     "|---|---|---|---|---|---|---|"] + out
open("results/HUGEPAGE.md", "w").write("\n".join(L) + "\n")
print("\n".join(L))
