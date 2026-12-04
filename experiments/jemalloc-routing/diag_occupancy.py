#!/usr/bin/env python3
"""Diagnostic: R2a-style occupancy check (mixed minus isolated active slabs) on diag runs, after the pause."""
import csv, glob, math, os, sys
from collections import defaultdict
NREGS = {64: 1024, 128: 512, 256: 256, 512: 128}  # 64 KiB build
def occ(v, f): return f * (1 - (1 - 1 / f) ** v) if v > 0 else 0.0
for d in sys.argv[1:]:
    runs = {}
    for f in glob.glob(os.path.join(d, "*.csv")):
        b = os.path.basename(f)[:-4].split("_")
        runs[(b[1], float(b[2][1:]), int(b[3][1:]))] = {int(r["request"]): r for r in csv.DictReader(open(f))}
    cell = defaultdict(lambda: [[], []])
    for (mode, p, s) in [k for k in runs if k[0] == "mixed"]:
        m, i = runs[("mixed", p, s)], runs[("isolated", p, s)]
        for t in m:
            if m[t]["phase"] != "trough" or t % 800 < 450 or t not in i:
                continue
            A = lambda r: float(r["arena_req_pactive"]) + float(r["arena_ll_pactive"])
            vk = [float(x) for x in m[t]["live_ll_by_class"].split(";")]
            pr = sum(2 * occ(v / 2, 4096 / NREGS[c]) - 2 * math.ceil(v / 2 / NREGS[c]) for v, c in zip(vk, (64, 128, 256, 512)))
            cell[p][0].append(A(m[t]) - A(i[t])); cell[p][1].append(pr)
    print(d)
    for p in sorted(cell):
        a, b = cell[p]
        print(f"  p={p}: measured {sum(a)/len(a):.1f} slabs, predicted {sum(b)/len(b):.1f}")
