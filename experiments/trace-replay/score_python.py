#!/usr/bin/env python3
"""Score round 3 (Python) against PREDICTIONS-3.md (committed before the main trace). Writes results/PYTHON.md."""
import csv, math
from collections import defaultdict
from score_servers import per_sample, occ, mean

def record_classes(site_prefix):
    """Same rule as gate.py: classes covering 80% of long-lived objects allocated during peak 1."""
    phase = {int(r["event"]): int(r["phase"]) for r in csv.DictReader(open(site_prefix + ".summary.csv"))}
    first = {}
    for e in sorted(phase):
        first.setdefault(phase[e], e)
    B0, B1 = defaultdict(int), defaultdict(int)
    for r in csv.DictReader(open(site_prefix + ".bins.csv")):
        if r["arena"] != "B":
            continue
        e, k = int(r["event"]), int(r["size"])
        if e == first[1]: B0[k] = int(r["curregs"])
        if e == first[2]: B1[k] = int(r["curregs"])
    rec = {k: max(0, B1[k] - B0[k]) for k in set(B0) | set(B1)}
    tot, acc, top = sum(rec.values()), 0, []
    for k, v in sorted(rec.items(), key=lambda kv: -kv[1]):
        if acc >= 0.8 * tot: break
        top.append(k); acc += v
    return set(top)

def class_slabs(prefix, classes):
    """Mean trough slabs in the given size classes (both arenas)."""
    phase = {int(r["event"]): int(r["phase"]) for r in csv.DictReader(open(prefix + ".summary.csv"))}
    tot = defaultdict(int)
    for r in csv.DictReader(open(prefix + ".bins.csv")):
        e = int(r["event"])
        if phase.get(e) in (2, 5) and int(r["size"]) in classes:
            tot[e] += int(r["curslabs"])
    evs = [e for e, p in phase.items() if p in (2, 5)]
    return mean(tot.get(e, 0) for e in evs)

def trough(rows):
    return [r for r in rows if r["phase"] in (2, 5)]

def main():
    L = ["# Round 3 results: Python parse-big-keep-small", "",
         "Scored by `score_python.py` against `PREDICTIONS-3.md`, committed before the main trace was recorded.", ""]
    rows, cells = [], []
    for lg in (12, 14, 16):
        d = f"results/python/page{lg}_"
        mx, orc, st = trough(per_sample(d + "mixed")), trough(per_sample(d + "oracle")), trough(per_sample(d + "site"))
        S, P, R = mean(r["slabs"] for r in mx), mean(r["packed"] for r in mx), mean(r["random"] for r in mx)
        O, St = mean(r["slabs"] for r in orc), mean(r["slabs"] for r in st)
        rc = record_classes(d + "site")
        cm, cs = class_slabs(d + "mixed", rc), class_slabs(d + "site", rc)
        pred_site = []
        for r in st:
            tot = sum(math.ceil(N / C) if N else 0 for N, C, F in r["cls"].get("B", {}).values())
            tot += sum(occ(N, F) for N, C, F in r["cls"].get("A", {}).values())
            pred_site.append(tot)
        pred_sav, meas_sav = R - mean(pred_site), S - St
        p1 = S <= 1.10 * R
        p2 = cm > 0 and (cm - cs) / cm >= 0.50
        p3 = (S - St) / S >= 0.10
        p4 = abs(meas_sav - pred_sav) <= 0.25 * abs(pred_sav)
        cells += [("P1", p1), ("P2", p2), ("P3", p3), ("P4", p4)]
        rows.append(f"| {2**lg//1024} KiB | {len(mx)} | {S:.1f} | {P:.1f} | {R:.1f} | "
                    f"{(S-P)/(R-P) if R > P else float('nan'):.2f} | {O:.1f} | {St:.1f} | "
                    f"{sorted(rc)} | {cm:.1f} -> {cs:.1f} ({100*(cm-cs)/cm if cm else 0:.0f}%) | {100*(S-St)/S:.1f}% | "
                    f"{pred_sav:.1f} / {meas_sav:.1f} | {'yes' if p1 else 'NO'} | {'yes' if p2 else 'NO'} | "
                    f"{'yes' if p3 else 'NO'} | {'yes' if p4 else 'NO'} |")
    summ = defaultdict(list)
    for k, v in cells: summ[k].append(v)
    L.append("**" + "; ".join(f"{k}: {sum(v)} of {len(v)} pass" for k, v in sorted(summ.items())) +
             f". Overall {sum(v for _, v in cells)} of {len(cells)}.**")
    L += ["", "| page | trough samples | mixed slabs | packed | random | scatter | oracle slabs | site slabs | record classes | record-class slabs, mixed -> site | total savings (site) | P4 predicted / measured savings | P1 | P2 | P3 | P4 |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"] + rows
    open("results/PYTHON.md", "w").write("\n".join(L) + "\n")
    print("\n".join(L))

if __name__ == "__main__":
    main()
