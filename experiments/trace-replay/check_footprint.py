#!/usr/bin/env python3
"""Post-hoc check (not pre-registered): in a per-site replay, for each size class
holding long-lived objects (arena B), how large did the short-lived footprint
(arena A) ever get? Usage: check_footprint.py RESULTS_DIR [PAGE_LG]"""
import csv, sys
from collections import defaultdict
d = sys.argv[1]; lg = sys.argv[2] if len(sys.argv) > 2 else "12"
maxB, maxA_slabs, maxA_objs = defaultdict(int), defaultdict(int), defaultdict(int)
for r in csv.DictReader(open(f"{d}/page{lg}_site.bins.csv")):
    k = int(r["size"])
    if r["arena"] == "B":
        maxB[k] = max(maxB[k], int(r["curregs"]))
    else:
        maxA_slabs[k] = max(maxA_slabs[k], int(r["curslabs"]))
        maxA_objs[k] = max(maxA_objs[k], int(r["curregs"]))
print("size  long-lived (max live)  short-lived (max live)  short-lived (max slabs)")
for k in sorted(maxB):
    if maxB[k] >= 10:
        print(f"{k:>5}  {maxB[k]:>21}  {maxA_objs[k]:>22}  {maxA_slabs[k]:>23}")
