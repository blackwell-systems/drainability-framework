#!/usr/bin/env python3
"""Score round 2 against PREDICTIONS-2.md (committed before the runs).

Writes results/ROUND2.md. Rules are transcribed from PREDICTIONS-2.md.
"""
import csv
import glob
import math
import os
import re
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "results")
N_PEAK = 16384
WINDOWS = [(400, 600), (1200, 1400)]
NREGS = {
    4096: {64: 64, 128: 32, 256: 16, 512: 8},
    16384: {64: 256, 128: 128, 256: 64, 512: 32},
    65536: {64: 1024, 128: 512, 256: 256, 512: 128},
}
CLASSES = (64, 128, 256, 512)


def occ(v, f):
    return f * (1 - (1 - 1 / f) ** v) if v > 0 else 0.0


def within(m, p, frac, abs_):
    return abs(m - p) <= max(frac * p, abs_)


def load(pattern):
    runs = []
    for path in sorted(glob.glob(pattern)):
        info = {}
        for line in open(path[:-4] + ".log"):
            for k, v in re.findall(r"(\w+)=([^\s]+)", line):
                info.setdefault(k, v)
        runs.append(dict(page=int(info["jemalloc_page"]), mode=info["mode"], p=float(info["p"]),
                         seed=int(info["seed"]), B=int(info.get("burst", "8")),
                         rows=list(csv.DictReader(open(path)))))
    return runs


def mean(xs):
    xs = list(xs)
    return sum(xs) / len(xs)


def in_window(r):
    t = int(r["request"])
    return any(a <= t < b for a, b in WINDOWS)


def score_r1():
    runs = load(os.path.join(RES, "round2", "R1", "*.csv"))
    g = defaultdict(list)
    for r in runs:
        g[(r["page"], r["B"], r["p"])].append(r)
    cells = []
    for (page, B, p), rs in sorted(g.items()):
        C = NREGS[page][256]
        c = 1 + (B - 1) / C
        Vs, Ms, Ps, Us = [], [], [], []
        for r in rs:
            w = [x for x in r["rows"] if in_window(x)]
            V = mean(float(x["live_ll"]) for x in w)
            Vs.append(V)
            Ms.append(mean(float(x["arena_req_pactive"]) for x in w))
            Ps.append(occ(c * V / B, (N_PEAK + V) / C))
            Us.append(occ(c * V / B, N_PEAK / C))
        m, pr, un = mean(Ms), mean(Ps), mean(Us)
        cells.append(dict(page=page, B=B, p=p, V=mean(Vs), measured=m, predicted=pr, uncorrected=un,
                          ok=within(m, pr, 0.10, 2.0), ok_uncorrected=within(m, un, 0.10, 2.0)))
    return cells


def score_r2():
    runs = load(os.path.join(RES, "round2", "R2", "*.csv"))
    pairs = defaultdict(dict)
    for r in runs:
        pairs[(r["page"], r["p"], r["seed"])][r["mode"]] = r
    by_cell = defaultdict(list)
    for (page, p, seed), d in pairs.items():
        m = {int(x["request"]): x for x in d["mixed"]["rows"]}
        i = {int(x["request"]): x for x in d["isolated"]["rows"]}
        trough = [t for t in sorted(m) if m[t]["phase"] == "trough" and t in i]
        dA, pred, dRes, dActB = [], [], [], []
        for t in trough:
            am = float(m[t]["arena_req_pactive"]) + float(m[t]["arena_ll_pactive"])
            ai = float(i[t]["arena_req_pactive"]) + float(i[t]["arena_ll_pactive"])
            vk = [float(x) for x in m[t]["live_ll_by_class"].split(";")]
            pr = sum(2 * occ(v / 2, 4096 / NREGS[page][s]) - 2 * math.ceil(v / 2 / NREGS[page][s])
                     for v, s in zip(vk, CLASSES))
            dA.append(am - ai)
            pred.append(pr)
            if t % 800 >= 450:  # after the pause, which happens 50 requests into each trough
                dRes.append(int(m[t]["resident"]) - int(i[t]["resident"]))
                dActB.append((am - ai) * page)
        by_cell[(page, p)].append((mean(dA), mean(pred), mean(dRes), mean(dActB),
                                   mean(float(m[t]["live_ll"]) for t in trough)))
    cells_a, cells_b = [], []
    for (page, p), xs in sorted(by_cell.items()):
        dA, pr = mean(x[0] for x in xs), mean(x[1] for x in xs)
        V = mean(x[4] for x in xs)
        cells_a.append(dict(page=page, p=p, V=V, measured=dA, predicted=pr, ok=within(dA, pr, 0.10, 8.0)))
        dR, dB = mean(x[2] for x in xs), mean(x[3] for x in xs)
        if dB >= 1024 * 1024:
            cells_b.append(dict(page=page, p=p, measured=dR / 1024, predicted=dB / 1024,
                                ok=abs(dR - dB) <= 0.15 * dB))
    return cells_a, cells_b


def main():
    r1 = score_r1()
    r2a, r2b = score_r2()
    n = len(r1) + len(r2a) + len(r2b)
    ok = sum(c["ok"] for c in r1 + r2a + r2b)
    L = ["# Round 2 results", "",
         f"Scored by `analyze_round2.py` against `PREDICTIONS-2.md`, committed before the runs. "
         f"**{ok} of {n} cells pass.**", "",
         f"## R1. Burst footprint correction on new burst sizes: {sum(c['ok'] for c in r1)} of {len(r1)} pass", "",
         f"(The uncorrected round-1 rule, shown for comparison and not scored, would pass "
         f"{sum(c['ok_uncorrected'] for c in r1)} of {len(r1)}.)", "",
         "| page | B | p | V | measured slabs | predicted (F') | uncorrected (F) | pass |",
         "|---|---|---|---|---|---|---|---|"]
    for c in r1:
        L.append(f"| {c['page'] // 1024} KiB | {c['B']} | {c['p']} | {c['V']:.0f} | {c['measured']:.1f} | "
                 f"{c['predicted']:.1f} | {c['uncorrected']:.1f} | {'yes' if c['ok'] else 'NO'} |")
    L += ["", f"## R2a. All realistic settings, active-page difference: {sum(c['ok'] for c in r2a)} of {len(r2a)} pass", "",
          "| page | p | mean V (trough) | measured difference (slabs) | predicted | pass |", "|---|---|---|---|---|---|"]
    for c in r2a:
        L.append(f"| {c['page'] // 1024} KiB | {c['p']} | {c['V']:.0f} | {c['measured']:.1f} | {c['predicted']:.1f} | "
                 f"{'yes' if c['ok'] else 'NO'} |")
    L += ["", f"## R2b. Resident-memory difference after purging: {sum(c['ok'] for c in r2b)} of {len(r2b)} pass", "",
          "| page | p | resident difference (KiB) | active difference (KiB) | pass |", "|---|---|---|---|---|"]
    for c in r2b:
        L.append(f"| {c['page'] // 1024} KiB | {c['p']} | {c['measured']:.0f} | {c['predicted']:.0f} | "
                 f"{'yes' if c['ok'] else 'NO'} |")
    with open(os.path.join(RES, "ROUND2.md"), "w") as f:
        f.write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
