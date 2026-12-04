#!/usr/bin/env python3
"""Diagnostic: decompose the mixed-minus-isolated resident difference (round 2, R2, 64 KiB)."""
import csv, glob, os, sys
from collections import defaultdict
D = sys.argv[1] if len(sys.argv) > 1 else "results/diag/r2_64k"
PAGE = 65536
runs = {}
for f in glob.glob(os.path.join(D, "*.csv")):
    b = os.path.basename(f)[:-4].split("_")  # page16_mode_pX_sY
    runs[(b[1], float(b[2][1:]), int(b[3][1:]))] = {int(r["request"]): r for r in csv.DictReader(open(f))}
def g(r, k): return float(r[k])
print("p    seed  t     dAct  dDirty dMuzzy dMeta  dRes(je) dRSS(kernel)   [KiB]")
agg = defaultdict(lambda: defaultdict(list))
for (mode, p, s) in sorted(k for k in runs if k[0] == "mixed"):
    m, i = runs[("mixed", p, s)], runs[("isolated", p, s)]
    for t in sorted(m):
        if m[t]["phase"] != "trough" or t not in i:
            continue
        A = lambda r: (g(r, "arena_req_pactive") + g(r, "arena_ll_pactive")) * PAGE
        row = dict(dAct=A(m[t]) - A(i[t]),
                   dDirty=(g(m[t], "pdirty") - g(i[t], "pdirty")) * PAGE,
                   dMuzzy=(g(m[t], "pmuzzy") - g(i[t], "pmuzzy")) * PAGE,
                   dMeta=g(m[t], "metadata") - g(i[t], "metadata"),
                   dRes=g(m[t], "resident") - g(i[t], "resident"),
                   dRSS=(g(m[t], "rss_kib") - g(i[t], "rss_kib")) * 1024)
        after = t % 800 >= 450
        for k, v in row.items():
            agg[(p, "after" if after else "before")][k].append(v)
        if s == 1:
            print(f"{p:<4} {s}    {t:<5} " + " ".join(f"{row[k]/1024:7.0f}" for k in ("dAct", "dDirty", "dMuzzy", "dMeta", "dRes", "dRSS")))
print("\nMeans over seeds and samples (KiB):")
for key in sorted(agg):
    a = agg[key]
    print(key, " ".join(f"{k}={sum(v)/len(v)/1024:.0f}" for k, v in a.items()))
