# Experiment: replaying allocation traces of real programs

Records every allocation and free of a real program, then replays the trace
through jemalloc 5.3.0 (4, 16 and 64 KiB pages) under different routings, to
see how real programs place long-lived objects and whether lifetime-based
routing would recover memory.

## Method

- **Tracer (`trace_shim.c`):** an `LD_PRELOAD` library that records malloc,
  calloc, realloc, free and the aligned variants, with a call-site id hashed
  from the top six stack frames. Realloc is recorded as free plus allocate.
- **Replayer (`replay.c`):** replays the trace in recorded order,
  single-threaded, with the thread cache bypassed and immediate purging, under
  three routings:
  - `mixed`: one arena, as the program ran;
  - `oracle`: allocations living longer than T events go to a second arena (an
    upper bound on what lifetime routing could save);
  - `site`: allocations from call sites where at least half the allocations
    live longer than T go to a second arena (what a programmer could do).
  It records live objects and slabs per size class from jemalloc's per-bin
  counters.
- **Analysis (`analyze_trace.py`):** for each sample and small size class,
  compares measured slabs S with the packed minimum ceil(N/C) (Theorem 3) and
  the random-occupancy estimate occ(N, F), where F is the most slabs the class
  has used so far. The **scatter index** (S − packed) / (random − packed) is 0
  when survivors are perfectly packed and 1 when they are scattered as if at
  random.

## Programs

| Program | Workload | Events | Role |
|---|---|---|---|
| Redis 7.2.5 (libc malloc) | two cycles of load (SET, then GET/SET) and deleting about 90% of 200,000 keys at random | 20.5 M | development (exploratory) |
| SQLite 3.46.1 | `speedtest1 --size 50` | 217 K | held out (pre-registered) |
| GCC 13 (`cc1`) | `gcc -O2 -c sqlite3.c` | 36.8 M | held out (pre-registered) |

## Results

**Redis (exploratory).** At troughs, measured slabs match random occupancy
within 1% at every page size (scatter index 1.00): 6,578 vs 6,582 slabs at
4 KiB, 1,672 vs 1,672 at 16 KiB, 438 vs 439 at 64 KiB. Retention is 3.5-4.2
times the packed minimum. Surviving keys are a random subset of keys that were
packed together at peak, which is the formula's assumption. Oracle and per-site
routing do not reduce retention: deleted and surviving keys come from the same
call sites and are equally long-lived when allocated, so no routing rule can
separate them. Compaction (such as Redis's active defragmentation) is the
remedy in this regime.

**Held-out programs (pre-registered in `PREDICTIONS.md`, committed as
`8b6ee2d` before these programs were traced).** The pre-registered design
turned out to be uninformative:

- SQLite: all 3 cells "pass", but trivially. The pre-registered sampling
  interval (200,000 events) gives only two samples for a 217,000-event trace,
  and the only trough sample is the end of the run, with about one live slab.
- GCC: not scorable. A late spike to 36.7 MiB set the running peak, and live
  memory never fell below half of it.

**Exploratory analysis of the held-out traces:**

- SQLite with samples every 2,000 events (a declared deviation, not counted):
  scatter index 0.00 at every page size. Surviving objects are perfectly
  packed, and random occupancy overestimates retention by up to 65%. H1
  (within ±25% of random) would fail at 4 and 16 KiB; H2 (at most 1.10 x
  random) would hold.
- GCC: scatter index between about 0.13 and 0.35 through the compile, ending
  with about 28% more slabs than the packed minimum at 4 KiB.
- Neither benefits from isolation: in GCC's steady phase, oracle routing saves
  at most 2.2% and per-site routing is up to 12.5% worse (the second arena's
  own overhead); in SQLite, both are slightly worse than mixed.

See `results/HELDOUT.md` and `results/redis/SUMMARY.txt`.

## What this shows

Real programs span the whole range between the bounds: Redis at the random
end, GCC near the packed end, SQLite at the packed minimum. The occupancy
formula is an upper estimate of placement-driven retention, accurate when
survival is random with respect to allocation order. In these three programs,
lifetime-based routing recovers almost nothing: in SQLite and GCC because
allocation order already packs survivors, and in Redis because survival is not
predictable when objects are allocated. The large savings from routing seen in
the synthetic experiments need long-lived objects that are predictable at
allocation and scattered among short-lived ones; none of these programs shows
that pattern.

## Limitations

- Three programs, one workload each. Server workloads with long-lived
  per-connection or per-session state among per-request allocations (the
  pattern the paper's worked example describes) were not traced.
- The replay is single-threaded and bypasses the thread cache; realloc is
  replayed as free plus allocate.
- The oracle and site policies use the full trace to classify lifetimes.

## Reproduce

```sh
docker build -t drain-trace .
docker run --rm -v "$PWD":/work drain-trace sh -c './build.sh && ./trace_redis.sh && ./trace_heldout.sh'
docker run --rm -v "$PWD":/work drain-trace sh -c './replay_all.sh traces/redis.30.bin redis 1000000 && ./replay_heldout.sh'
python3 analyze_trace.py results/redis 0.5 && python3 score_heldout.py
```

Trace files (up to about 1.2 GB) are not committed; the scripts regenerate
them. Process ids in their file names may differ between runs.
