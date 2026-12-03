#!/usr/bin/env python3
"""Score the mimalloc runs against PREDICTIONS.md and draw the figure.

Writes results/RESULTS.md, results/summary.csv and results/fig_mimalloc.png.
The rules are transcribed from PREDICTIONS.md and must not change after the runs.
"""
import csv
import glob
import math
import os
import re
from collections import defaultdict

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "results")
N_PEAK = 16384
PAGE_KIB = 64
WINDOWS = [(400, 600), (1200, 1400)]


def occ(v, f):
    return f * (1 - (1 - 1 / f) ** v) if v > 0 else 0.0


def within(m, p, frac=0.06, abs_=2.0):
    return abs(m - p) <= max(frac * p, abs_)


def load():
    runs = []
    for path in sorted(glob.glob(os.path.join(RES, "raw", "*.csv"))):
        info = {}
        for line in open(path[:-4] + ".log"):
            for k, v in re.findall(r"(\w+)=([^\s]+)", line):
                info.setdefault(k, v)
        rows = list(csv.DictReader(open(path)))
        kind = os.path.basename(path).split("_")[0]
        runs.append(dict(kind=kind, mode=info["mode"], p=float(info["p"]), seed=int(info["seed"]), rows=rows))
    return runs


def win(rows):
    return [r for r in rows if any(a <= int(r["request"]) < b for a, b in WINDOWS)]


def mean(xs):
    xs = list(xs)
    return sum(xs) / len(xs)


def per_run(r):
    w = win(r["rows"])
    b = max(int(x["cap_max"]) for x in r["rows"]) or 256
    return dict(V=mean(float(x["live_ll"]) for x in w), req=mean(float(x["req_pages"]) for x in w),
                ll=mean(float(x["ll_pages"]) for x in w), rss=mean(float(x["rss_kib"]) for x in w), b=b,
                live_b=mean(float(x["live_ll_bytes"]) for x in w))


