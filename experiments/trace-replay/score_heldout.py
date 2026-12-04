#!/usr/bin/env python3
"""Score the held-out traces against PREDICTIONS.md (committed before tracing). Writes results/HELDOUT.md."""
import os
from analyze_trace import analyze

def summarize(d):
    rows = []
    for lg in (12, 14, 16):
        res = {m: analyze(os.path.join(d, f"page{lg}_{m}"), 0.5) for m in ("mixed", "oracle", "site")}
        tr = [i for i, r in enumerate(res["mixed"]) if r["trough"]]
        if not tr:
            rows.append(dict(page=2 ** lg // 1024, n=0))
            continue
        m = lambda mode, k: sum(res[mode][i][k] for i in tr) / len(tr)  # noqa: E731
        S, P, R = m("mixed", "slabs"), m("mixed", "packed"), m("mixed", "random")
        rows.append(dict(page=2 ** lg // 1024, n=len(tr), samples=len(res["mixed"]), S=S, P=P, R=R,
                         scatter=(S - P) / (R - P) if R > P else float("nan"),
                         O=m("oracle", "slabs"), St=m("site", "slabs"),
                         h1=abs(S - R) <= 0.25 * R, h2=S <= 1.10 * R))
    return rows

def table(name, rows, scored=True):
    L = [f"### {name}", "",
         "| page | trough samples (of total) | mixed slabs | packed | random occ | scatter index | oracle slabs | site slabs |" +
         (" H1 | H2 |" if scored else ""),
         "|---|---|---|---|---|---|---|---|" + ("---|---|" if scored else "")]
    for r in rows:
        if r["n"] == 0:
            L.append(f"| {r['page']} KiB | 0 | not scorable | | | | | |" + (" n/a | n/a |" if scored else ""))
            continue
        L.append(f"| {r['page']} KiB | {r['n']} ({r['samples']}) | {r['S']:.1f} | {r['P']:.1f} | {r['R']:.1f} | "
                 f"{r['scatter']:.2f} | {r['O']:.1f} | {r['St']:.1f} |" +
                 (f" {'yes' if r['h1'] else 'NO'} | {'yes' if r['h2'] else 'NO'} |" if scored else ""))
    return L + [""]

def main():
    sq, gc, sqf = summarize("results/sqlite"), summarize("results/gcc"), summarize("results/sqlite_fine")
    cells = [r for r in sq + gc if r["n"]]
    n1, n2 = sum(r["h1"] for r in cells), sum(r["h2"] for r in cells)
    L = ["# Held-out trace results", "",
         "Scored by `score_heldout.py` against `PREDICTIONS.md`, committed before these programs were traced.", "",
         f"**H1 (within ±25% of random occupancy): {n1} of {len(cells)} scorable cells pass. "
         f"H2 (at most 1.10 x random): {n2} of {len(cells)} pass.** "
         f"{6 - len(cells)} of 6 cells had no trough samples and are not scorable.", "",
         "## As pre-registered (samples every 200,000 events)", ""]
    L += table("SQLite speedtest1", sq) + table("GCC (cc1) compiling sqlite3.c", gc)
    L += ["## Declared deviation: SQLite with samples every 2,000 events", "",
          "The SQLite trace has about 217,000 events, so the pre-registered sampling gives only two samples. "
          "This finer-sampled run is reported separately and not counted above.", ""]
    L += table("SQLite speedtest1, fine sampling", sqf)
    open("results/HELDOUT.md", "w").write("\n".join(L) + "\n")
    print("\n".join(L))

if __name__ == "__main__":
    main()
