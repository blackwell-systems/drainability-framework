# Trace-replay predictions, round 2: servers with long-lived connections

Committed before the main traces were recorded. A pilot run of each workload
was traced first, and only its markers and call-site profile were examined
(not replayed): for Redis, the call-site rule catches about 99.9% of
allocations living longer than T and misroutes under 1% of shorter ones; nginx
has 16 allocation sites and about 0.3% long-lived allocations.

## Workloads (fixed in advance)

- **Redis with client connections** (`workload_redis_conn.sh`): preload
  100,000 keys; then two cycles of a peak (50 clients running 1.5 M GETs, while
  2,000 more client connections open gradually and send one PING), a trough
  (light GET traffic, the 2,000 connections still open) and an after phase
  (the 2,000 connections closed).
- **nginx** (`workload_nginx.sh`): a static page; two cycles of a peak (`wrk`
  with 50 connections for 6 s, while 2,000 keepalive connections open
  gradually and make one request), a trough (light traffic, the 2,000
  connections still open) and an after phase. The worker process is analysed.

Phase markers: 1 peak, 2 trough, 3 after, 4 peak, 5 trough, 6 after.

## Replay and definitions

As round 1 (`PREDICTIONS.md`), except: T = 5% of the trace's events; about 200
samples per trace plus a sample at every phase marker; **trough samples are
those in phases 2 and 5**. Slabs means total small-bin slabs over both arenas.
packed = sum ceil(N_k / C_k) and random = sum occ(N_k, F_k), from the mixed run.
Savings = (mixed slabs - site slabs) / mixed slabs, means over trough samples.

## Predictions (each at 4, 16 and 64 KiB pages)

- **P1 (occupancy as an upper estimate), both programs:** mixed slabs at most
  1.10 x random (6 cells).
- **P2 (routing pays), Redis:** per-site routing reduces trough slabs by at
  least 20% (3 cells).
- **P3 (control), nginx:** per-site routing changes trough slabs by less than
  10% in either direction (3 cells).
- **P4 (quantitative), Redis:** measured savings in slabs within ±25% of the
  predicted savings, where predicted mixed slabs = random (from the mixed run)
  and predicted site slabs = sum_k [ceil(V_k / C_k) + occ(N_k^A, F_k^A)], with
  V_k the live objects of class k in the site run's long-lived arena and N_k^A,
  F_k^A the live objects and footprint of class k in its other arena (3 cells).
