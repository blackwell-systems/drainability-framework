#!/usr/bin/env python3
"""Score round 3 against PREDICTIONS-3.md (committed before the runs). Writes results/ROUND3.md."""
import csv
import glob
import math
import os
import re
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "results")
NREGS = {
    4096: {64: 64, 128: 32, 256: 16, 512: 8},
    16384: {64: 256, 128: 128, 256: 64, 512: 32},
    65536: {64: 1024, 128: 512, 256: 256, 512: 128},
}
CLASSES = (64, 128, 256, 512)


def occ(v, f):
    return f * (1 - (1 - 1 / f) ** v) if v > 0 else 0.0


def mean(xs):
    xs = list(xs)
    return sum(xs) / len(xs)


def main():
    runs = {}
    for path in glob.glob(os.path.join(RES, "round3", "*.csv")):
        info = {}
        for line in open(path[:-4] + ".log"):
            for k, v in re.findall(r"(\w+)=([^\s]+)", line):
                info.setdefault(k, v)
        key = (int(info["jemalloc_page"]), float(info["p"]), int(info["seed"]), info["mode"])
        runs[key] = {int(r["request"]): r for r in csv.DictReader(open(path))}
    cells = defaultdict(list)
    for (page, p, seed, mode) in sorted(runs):
        if mode != "mixed":
            continue
        m, i = runs[(page, p, seed, "mixed")], runs[(page, p, seed, "isolated")]
        ts = [t for t in sorted(m) if m[t]["phase"] == "trough" and t % 800 >= 450 and t in i]
        dA, pr, dRSS = [], [], []
        for t in ts:
            A = lambda r: float(r["arena_req_pactive"]) + float(r["arena_ll_pactive"])  # noqa: E731
            vk = [float(x) for x in m[t]["live_ll_by_class"].split(";")]
            dA.append(A(m[t]) - A(i[t]))
            pr.append(sum(2 * occ(v / 2, 4096 / NREGS[page][s]) - 2 * math.ceil(v / 2 / NREGS[page][s])
                          for v, s in zip(vk, CLASSES)))
            dRSS.append((float(m[t]["rss_kib"]) - float(i[t]["rss_kib"])) * 1024)
        cells[(page, p)].append((mean(dA), mean(pr), mean(dRSS), mean(float(m[t]["live_ll"]) for t in ts)))
    p1, p2 = [], []
    for (page, p), xs in sorted(cells.items()):
        dA, pr = mean(x[0] for x in xs), mean(x[1] for x in xs)
        dRSS, V = mean(x[2] for x in xs), mean(x[3] for x in xs)
        p1.append((page, p, V, dA, pr, abs(dA - pr) <= max(0.08 * pr, 3.0)))
        actB = dA * page
        if actB >= 1024 * 1024:
            p2.append((page, p, dRSS / 1024, actB / 1024, abs(dRSS - actB) <= max(0.10 * actB, 512 * 1024)))
    n_ok = sum(c[-1] for c in p1 + p2)
    L = ["# Round 3 results", "",
         f"Scored by `analyze_round3.py` against `PREDICTIONS-3.md`, committed before the runs. "
         f"**{n_ok} of {len(p1) + len(p2)} cells pass.**", "",
         f"## P1. Occupancy of the active-page difference: {sum(c[-1] for c in p1)} of {len(p1)} pass", "",
         "| page | p | mean V | measured (slabs) | predicted | pass |", "|---|---|---|---|---|---|"]
    for page, p, V, m, pr, ok in p1:
        L.append(f"| {page // 1024} KiB | {p} | {V:.0f} | {m:.1f} | {pr:.1f} | {'yes' if ok else 'NO'} |")
    L += ["", f"## P2. Kernel RSS difference vs active-page difference: {sum(c[-1] for c in p2)} of {len(p2)} pass", "",
          "| page | p | RSS difference (KiB) | active difference (KiB) | pass |", "|---|---|---|---|---|"]
    for page, p, r, a, ok in p2:
        L.append(f"| {page // 1024} KiB | {p} | {r:.0f} | {a:.0f} | {'yes' if ok else 'NO'} |")
    open(os.path.join(RES, "ROUND3.md"), "w").write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
