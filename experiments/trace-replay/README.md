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

See `results/HELDOUT.md`, `results/redis/SUMMARY.txt`, and the post-hoc footprint checks in `results/*/FOOTPRINT.txt` (`check_footprint.py`).

## Round 2: servers with long-lived connections (pre-registered)

`PREDICTIONS-2.md` was committed (`3f8a299`) before the main traces were
recorded. A pilot run of each workload was profiled (not replayed) first. The
tracer now writes phase markers on a signal from the workload script, so trough
windows are exact, and forked children (nginx's worker) get their own trace
files. Results: `results/SERVERS.md`. **9 of 15 cells pass.**

- **Redis with client connections:** 2,000 client connections open gradually
  during peak GET traffic and stay open through the trough. The call-site rule
  identifies the long-lived allocations almost perfectly (pilot profile), so
  routing had every chance to pay. It did not: trough retention under one arena
  was already at the packed minimum (scatter index 0.00 at every page size),
  and per-site routing was 0.7-10% worse because of the second arena's
  overhead. P2 (savings of at least 20%) failed in 3 of 3 cells, and P4 (the
  formula's predicted savings within ±25%) failed in 3 of 3: the formula
  predicted savings of 152, 40 and 2 slabs, against measured changes of −12 to
  −14. A check made after scoring shows why: during peaks, short-lived
  objects in each size class numbered at most about 100 at any moment and
  fitted in one slab, because each command's temporary objects are freed
  almost immediately. With a short-lived footprint of one slab per class,
  long-lived objects cannot be scattered. The workload tested whether
  long-lived allocations come from predictable call sites (they do) but not
  whether they mix with a large short-lived footprint; the pilot checked only
  the first. This is a limitation of the workload, not evidence that routing
  cannot pay.
- **nginx (control):** packed (scatter index 0.00) and unaffected by routing,
  as predicted (P3, 3 of 3). Its per-connection and per-request pools already
  route by lifetime, and its long-lived connection pools fall in a size class
  (512 bytes) that holds no short-lived objects at all.
- **P1 (occupancy as an upper estimate):** 6 of 6.

## Round 3: a workload with a large short-lived footprint (pre-registered)

Round 2's servers lacked the short-lived footprint routing needs, so round 3
required a pilot to pass a gate (`gate.py`, which reads only footprint and
call-site figures, never routing outcomes) before predictions were committed.
Long-lived now means still alive at the next phase marker (`class=phase`),
because a threshold in events misclassified batch temporaries. Pilots that
failed the gate, including a Redis SUNION workload that cannot meet it by
construction, are listed in `PREDICTIONS-3.md`.

**Workload:** `parse_keep.py` under `PYTHONMALLOC=malloc`: each peak parses
500 JSON documents, keeps them all alive, and after each parse creates a small
summary record kept in a long-lived index; the batch is then dropped. The gate
passed: 893 records (14 slabs packed, 64-byte class) against a short-lived
footprint of 3,797 slabs in that class; the call-site rule caught 85.8% of
long-lived allocations and misrouted 0.04% of short-lived ones.

**Results** (`PREDICTIONS-3.md` committed as `da20cc0` before the main trace;
`results/PYTHON.md`): **9 of 12 cells pass.**

| page | one arena | per-site routing | lifetime oracle | savings (per-site) |
|---|---|---|---|---|
| 4 KiB | 1,207 slabs | 561 | 450 | 54% |
| 16 KiB | 780 | 230 | 157 | 71% |
| 64 KiB | 303 | 112 | 68 | 63% |

- P1 (one arena at most 1.10 x random occupancy): 3 of 3.
- P2 (per-site routing cuts the record class by at least 50%): 3 of 3
  (80-89%).
- P3 (per-site routing cuts total trough slabs by at least 10%): 3 of 3.
- P4 (savings within ±25% of the formula's prediction): 0 of 3, in both
  directions (predicted 2,734 / 345 / 6 slabs, measured 646 / 550 / 191). The
  prediction assumes random scattering, but the measured scatter index was
  0.15-0.49, so the formula overstates retention under one arena at 4 KiB and
  overstates the leftover short-lived retention under routing at 64 KiB.
- One arena retains 2.7 times what the lifetime oracle retains at 4 KiB, and
  4.5 times at 64 KiB: the amplification grows with page size.

Caveats: the program is constructed to create the conditions, though it runs
CPython's real interpreter and JSON parser; `PYTHONMALLOC=malloc` bypasses
pymalloc, the small-object allocator a normal CPython process uses.

## Survey: how often do real workloads meet the conditions?

`SURVEY_PLAN.md` (committed before any survey trace) lists eight real
workloads, put through the routing check only (no routing outcomes): Python
compiling and zipping its standard library, two SQLite `speedtest1` test sets,
`git gc --aggressive` on the Redis source, `jq` over 200,000 records, Redis list
traffic and nginx serving a 1 MiB file. Batch programs get phase markers at a
fixed interval (`ticker.py`). Results: `results/survey/SUMMARY.md`.

**None of the six scorable workloads met both conditions, and none met the
footprint condition**; call sites were predictable in four. One SQLite run
finished within a single marker interval (not scorable) and the other failed to
run.

## Huge pages: does routing save more at 2 MiB? (pre-registered)

`HUGEPAGE_PREDICTIONS.md` was committed before the run. The replayer counts
the 2 MiB regions holding a live object (`reg2m`): the huge pages that could
not be released if memory were returned in whole huge pages. All twelve traces
were replayed under one arena and under lifetime-oracle routing. Results:
`results/HUGEPAGE.md`.

- **H1 (savings at 2 MiB at least as large as at 4 KiB): 5 of 12. H2 (a real
  trace crossing from under 10% to over 20% savings): failed.**
- In the constructed Python batch job, huge pages roughly doubled routing's
  benefit: 43% saved in 4 KiB pages, 82% in 2 MiB regions (22 to 4).
- In the eleven real traces, routing did not help at 2 MiB either, and in seven
  it was worse than at 4 KiB: a second arena needs at least one huge page of its
  own, and these heaps spanned only 3 to 92 huge pages, so one extra page cost up
  to a quarter of the total.
- Huge pages magnify both the benefit where the condition holds and the fixed
  cost of isolation where it does not. Large servers, with heaps of thousands of
  huge pages, were not traced.

## What this shows

Across five real workloads, retention was at or near the packed minimum in
four (SQLite, GCC, Redis with client connections, nginx) and at the
random-occupancy estimate in one (Redis under random deletes). The occupancy
formula is an upper estimate of placement-driven retention, accurate when
survival is random with respect to allocation order. In none of the
five did lifetime-based routing recover more than about 2%, for three reasons:
allocation order already packed survivors (SQLite, GCC); short-lived objects
were too few at any moment, or in different size classes, to scatter the
long-lived ones (Redis with connections, nginx); or survival was random and
unpredictable at allocation (Redis under deletes). Size classes are a routing
function of their own. Routing pays when there is a large footprint of
short-lived objects in the same size classes as predictable long-lived ones:
in the round 3 workload, built to have that footprint, per-site routing cut
trough retention by 54-71%. The occupancy formula is an upper estimate in
every workload, but it did not predict the size of the savings.

## Limitations

- Twelve workloads were traced: six replayed under routing and six more put
  through the routing check only. Only the constructed Python workload had a
  large short-lived footprint in the same size classes as long-lived objects.
  The survey is small and its workloads were chosen for convenience, so it
  suggests the condition is uncommon rather than measuring how common it is.
- The metric counts small-object slabs only; allocations over 14 KiB (such as
  Redis's 16 KiB client buffers) are not included.
- The replay is single-threaded and bypasses the thread cache; realloc is
  replayed as free plus allocate.
- The oracle and site policies use the full trace to classify lifetimes.

## Reproduce

```sh
docker build -t drain-trace .
docker run --rm -v "$PWD":/work drain-trace sh -c './build.sh && ./trace_redis.sh && ./trace_heldout.sh'
docker run --rm -v "$PWD":/work drain-trace sh -c './replay_all.sh traces/redis.30.bin redis 1000000 && ./replay_heldout.sh'
docker run --rm --ulimit nofile=65536:65536 -v "$PWD":/work drain-trace ./trace_servers.sh
docker run --rm -v "$PWD":/work drain-trace ./replay_servers.sh
docker run --rm -v "$PWD":/work drain-trace ./trace_python_main.sh
docker run --rm -v "$PWD":/work drain-trace ./run_hugepage.sh
python3 analyze_trace.py results/redis 0.5 && python3 score_heldout.py && python3 score_servers.py && python3 score_python.py && python3 score_hugepage.py
```

Trace files (up to about 1.2 GB) are not committed; the scripts regenerate
them. Process ids in their file names may differ between runs.
