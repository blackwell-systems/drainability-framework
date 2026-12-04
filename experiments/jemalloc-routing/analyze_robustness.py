#!/usr/bin/env python3
"""Score the robustness runs against PREDICTIONS.md, rule by rule.

Reads results/raw (C0) and results/robust/C1..C6, writes results/ROBUSTNESS.md
and results/fig_robustness.png. The rules here are transcribed from
PREDICTIONS.md and must not be changed after the runs.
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
WINDOWS = [(400, 600), (1200, 1400)]
NREGS = {
    4096: {64: 64, 128: 32, 256: 16, 512: 8},
    16384: {64: 256, 128: 128, 256: 64, 512: 32},
    65536: {64: 1024, 128: 512, 256: 256, 512: 128},
}
CLASSES = (64, 128, 256, 512)
BURST = 8


def occ(v, f):
    return f * (1 - (1 - 1 / f) ** v) if v > 0 else 0.0


def within(meas, pred, frac=0.06, abs_=2.0):
    return abs(meas - pred) <= max(frac * pred, abs_)


def parse_log(path):
    info = {}
    for line in open(path):
        for k, v in re.findall(r"(\w+)=([^\s]+)", line):
            info.setdefault(k, v)
    return info


def load(pattern):
    runs = []
    for path in sorted(glob.glob(pattern)):
        info = parse_log(path[:-4] + ".log")
        rows = list(csv.DictReader(open(path)))
        if not rows:
            raise SystemExit(f"empty run: {path}")
        page = int(info["jemalloc_page"])
        runs.append(dict(path=path, page=page, mode=info["mode"], p=float(info["p"]),
                         seed=int(info["seed"]), pos=info.get("ll_pos", "random"), rows=rows))
    return runs


def in_window(row):
    r = int(row["request"])
    return any(a <= r < b for a, b in WINDOWS)


def wmean(rows, key, f=float):
    vals = [f(r[key]) for r in rows if in_window(r)]
    return sum(vals) / len(vals)


def slabs(run, col):
    """Retained slabs from an arena pactive column (slab size equals the page for every class used)."""
    return wmean(run["rows"], col)


def by_class_means(run):
    rows = [r for r in run["rows"] if in_window(r)]
    sums = [0.0] * len(CLASSES)
    for r in rows:
        for i, x in enumerate(r["live_ll_by_class"].split(";")):
            sums[i] += float(x)
    return [s / len(rows) for s in sums]


def group(runs, key=lambda r: (r["page"], r["mode"], r["p"])):
    g = defaultdict(list)
    for r in runs:
        g[key(r)].append(r)
    return g


def cell_rows(runs, measure, predict, check):
    """Average measure/predict over seeds in each cell, then apply check."""
    out = []
    for key, rs in sorted(group(runs).items()):
        if rs[0]["p"] == 0:
            continue
        V = sum(wmean(r["rows"], "live_ll") for r in rs) / len(rs)
        m = sum(measure(r) for r in rs) / len(rs)
        pr = sum(predict(r) for r in rs) / len(rs)
        out.append(dict(page=key[0], mode=key[1], p=key[2], seeds=len(rs), V=V, measured=m,
                        predicted=pr, ok=check(m, pr)))
    return out


def score_C0():
    runs = load(os.path.join(RES, "raw", "*.csv"))
    nr = lambda r: NREGS[r["page"]][256]  # noqa: E731
    F = lambda r: N_PEAK / nr(r)  # noqa: E731
    V = lambda r: wmean(r["rows"], "live_ll")  # noqa: E731
    mixed = cell_rows([r for r in runs if r["mode"] == "mixed"],
                      lambda r: slabs(r, "arena_req_pactive"), lambda r: occ(V(r), F(r)), within)
    iso = cell_rows([r for r in runs if r["mode"] == "isolated"],
                    lambda r: slabs(r, "arena_ll_pactive"), lambda r: math.ceil(V(r) / nr(r)),
                    lambda m, p: abs(m - p) <= 1)
    return mixed + iso


def score_C1():
    runs = load(os.path.join(RES, "robust", "C1", "*.csv"))
    nr = lambda r: NREGS[r["page"]][256]  # noqa: E731
    F = lambda r: N_PEAK / nr(r)  # noqa: E731
    V = lambda r: wmean(r["rows"], "live_ll")  # noqa: E731
    mixed = cell_rows([r for r in runs if r["mode"] == "mixed"],
                      lambda r: slabs(r, "arena_req_pactive"), lambda r: occ(V(r), F(r)),
                      lambda m, p: 0 <= m - p <= 3)
    iso_ll = cell_rows([r for r in runs if r["mode"] == "isolated"],
                       lambda r: slabs(r, "arena_ll_pactive"), lambda r: math.ceil(V(r) / nr(r)),
                       lambda m, p: abs(m - p) <= 1)
    iso_req = cell_rows([r for r in runs if r["mode"] == "isolated"],
                        lambda r: slabs(r, "arena_req_pactive"), lambda r: 3.0,
                        lambda m, p: m <= p)
    for c in iso_req:
        c["mode"] = "isolated (request arena, bound)"
    return mixed + iso_ll + iso_req


def score_C2():
    runs = load(os.path.join(RES, "robust", "C2", "*.csv"))
    out = []
    F = lambda r: N_PEAK / NREGS[r["page"]][256]  # noqa: E731
    mixed = cell_rows([r for r in runs if r["mode"] == "mixed"],
                      lambda r: slabs(r, "arena_req_pactive"),
                      lambda r: occ(wmean(r["rows"], "live_ll"), F(r)), within)
    for c in mixed:
        c["mode"] = "mixed (active slabs)"
    out += mixed
    for page in sorted({r["page"] for r in runs}):
        pairs = defaultdict(dict)
        for r in runs:
            if r["page"] == page:
                pairs[r["seed"]][r["mode"]] = r
        dA, dRes0, dRes1 = [], [], []
        for d in pairs.values():
            m, i = d["mixed"]["rows"], d["isolated"]["rows"]
            mi = {int(x["request"]): x for x in m}
            ii = {int(x["request"]): x for x in i}
            for lo in (400, 1200):
                a = [int(mi[t]["active"]) - int(ii[t]["active"]) for t in range(lo, lo + 200, 50)]
                dA.append(sum(a) / len(a))
                dRes0.append(int(mi[lo]["resident"]) - int(ii[lo]["resident"]))
                after = [int(mi[t]["resident"]) - int(ii[t]["resident"]) for t in range(lo + 50, lo + 200, 50)]
                dRes1.append(sum(after) / len(after))
        A = sum(dA) / len(dA)
        R0 = sum(dRes0) / len(dRes0)
        R1 = sum(dRes1) / len(dRes1)
        out.append(dict(page=page, mode="dRes before pause / dA", p=0.1, seeds=len(pairs), V=float("nan"),
                        measured=R0 / A, predicted=0.25, ok=abs(R0) <= 0.25 * A))
        out.append(dict(page=page, mode="dRes after pause / dA", p=0.1, seeds=len(pairs), V=float("nan"),
                        measured=R1 / A, predicted=1.0, ok=abs(R1 - A) <= 0.15 * A))
    return out


def score_C3():
    runs = load(os.path.join(RES, "robust", "C3", "*.csv"))
    nr = lambda r: NREGS[r["page"]][256]  # noqa: E731
    F = lambda r: N_PEAK / nr(r)  # noqa: E731
    V = lambda r: wmean(r["rows"], "live_ll")  # noqa: E731
    mixed = cell_rows([r for r in runs if r["mode"] == "mixed"],
                      lambda r: slabs(r, "arena_req_pactive"), lambda r: 2 * occ(V(r) / 2, F(r)), within)
    iso = cell_rows([r for r in runs if r["mode"] == "isolated"],
                    lambda r: slabs(r, "arena_ll_pactive"), lambda r: 2 * math.ceil(V(r) / 2 / nr(r)),
                    lambda m, p: abs(m - p) <= 2)
    return mixed + iso


def score_C4():
    runs = load(os.path.join(RES, "robust", "C4", "*.csv"))
    out = []
    nr = lambda r: NREGS[r["page"]][256]  # noqa: E731
    F = lambda r: N_PEAK / nr(r)  # noqa: E731
    V = lambda r: wmean(r["rows"], "live_ll")  # noqa: E731
    meas = lambda r: slabs(r, "arena_req_pactive")  # noqa: E731
    rules = {
        "start": (lambda r: math.ceil(V(r) / nr(r)) + 2, lambda m, p: m <= p),
        "end": (lambda r: min(V(r), math.ceil(N_PEAK / (nr(r) - 1))), within),
        "burst": (lambda r: occ((1 + (BURST - 1) / nr(r)) * V(r) / BURST, F(r)),
                  lambda m, p: within(m, p, 0.10, 2.0)),
    }
    for pos, (pred, check) in rules.items():
        cells = cell_rows([r for r in runs if r["pos"] == pos], meas, pred, check)
        for c in cells:
            c["mode"] = f"mixed, {pos}" + (" (bound)" if pos == "start" else "")
            c["random_pred"] = occ(c["V"], N_PEAK / NREGS[c["page"]][256])
        out += cells
    return out


def score_C5():
    runs = load(os.path.join(RES, "robust", "C5", "*.csv"))

    def pred_mixed(r):
        vk = by_class_means(r)
        return sum(occ(v, 4096 / NREGS[r["page"]][s]) for v, s in zip(vk, CLASSES))

    def pred_iso(r):
        vk = by_class_means(r)
        return sum(math.ceil(v / NREGS[r["page"]][s]) for v, s in zip(vk, CLASSES))

    mixed = cell_rows([r for r in runs if r["mode"] == "mixed"],
                      lambda r: slabs(r, "arena_req_pactive"), pred_mixed, within)
    iso = cell_rows([r for r in runs if r["mode"] == "isolated"],
                    lambda r: slabs(r, "arena_ll_pactive"), pred_iso, lambda m, p: abs(m - p) <= 4)
    return mixed + iso


def score_C6():
    runs = load(os.path.join(RES, "robust", "C6", "*.csv"))
    F = lambda r: N_PEAK / NREGS[r["page"]][256]  # noqa: E731

    def trough(r):
        return [x for x in r["rows"] if x["phase"] == "trough"]

    meas = lambda r: sum(float(x["arena_req_pactive"]) for x in trough(r)) / len(trough(r))  # noqa: E731
    pred = lambda r: sum(occ(float(x["live_ll"]), F(r)) for x in trough(r)) / len(trough(r))  # noqa: E731
    cells = cell_rows(runs, meas, pred, lambda m, p: within(m, p, 0.10, 2.0))
    for c in cells:
        c["mode"] = "mixed, exp lifetimes (all trough samples)"
    return cells


def fmt(x, nd=1):
    if isinstance(x, float) and math.isnan(x):
        return ""
    return f"{x:.{nd}f}" if isinstance(x, float) else str(x)


def main():
    conds = [
        ("C0", "Baseline (current binary, 5 seeds)", score_C0),
        ("C1", "Thread cache on", score_C1),
        ("C2", "Default purging with background thread", score_C2),
        ("C3", "Two threads", score_C3),
        ("C4", "Placement of long-lived objects", score_C4),
        ("C5", "Four size classes", score_C5),
        ("C6", "Exponential lifetimes", score_C6),
    ]
    lines = ["# Robustness results", "",
             "Scored by `analyze_robustness.py` against the rules in `PREDICTIONS.md`. Retained slabs are "
             "means over the trough window and over seeds; V is the mean live long-lived count.", ""]
    all_cells = {}
    total = passed = 0
    for cid, title, fn in conds:
        cells = fn()
        all_cells[cid] = cells
        n_ok = sum(c["ok"] for c in cells)
        total += len(cells)
        passed += n_ok
        lines += [f"## {cid}. {title}: {n_ok} of {len(cells)} cells pass", "",
                  "| page | routing / quantity | p | V | measured | predicted | pass |",
                  "|---|---|---|---|---|---|---|"]
        for c in cells:
            nd = 2 if cid == "C2" and "dRes" in c["mode"] else 1
            lines.append(f"| {c['page'] // 1024} KiB | {c['mode']} | {c['p']} | {fmt(c['V'])} | "
                         f"{fmt(c['measured'], nd)} | {fmt(c['predicted'], nd)} | {'yes' if c['ok'] else 'NO'} |")
        lines.append("")
    lines.insert(4, f"**Overall: {passed} of {total} cells pass.**\n")
    with open(os.path.join(RES, "ROBUSTNESS.md"), "w") as f:
        f.write("\n".join(lines) + "\n")
    print(f"{passed}/{total} cells pass")
    for cid, cells in all_cells.items():
        bad = [c for c in cells if not c["ok"]]
        print(cid, f"{len(cells) - len(bad)}/{len(cells)}")
        for c in bad:
            print("   FAIL", c["page"], c["mode"], c["p"], "V", fmt(c["V"]), "meas", fmt(c["measured"], 2),
                  "pred", fmt(c["predicted"], 2))

    # Predicted vs measured, small multiples (slab-count conditions only).
    panels = [c for c in ("C0", "C1", "C3", "C4", "C5", "C6")]
    fig, axes = plt.subplots(2, 3, figsize=(10, 6.4))
    for ax, cid in zip(axes.flat, panels):
        cells = [c for c in all_cells[cid] if "bound" not in c["mode"]]
        xs = [c["predicted"] for c in cells]
        ys = [c["measured"] for c in cells]
        hi = max(xs + ys) * 1.1
        ax.plot([0.5, hi], [0.5, hi], "-", color="#999999", linewidth=1)
        ok = [c for c in cells if c["ok"]]
        bad = [c for c in cells if not c["ok"]]
        ax.plot([c["predicted"] for c in ok], [c["measured"] for c in ok], "o", color="#257de0",
                markersize=5, markeredgecolor="white", markeredgewidth=0.8, label="pass")
        if bad:
            ax.plot([c["predicted"] for c in bad], [c["measured"] for c in bad], "x", color="#191919",
                    markersize=6, label="fail")
        ax.set_xscale("log")
        ax.set_yscale("log")
        title = dict(conds_title(conds))[cid]
        ax.set_title(f"{cid}: {title}", fontsize=8.5, color="#191919")
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
        ax.tick_params(labelsize=7, colors="#666666")
        ax.grid(True, color="#e6e6e6", linewidth=0.6)
        ax.set_xlabel("predicted retained slabs", fontsize=7.5, color="#666666")
        ax.set_ylabel("measured", fontsize=7.5, color="#666666")
        ax.legend(fontsize=7, frameon=False, loc="upper left")
    fig.tight_layout()
    fig.savefig(os.path.join(RES, "fig_robustness.png"), dpi=200)


def conds_title(conds):
    return [(c[0], c[1]) for c in conds]


if __name__ == "__main__":
    main()
