# Trace-replay predictions (held-out programs)

Committed before the held-out programs below were traced. The method was
developed on a Redis trace (exploratory; `results/redis/`), where mixed-routing
retention at troughs matched random occupancy within 1% at all three page
sizes. These predictions test whether that holds for programs the method was
not developed on.

## Programs and workloads (fixed in advance)

- **SQLite:** `speedtest1 --size 50 /tmp/speedtest.db` (SQLite 3.46.1's
  standard benchmark program).
- **GCC:** `gcc -O2 -c sqlite3.c` (the SQLite 3.46.1 amalgamation, about
  250,000 lines), traced through the driver; the `cc1` process (largest
  trace file) is analysed.

Each trace is replayed through jemalloc 5.3.0 at 4, 16 and 64 KiB pages with
the thread cache bypassed and immediate purging, under mixed routing (one
arena), lifetime-oracle routing and per-site routing, with the lifetime
threshold T set to 5% of the trace's events. Samples every 200,000 events.

## Definitions

For each sample and small size class k: N_k live objects, S_k slabs, C_k
objects per slab, F_k the most slabs class k has used so far in that arena.
packed = sum ceil(N_k / C_k); random = sum occ(N_k, F_k). Trough samples:
live bytes below 50% of the running peak. A trace with no trough samples is
reported as not scorable for H1 and H2.

## Predictions (mixed routing, means over trough samples)

- **H1 (occupancy as an estimate):** measured slabs within ±25% of random,
  for each program and page size (6 cells).
- **H2 (occupancy as an upper estimate):** measured slabs at most 1.10 x
  random, for each program and page size (6 cells). This allows for long-lived
  objects that are allocated together and so more packed than random, but not
  for systematically worse-than-random placement.

The oracle and per-site results are reported without predictions.
