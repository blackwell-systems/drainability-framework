#!/usr/bin/env python3
"""Predicted retained slabs for the Linux SLUB experiment (written before the runs).

For V survivors among N test objects packed c to a slab (F = N / c slabs):
  random: Yao (1977), exact for survivors drawn without replacement:
            F * (1 - prod_{i<V} (N - c - i) / (N - i))
          Cardenas (1975), the estimate used in the paper: F * (1 - (1 - 1/F)^V)
  packed: ceil(V / c)          (the lower bound of Theorem 1)
  stride: V                    (one survivor per slab: the upper bound, min(V, F))
"""
import math

N = 105000
CACHES = {"dentry": 21, "shmem_inode_cache": 20}   # objects per slab, read from sysfs


def yao(N, c, V):
    F = N / c
    log_p = sum(math.log((N - c - i) / (N - i)) for i in range(V))
    return F * (1 - math.exp(log_p))


def cardenas(N, c, V):
    F = N / c
    return F * (1 - (1 - 1 / F) ** V)


GRID = [("random", v) for v in (250, 1000, 2500, 5000, 10000, 21000)] + \
       [("packed", v) for v in (1000, 5000)] + [("stride", v) for v in (1000, 5000)]


def predicted(pattern, V, c):
    if pattern == "random":
        return yao(N, c, V)
    if pattern == "packed":
        return math.ceil(V / c)
    return V


if __name__ == "__main__":
    print("| pattern | V | dentry: predicted (Cardenas) | inode: predicted (Cardenas) | amplification, dentry/inode |")
    print("|---|---:|---:|---:|---:|")
    for p, v in GRID:
        cells = []
        amp = []
        for name, c in CACHES.items():
            pr = predicted(p, v, c)
            cells.append(f"{pr:.0f}" + (f" ({cardenas(N, c, v):.0f})" if p == "random" else ""))
            amp.append(f"{pr * c / v:.1f}")
        print(f"| {p} | {v} | {cells[0]} | {cells[1]} | {' / '.join(amp)} |")
