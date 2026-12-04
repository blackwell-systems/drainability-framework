#!/usr/bin/env python3
"""Pilot gate: check that a workload creates the conditions under which routing
could pay, WITHOUT looking at routing outcomes.

Reads only (a) a per-site replay's per-class live counts and footprints (run
with class=phase) and (b) the replayer's profile output (class=phase). It never
compares mixed and routed slab counts. Long-lived means still alive at the next
phase marker.
  G1 footprint: in the classes holding 80% of the long-lived objects allocated
     during peak 1, the peak short-lived footprint (slabs, during peak 1) is at
     least 10 x the slabs those long-lived objects need packed
  G2 predictability: the call-site rule catches >= 80% of long-lived
     allocations and misroutes <= 5% of short-lived ones
Usage: gate.py SITE_PREFIX PROFILE_TXT
"""
import csv
import math
import re
import sys
from collections import defaultdict

pre, prof = sys.argv[1], sys.argv[2]
phase = {int(r["event"]): int(r["phase"]) for r in csv.DictReader(open(pre + ".summary.csv"))}
first = {}
for e in sorted(phase):
    first.setdefault(phase[e], e)
e_peak, e_trough = first[1], first[2]  # samples at the markers starting peak 1 and trough 1
B0, B1, C, maxA = defaultdict(int), defaultdict(int), {}, defaultdict(int)
for r in csv.DictReader(open(pre + ".bins.csv")):
    e, k = int(r["event"]), int(r["size"])
    C[k] = int(r["nregs"])
    if r["arena"] == "B":
        if e == e_peak:
            B0[k] = int(r["curregs"])
        if e == e_trough:
            B1[k] = int(r["curregs"])
    elif phase.get(e) == 1:
        maxA[k] = max(maxA[k], int(r["curslabs"]))
rec = {k: max(0, B1[k] - B0[k]) for k in set(B1) | set(B0)}  # long-lived objects allocated during peak 1
tot = sum(rec.values())
top, acc = [], 0
for k, v in sorted(rec.items(), key=lambda kv: -kv[1]):
    if acc >= 0.8 * tot:
        break
    top.append(k)
    acc += v
packed = sum(math.ceil(rec[k] / C[k]) for k in top)
foot = sum(maxA[k] for k in top)
print(f"long-lived objects allocated in peak 1 and alive at trough 1: {tot}; classes covering 80%: {sorted(top)}")
for k in sorted(top):
    print(f"  {k:>5} B: long-lived {rec[k]:>8} (packed {math.ceil(rec[k] / C[k]):>6} slabs)  "
          f"short-lived peak {maxA[k]:>7} slabs")
g1 = tot > 0 and foot >= 10 * packed
print(f"G1 footprint: short-lived peak {foot} slabs vs 10 x packed {10 * packed}: {'PASS' if g1 else 'FAIL'}")
m = re.search(r"class=phase .*catches ([\d.]+)% of long allocs, misroutes ([\d.]+)% of short", open(prof).read())
catch, mis = float(m.group(1)), float(m.group(2))
g2 = catch >= 80 and mis <= 5
print(f"G2 predictability (class=phase): catches {catch}%, misroutes {mis}%: {'PASS' if g2 else 'FAIL'}")
print("GATE", "PASS" if g1 and g2 else "FAIL")
