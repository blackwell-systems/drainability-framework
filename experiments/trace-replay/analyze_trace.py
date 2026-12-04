#!/usr/bin/env python3
"""Compare measured retained slabs in a replayed trace with the packed and random-occupancy references.

For each sample and small size class k in an arena: N_k = live objects (curregs), S_k = slabs (curslabs),
C_k = objects per slab, F_k = the most slabs class k has used in that arena so far.
  packed_k = ceil(N_k / C_k)          (Theorem 3 lower bound)
  random_k = occ(N_k, F_k)            (uniform scattering over the footprint)
Trough samples: live bytes below `trough_frac` of the running peak.
Usage: analyze_trace.py RESULTS_DIR [trough_frac]
"""
import csv, math, os, sys
from collections import defaultdict

def occ(v, f):
    return f * (1 - (1 - 1 / f) ** v) if v > 0 and f >= 1 else 0.0

def load(prefix):
    summ = list(csv.DictReader(open(prefix + ".summary.csv")))
    bins = defaultdict(list)
    for r in csv.DictReader(open(prefix + ".bins.csv")):
        bins[int(r["event"])].append(r)
    return summ, bins

def analyze(prefix, trough_frac):
    summ, bins = load(prefix)
    fmax = {}
    peak_live = 0
    rows = []
    for s in summ:
        e = int(s["event"]); live = int(s["live_bytes"])
        peak_live = max(peak_live, live)
        S = P = R = N = 0.0
        for b in bins.get(e, []):
            key = (b["arena"], int(b["size"]))
            cs, cr, C = int(b["curslabs"]), int(b["curregs"]), int(b["nregs"])
            fmax[key] = max(fmax.get(key, 0), cs)
            S += cs; N += cr
            P += math.ceil(cr / C) if cr else 0
            R += occ(cr, fmax[key])
        rows.append(dict(event=e, live=live, trough=live < trough_frac * peak_live and peak_live > 0,
                         slabs=S, packed=P, random=R, objs=N))
    return rows

def main():
    d = sys.argv[1]; tf = float(sys.argv[2]) if len(sys.argv) > 2 else 0.5
    out = []
    for lg in (12, 14, 16):
        res = {m: analyze(os.path.join(d, f"page{lg}_{m}"), tf) for m in ("mixed", "oracle", "site")}
        tr = [i for i, r in enumerate(res["mixed"]) if r["trough"]]
        def m(mode, k): return sum(res[mode][i][k] for i in tr) / len(tr) if tr else float("nan")
        S, P, R = m("mixed", "slabs"), m("mixed", "packed"), m("mixed", "random")
        scatter = (S - P) / (R - P) if R - P > 0 else float("nan")
        out.append((lg, len(tr), S, P, R, scatter, m("oracle", "slabs"), m("site", "slabs")))
    print("page  trough_samples  mixed_slabs  packed  random_occ  scatter_index  oracle_slabs  site_slabs")
    for lg, n, S, P, R, sc, O, St in out:
        print(f"{2**lg//1024:>3}K  {n:>14}  {S:>11.1f}  {P:>6.1f}  {R:>10.1f}  {sc:>13.2f}  {O:>12.1f}  {St:>10.1f}")

if __name__ == "__main__":
    main()