def main():
    runs = load()
    g = defaultdict(list)
    for r in runs:
        g[(r["kind"], r["mode"], r["p"])].append(r)

    cells, summary = [], []
    rss_pairs = defaultdict(dict)
    for (kind, mode, p), rs in sorted(g.items()):
        st = [per_run(r) for r in rs]
        V = mean(s["V"] for s in st)
        b = max(s["b"] for s in st)
        F = N_PEAK / b
        R_req, R_ll = mean(s["req"] for s in st), mean(s["ll"] for s in st)
        live_b = mean(s["live_b"] for s in st)
        row = dict(kind=kind, mode=mode, p=p, seeds=len(rs), b=b, V=round(V, 1),
                   req_pages=round(R_req, 1), ll_pages=round(R_ll, 1), rss_kib=round(mean(s["rss"] for s in st)))
        if kind == "random":
            for r, s in zip(rs, st):
                rss_pairs[(p, r["seed"])][mode] = s
        if p == 0:
            summary.append(row)
            continue
        if kind == "random" and mode == "mixed":
            pred = occ(V, F)
            row.update(predicted=round(pred, 1), amplification=round(R_req * PAGE_KIB * 1024 / live_b, 1))
            cells.append(("M1", f"mixed, p={p}", V, R_req, pred, within(R_req, pred)))
        elif kind == "random" and mode == "isolated":
            pred = math.ceil(V / b)
            row.update(predicted=pred, amplification=round(R_ll * PAGE_KIB * 1024 / live_b, 1))
            cells.append(("M2", f"isolated long-lived heap, p={p}", V, R_ll, pred, abs(R_ll - pred) <= 1))
            cells.append(("M2", f"isolated request heap (bound), p={p}", V, R_req, 1, R_req <= 1))
        elif kind == "exp":
            pr = []
            ms = []
            for r in rs:
                tr = [x for x in r["rows"] if x["phase"] == "trough"]
                ms.append(mean(float(x["req_pages"]) for x in tr))
                pr.append(mean(occ(float(x["live_ll"]), F) for x in tr))
            m, pred = mean(ms), mean(pr)
            row.update(predicted=round(pred, 1))
            cells.append(("M4", f"exp lifetimes, p={p}", V, m, pred, within(m, pred, 0.10, 2.0)))
        else:
            row.update(random_prediction=round(occ(V, F), 1))
        summary.append(row)

    # M3: resident memory difference, per p averaged over seeds
    byp = defaultdict(list)
    for (p, s), d in rss_pairs.items():
        if p > 0 and "mixed" in d and "isolated" in d:
            byp[p].append(((d["mixed"]["rss"] - d["isolated"]["rss"]),
                           (d["mixed"]["req"] - d["isolated"]["ll"] - d["isolated"]["req"]) * PAGE_KIB))
    for p in sorted(byp):
        meas = mean(x[0] for x in byp[p])
        pred = mean(x[1] for x in byp[p])
        if pred >= 1024:
            cells.append(("M3", f"RSS difference KiB, p={p}", float("nan"), meas, pred,
                          abs(meas - pred) <= 0.25 * pred))

    keys = sorted({k for s in summary for k in s})
    order = ["kind", "mode", "p", "seeds", "b", "V", "req_pages", "ll_pages", "predicted", "random_prediction",
             "amplification", "rss_kib"]
    keys = [k for k in order if k in keys]
    with open(os.path.join(RES, "summary.csv"), "w", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=keys)
        wr.writeheader()
        wr.writerows(summary)

    n_ok = sum(c[5] for c in cells)
    out = ["# mimalloc results", "",
           f"Scored by `analyze.py` against `PREDICTIONS.md` (committed before the runs). "
           f"**{n_ok} of {len(cells)} cells pass.**", "",
           "| prediction | cell | V | measured | predicted | pass |", "|---|---|---|---|---|---|"]
    for cid, label, V, m, pred, ok in cells:
        vs = "" if isinstance(V, float) and math.isnan(V) else f"{V:.1f}"
        out.append(f"| {cid} | {label} | {vs} | {m:.1f} | {pred:.1f} | {'yes' if ok else 'NO'} |")
    out += ["", "## Exploratory: placement (no prediction)", "",
            "| placement | p | V | retained pages | random-placement prediction |", "|---|---|---|---|---|"]
    for s in summary:
        if s["kind"] in ("start", "end"):
            out.append(f"| {s['kind']} | {s['p']} | {s['V']} | {s['req_pages']} | {s['random_prediction']} |")
    with open(os.path.join(RES, "RESULTS.md"), "w") as f:
        f.write("\n".join(out) + "\n")
    print(f"{n_ok}/{len(cells)} pass")
    for c in cells:
        print(("ok  " if c[5] else "FAIL"), c[0], c[1], "V", c[2], "meas", round(c[3], 1), "pred", round(c[4], 1))
    for s in summary:
        if s["kind"] in ("start", "end"):
            print("explore", s["kind"], s["p"], "V", s["V"], "R", s["req_pages"], "random", s["random_prediction"])

    # Figure: retained pages vs V.
    TEXT, TEXT2 = "#191919", "#666666"
    fig, ax = plt.subplots(figsize=(5.6, 3.8))
    F = N_PEAK / max(s["b"] for s in summary)
    xs = [1.5 * 1.05 ** i for i in range(0, 120)]
    ax.plot(xs, [occ(x, F) for x in xs], "-", color="#999999", linewidth=1.2,
            label="prediction occ(V, F)", zorder=1)
    series = [("random", "mixed", "req_pages", "#257de0", "o", "mixed, random placement"),
              ("random", "isolated", "ll_pages", "#f47230", "s", "isolated"),
              ("start", "mixed", "req_pages", "#00b894", "^", "mixed, allocated first"),
              ("end", "mixed", "req_pages", "#6a4ce2", "v", "mixed, allocated last")]
    for kind, mode, col, color, mk, lab in series:
        pts = sorted([s for s in summary if s["kind"] == kind and s["mode"] == mode and s["p"] > 0],
                     key=lambda s: s["V"])
        ax.plot([s["V"] for s in pts], [s[col] for s in pts], "-", marker=mk, color=color, linewidth=1.4,
                markersize=6, markeredgecolor="white", markeredgewidth=0.8, label=lab, zorder=2)
    ax.set_xscale("log")
    ax.set_yscale("log")
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    ax.tick_params(labelsize=8, colors=TEXT2)
    ax.grid(True, color="#e6e6e6", linewidth=0.6)
    ax.set_xlabel("live long-lived objects (V)", fontsize=8, color=TEXT2)
    ax.set_ylabel("64 KiB pages holding live blocks", fontsize=8, color=TEXT2)
    ax.set_title("mimalloc 2.1.2: retained pages in the trough", fontsize=9, color=TEXT)
    ax.legend(fontsize=7, frameon=False, loc="upper left")
    fig.tight_layout()
    fig.savefig(os.path.join(RES, "fig_mimalloc.png"), dpi=200)


if __name__ == "__main__":
    main()
