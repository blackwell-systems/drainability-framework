#!/usr/bin/env python3
"""Summarize results/raw/*.csv from run_matrix.sh and draw the figures.

For each run, the "trough window" is the set of samples taken during a trough
phase before any long-lived object from the preceding peak has expired
(requests 400-599 and 1200-1399 with L=600, phase=400). In that window the
short-lived objects have all been freed, so the memory the workload arena
still holds is retained by long-lived objects.

Outputs results/summary.csv and three figures in results/.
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
RAW = os.path.join(HERE, "results", "raw")
OUT = os.path.join(HERE, "results")

PEAK_OBJS = 16384
PHASE = 400
L = 600
WINDOWS = [(400, 600), (1200, 1400)]

# Reference categorical palette (dataviz skill, light mode), fixed order.
PAGE_COLOR = {4096: "#257de0", 16384: "#f47230", 65536: "#00b894"}
TEXT = "#191919"
TEXT2 = "#666666"
GRID = "#e6e6e6"


def page_label(b):
    return f"{b // 1024} KiB pages"


def parse_log(path):
    info = {}
    with open(path) as f:
        for line in f:
            for k, v in re.findall(r"(\w+)=([^\s]+)", line):
                info[k] = v
    return info


def load_runs():
    runs = []
    for path in sorted(glob.glob(os.path.join(RAW, "*.csv"))):
        info = parse_log(path[:-4] + ".log")
        rows = list(csv.DictReader(open(path)))
        page = int(info["jemalloc_page"])
        nregs = int(info["nregs"])
        slab = int(info["slab_size"])
        mode = info["mode"]
        win = [r for r in rows if any(a <= int(r["request"]) < b for a, b in WINDOWS)]
        col = "arena_req_pactive" if mode == "mixed" else "arena_ll_pactive"
        V = sum(int(r["live_ll"]) for r in win) / len(win)
        live_b = sum(int(r["live_ll_bytes"]) for r in win) / len(win)
        ret_b = sum(int(r[col]) * page for r in win) / len(win)
        req_b = sum(int(r["arena_req_pactive"]) * page for r in win) / len(win)
        runs.append(dict(page=page, mode=mode, p=float(info["p"]), seed=int(info["seed"]),
                         nregs=nregs, slab=slab, F=PEAK_OBJS / nregs, V=V, live_b=live_b,
                         ret_b=ret_b, ret_slabs=ret_b / slab, req_b=req_b, rows=rows))
    return runs


def summarize(runs):
    groups = defaultdict(list)
    for r in runs:
        groups[(r["page"], r["mode"], r["p"])].append(r)
    out = []
    for (page, mode, p), rs in sorted(groups.items()):
        n = len(rs)
        mean = lambda k: sum(r[k] for r in rs) / n  # noqa: E731
        V, F, nregs = mean("V"), rs[0]["F"], rs[0]["nregs"]
        if mode == "mixed":
            pred = F * (1 - (1 - 1 / F) ** V)  # exact occupancy
        else:
            pred = math.ceil(V / nregs) if V > 0 else 0
        live = mean("live_b")
        out.append(dict(
            page=page, mode=mode, p=p, seeds=n, slab_size=rs[0]["slab"], nregs=nregs, F=F,
            V=round(V, 1), live_kib=round(live / 1024, 1),
            retained_kib=round(mean("ret_b") / 1024, 1),
            retained_kib_min=round(min(r["ret_b"] for r in rs) / 1024, 1),
            retained_kib_max=round(max(r["ret_b"] for r in rs) / 1024, 1),
            retained_slabs=round(mean("ret_slabs"), 1), predicted_slabs=round(pred, 1),
            amplification=round(mean("ret_b") / live, 1) if live else "",
        ))
    with open(os.path.join(OUT, "summary.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0].keys()))
        w.writeheader()
        w.writerows(out)
    return out


def style(ax):
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(TEXT2)
    ax.tick_params(colors=TEXT2, labelsize=8)
    ax.grid(True, color=GRID, linewidth=0.6)
    ax.set_axisbelow(True)


def fig_timeseries(runs):
    sel = [r for r in runs if r["p"] == 0.1 and r["seed"] == 1 and r["page"] in (4096, 65536)]
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.2))
    for ax, page in zip(axes, (4096, 65536)):
        for lo in range(PHASE, 1601, 2 * PHASE):
            ax.axvspan(lo, lo + PHASE, color="#f3f3f3", zorder=0, linewidth=0)
        for mode, ls in (("mixed", "-"), ("isolated", "--")):
            r = next(x for x in sel if x["page"] == page and x["mode"] == mode)
            col = "arena_req_pactive" if mode == "mixed" else "arena_ll_pactive"
            xs = [int(row["request"]) for row in r["rows"]]
            ys = [int(row[col]) * page / 1024 for row in r["rows"]]
            ax.plot(xs, ys, ls, color=PAGE_COLOR[page], linewidth=2, label=mode)
            k = 4 if mode == "mixed" else 20
            ax.annotate(mode, (xs[k], ys[k]), xytext=(6, -2 if mode == "mixed" else 5),
                        textcoords="offset points", fontsize=8, color=TEXT)
        live = [int(row["live_ll_bytes"]) / 1024 for row in r["rows"]]
        ax.plot(xs, live, ":", color=TEXT2, linewidth=1.2, label="live long-lived data")
        style(ax)
        ax.set_title(page_label(page), fontsize=9, color=TEXT)
        ax.set_xlabel("request", fontsize=8, color=TEXT2)
        ax.set_ylabel("memory held between requests (KiB)", fontsize=8, color=TEXT2)
        from matplotlib.patches import Patch
        h, lab = ax.get_legend_handles_labels()
        h.append(Patch(color="#f3f3f3", label="trough phase"))
        from matplotlib.lines import Line2D
        handles = [Line2D([], [], color=TEXT2, linewidth=2, label="mixed routing"),
                   Line2D([], [], color=TEXT2, linewidth=2, linestyle="--", label="isolated routing"),
                   h[2], h[3]]
    fig.suptitle("Memory retained by long-lived objects, p = 0.1 (seed 1)", fontsize=10, color=TEXT)
    fig.legend(handles=handles, fontsize=7.5, frameon=False, loc="lower center", ncol=4)
    fig.tight_layout(rect=(0, 0.07, 1, 1))
    fig.savefig(os.path.join(OUT, "fig_timeseries.png"), dpi=200)
    plt.close(fig)


def fig_collapse(summary):
    fig, ax = plt.subplots(figsize=(5.2, 3.6))
    xs = [10 ** (i / 50) for i in range(-150, 101)]
    ax.plot(xs, [1 - math.exp(-x) for x in xs], "-", color=TEXT2, linewidth=1.2,
            label=r"prediction $1-e^{-V/F}$ (large-$F$ limit)", zorder=1)
    ax.plot([x for x in xs if x <= 1.2], [x for x in xs if x <= 1.2], ":", color=TEXT2,
            linewidth=1, label="Theorem 3 upper bound ($V/F$)", zorder=1)
    for page in (4096, 16384, 65536):
        pts = [s for s in summary if s["page"] == page and s["mode"] == "mixed" and s["V"] > 0]
        ax.plot([s["V"] / s["F"] for s in pts], [s["retained_slabs"] / s["F"] for s in pts], "o",
                markersize=6, color=PAGE_COLOR[page], markeredgecolor="white", markeredgewidth=1,
                label=f"{page_label(page)} (F = {int(pts[0]['F'])})", zorder=2)
    ax.set_xscale("log")
    style(ax)
    ax.set_xlabel("live long-lived objects / slabs in peak footprint  (V/F)", fontsize=8, color=TEXT2)
    ax.set_ylabel("retained slabs / F", fontsize=8, color=TEXT2)
    ax.set_title("Mixed routing: retained slabs, all page sizes", fontsize=9, color=TEXT)
    ax.legend(fontsize=7, frameon=False, loc="upper left")
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "fig_collapse.png"), dpi=200)
    plt.close(fig)


def fig_amplification(summary):
    fig, ax = plt.subplots(figsize=(5.2, 4.2))
    for page in (4096, 16384, 65536):
        for mode, ls, mk in (("mixed", "-", "o"), ("isolated", "--", "s")):
            pts = [s for s in summary if s["page"] == page and s["mode"] == mode and s["V"] > 0]
            ax.plot([s["V"] for s in pts], [s["amplification"] for s in pts], ls, marker=mk,
                    markersize=5, linewidth=1.6 if mode == "mixed" else 1.2, color=PAGE_COLOR[page],
                    markeredgecolor="white", markeredgewidth=0.8,
                    label=f"{page_label(page)}, {mode}")
    ax.set_xscale("log")
    ax.set_yscale("log")
    style(ax)
    ax.set_xlabel("live long-lived objects (V)", fontsize=8, color=TEXT2)
    ax.set_ylabel("retained memory / live long-lived bytes", fontsize=8, color=TEXT2)
    ax.set_title("Amplification by routing and page size (256-byte objects)", fontsize=9, color=TEXT)
    ax.legend(fontsize=6.5, frameon=False, ncol=2, loc="upper center", bbox_to_anchor=(0.5, -0.17))
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "fig_amplification.png"), dpi=200)
    plt.close(fig)


def main():
    runs = load_runs()
    summary = summarize(runs)
    fig_timeseries(runs)
    fig_collapse(summary)
    fig_amplification(summary)
    print(f"{len(runs)} runs; wrote results/summary.csv and figures")
    for s in summary:
        if s["mode"] == "mixed" or s["p"] in (0.1, 1.0):
            print(s["page"], s["mode"], s["p"], "V", s["V"], "slabs", s["retained_slabs"],
                  "pred", s["predicted_slabs"], "amp", s["amplification"],
                  "range_kib", s["retained_kib_min"], s["retained_kib_max"])


if __name__ == "__main__":
    main()
