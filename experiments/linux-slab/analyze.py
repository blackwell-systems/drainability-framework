#!/usr/bin/env python3
"""Score results/runs.jsonl against PREDICTIONS.md; write results/RESULTS.md."""
import json, math, os
from collections import defaultdict
from predict import yao, cardenas, CACHES

here = os.path.dirname(os.path.abspath(__file__))
runs = [json.loads(l) for l in open(os.path.join(here, "results/runs.jsonl")) if l.strip()]

score = defaultdict(lambda: [0, 0])   # prediction -> [held, cells]
rows = defaultdict(list)              # (pattern, V, cache) -> [(retained, cached)]
misses = []


def check(name, ok, what):
    score[name][1] += 1
    if ok:
        score[name][0] += 1
    else:
        misses.append(f"{name}: {what}")


for r in runs:
    p, V, N = r["pattern"], r["V"], r["N"]
    ncpu = sum((int(b) - int(a) + 1) if "-" in part else 1
               for part in r["cpus_online"].split(",")
               for a, _, b in [part.partition("-")])
    for cache, c in CACHES.items():
        base, shr, fre = r["base"][cache], r["shrunk"][cache], r["freed"][cache]
        ret = shr["slabs"] - base["slabs"]
        cached = fre["slabs"] - shr["slabs"]
        surv = shr["objects"] - base["objects"]
        prm = r["params"][cache]
        tag = f"{p} V={V} {cache} seed={r['seed']}"
        rows[(p, V, cache)].append((ret, cached))
        if p == "random":
            y, cd = yao(N, c, V), cardenas(N, c, V)
            check("S1", abs(ret - y) <= max(0.02 * y, 10), f"{tag}: {ret} vs Yao {y:.0f}")
            check("S2", abs(ret - cd) <= max(0.03 * cd, 10), f"{tag}: {ret} vs Cardenas {cd:.0f}")
        elif p == "packed":
            lb = math.ceil(V / c)
            check("S3", lb - 2 <= ret <= lb + 5, f"{tag}: {ret} vs {lb}")
        elif p == "stride":
            check("S4", V - 2 <= ret <= V + 5, f"{tag}: {ret} vs {V}")
        check("S5", abs(surv - V) <= max(0.01 * V, 20), f"{tag}: survivors {surv} vs {V}")
        K = prm["min_partial"] + ncpu * (math.ceil(2 * prm["cpu_partial"] / c) + 1)
        check("S6", 0 <= cached <= K, f"{tag}: cached {cached} vs K {K}")

out = ["# Linux SLUB results", "",
       f"{len(runs)} runs; predictions in PREDICTIONS.md (committed before the runs).", "",
       "| prediction | held | cells |", "|---|---:|---:|"]
for k in sorted(score):
    out.append(f"| {k} | {score[k][0]} | {score[k][1]} |")
out += ["", "## Retained slabs (mean of runs, range) and amplification", "",
        "| pattern | V | cache | predicted | measured mean | range | amplification | cached empty slabs |",
        "|---|---:|---|---:|---:|---:|---:|---:|"]
for (p, V, cache), vals in sorted(rows.items(), key=lambda kv: ({"random": 0, "packed": 1, "stride": 2}[kv[0][0]], kv[0][1], kv[0][2])):
    c = CACHES[cache]
    pred = yao(105000, c, V) if p == "random" else (math.ceil(V / c) if p == "packed" else V)
    rets = [v[0] for v in vals]
    m = sum(rets) / len(rets)
    out.append(f"| {p} | {V} | {cache} | {pred:.0f} | {m:.0f} | {min(rets)}-{max(rets)} | {m * c / V:.1f} | {max(v[1] for v in vals)} max |")
out += ["", "## Misses", ""] + ([f"- {m}" for m in misses] or ["None."])
open(os.path.join(here, "results/RESULTS.md"), "w").write("\n".join(out) + "\n")
print("\n".join(out[:12]))
print(f"misses: {len(misses)}")
