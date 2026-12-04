# Trace-replay predictions, round 3: a workload with a large short-lived footprint

Committed before the main trace was recorded. Round 2's server workloads
lacked the short-lived footprint routing needs, so round 3 requires a pilot to
pass a gate (`gate.py`) first. The gate reads only footprint and call-site
figures, never routing outcomes.

## Pilots (exploratory)

- Python "parse big, keep small", 10 batches of 100 documents per peak:
  failed G1 (short-lived footprint about 5x the long-lived records' packed size,
  against the required 10x).
- Redis with SUNION over large sets plus SETs of new keys: failed G1 and G2.
  The temporary union cannot be much larger than the long-lived sets it reads,
  which share its size class; the call-site rule caught 44% of long-lived
  allocations. Dropped.
- Python, 2 batches of 500: failed both, because a lifetime threshold measured
  in events (5% of the trace) classified the batches' temporaries, which live
  about 3.5 M events, as long-lived. Long-lived is therefore now defined by
  phase: still alive at the next phase marker (`class=phase`).
- **Python, 1 batch of 500 documents per peak, class=phase: passed.** The 893
  long-lived records allocated in peak 1 need 14 slabs packed (64-byte class);
  the short-lived footprint in that class reached 3,797 slabs. The call-site
  rule catches 85.8% of long-lived allocations and misroutes 0.04% of
  short-lived ones.

## Workload (fixed)

`workload_python.sh PREFIX 1 500`: `parse_keep.py` with `PYTHONMALLOC=malloc`,
two cycles of peak (one batch: parse 500 JSON documents, keep all alive, and
after parsing each one create a summary record kept in a long-lived index),
trough (light work; index alive) and after (index dropped). Markers: 1 peak,
2 trough, 3 after, 4 peak, 5 trough, 6 after.

## Replay and definitions

jemalloc 5.3.0 at 4, 16 and 64 KiB pages; thread cache bypassed; immediate
purging; `class=phase` for the oracle and per-site routings; about 200 samples
plus a sample at every marker. Trough samples: phases 2 and 5. Slabs: total
small-bin slabs over both arenas. packed and random as in round 2, from the
mixed run. **Record classes:** the size classes covering 80% of the long-lived
objects allocated during peak 1, determined from the main trace's per-site
replay by the same rule as the gate.

## Predictions (each at 4, 16 and 64 KiB pages)

- **P1 (occupancy as an upper estimate):** mixed trough slabs at most 1.10 x
  random (3 cells).
- **P2 (routing pays in the record classes):** per-site routing reduces trough
  slabs in the record classes by at least 50% (3 cells).
- **P3 (routing pays overall):** per-site routing reduces total trough slabs
  by at least 10% (3 cells).
- **P4 (quantitative):** measured savings in total trough slabs within ±25% of
  the predicted savings, computed as in round 2 (predicted mixed = random;
  predicted site = sum_k [ceil(V_k / C_k) + occ(N_k^A, F_k^A)]) (3 cells).
