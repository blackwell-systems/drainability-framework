#!/usr/bin/env python3
"""Score round 2 server traces against PREDICTIONS-2.md (committed before recording). Writes results/SERVERS.md."""
import csv, math, os
from collections import defaultdict

def occ(v, f):
    return f * (1 - (1 - 1 / f) ** v) if v > 0 and f >= 1 else 0.0

def load(prefix):
    summ = list(csv.DictReader(open(prefix + ".summary.csv")))
    bins = defaultdict(list)
    for r in csv.DictReader(open(prefix + ".bins.csv")):
        bins[int(r["event"])].append(r)
    return summ, bins

def per_sample(prefix):
    """For each sample: phase, total slabs, packed, random (per arena, F = running max per arena/class),
    and per-arena per-class (N, C, F) at that sample."""
    summ, bins = load(prefix)
    fmax, out = {}, []
    for s in summ:
        e = int(s["event"])
        rec = dict(event=e, phase=int(s["phase"]), slabs=0, packed=0.0, random=0.0, cls=defaultdict(dict))
        for b in bins.get(e, []):
            key = (b["arena"], int(b["size"]))
            cs, cr, C = int(b["curslabs"]), int(b["curregs"]), int(b["nregs"])
            fmax[key] = max(fmax.get(key, 0), cs)
            rec["slabs"] += cs
            rec["packed"] += math.ceil(cr / C) if cr else 0
            rec["random"] += occ(cr, fmax[key])
            rec["cls"][b["arena"]][int(b["size"])] = (cr, C, fmax[key])
        out.append(rec)
    return out

def trough(rows):
    return [r for r in rows if r["phase"] in (2, 5)]

def mean(xs):
    xs = list(xs); return sum(xs) / len(xs)

def main():
    L = ["# Server trace results (round 2)", "",
         "Scored by `score_servers.py` against `PREDICTIONS-2.md`, committed before the main traces were recorded.", ""]
    cells = []
    for prog in ("redisconn", "nginx"):
        L += [f"## {'Redis with client connections' if prog == 'redisconn' else 'nginx (control)'}", "",
              "| page | trough samples | mixed slabs | packed | random | scatter | oracle slabs | site slabs | savings (site) | P1 | " +
              ("P2 | P4 predicted savings | P4 |" if prog == "redisconn" else "P3 |"),
              "|---|---|---|---|---|---|---|---|---|---|" + ("---|---|---|" if prog == "redisconn" else "---|")]
        for lg in (12, 14, 16):
            d = f"results/{prog}/page{lg}_"
            mx, orc, st = trough(per_sample(d + "mixed")), trough(per_sample(d + "oracle")), trough(per_sample(d + "site"))
            S, P, R = mean(r["slabs"] for r in mx), mean(r["packed"] for r in mx), mean(r["random"] for r in mx)
            O, St = mean(r["slabs"] for r in orc), mean(r["slabs"] for r in st)
            sav = (S - St) / S
            p1 = S <= 1.10 * R
            row = (f"| {2**lg//1024} KiB | {len(mx)} | {S:.1f} | {P:.1f} | {R:.1f} | "
                   f"{(S - P) / (R - P) if R > P else float('nan'):.2f} | {O:.1f} | {St:.1f} | {100*sav:.1f}% | {'yes' if p1 else 'NO'} |")
            cells.append(("P1", prog, lg, p1))
            if prog == "redisconn":
                p2 = sav >= 0.20
                pred_site = []
                for r in st:
                    tot = 0.0
                    for size, (N, C, F) in r["cls"].get("B", {}).items():
                        tot += math.ceil(N / C) if N else 0
                    for size, (N, C, F) in r["cls"].get("A", {}).items():
                        tot += occ(N, F)
                    pred_site.append(tot)
                pred_sav = R - mean(pred_site)
                meas_sav = S - St
                p4 = abs(meas_sav - pred_sav) <= 0.25 * abs(pred_sav)
                row += f" {'yes' if p2 else 'NO'} | {pred_sav:.1f} slabs (measured {meas_sav:.1f}) | {'yes' if p4 else 'NO'} |"
                cells += [("P2", prog, lg, p2), ("P4", prog, lg, p4)]
            else:
                p3 = abs(sav) < 0.10
                row += f" {'yes' if p3 else 'NO'} |"
                cells.append(("P3", prog, lg, p3))
            L.append(row)
        L.append("")
    summary = {}
    for c in cells:
        summary.setdefault(c[0], []).append(c[3])
    L.insert(3, "**" + "; ".join(f"{k}: {sum(v)} of {len(v)} pass" for k, v in sorted(summary.items())) +
             f". Overall {sum(c[3] for c in cells)} of {len(cells)}.**\n")
    open("results/SERVERS.md", "w").write("\n".join(L) + "\n")
    print("\n".join(L))

if __name__ == "__main__":
    main()
