# Experiment: lifetime routing on jemalloc

A controlled test of the paper's retention bound (Theorem 3) and amplification
argument (Section 4.4) on a production allocator, with routing as the only
variable, followed by a pre-registered robustness pass.

## Design

- **Allocator:** jemalloc 5.3.0, built three times with page sizes of 4 KiB,
  16 KiB and 64 KiB (`--with-lg-page=12/14/16`). The page size sets the slab
  size for small objects, which is the granule here: for 256-byte objects, a
  slab is one page holding 16, 64 or 256 objects.
- **Workload (`drain_bench.c`):** "requests" that allocate short-lived 256-byte
  objects and free them all when they end. Load alternates between peak phases
  (400 requests of 16,384 objects each, about 4 MiB live per request) and trough
  phases (400 requests of 64 objects). During peaks, each request allocates one
  long-lived 256-byte object with probability `p`, at a random position among
  its short-lived allocations. Each long-lived object lives for 600 requests,
  so the objects from a peak survive into the following trough and then expire.
- **Routing, the only variable:**
  - `mixed`: short-lived and long-lived objects share one jemalloc arena;
  - `isolated`: long-lived objects go to their own arena (`MALLOCX_ARENA`).
- **Controls (baseline):**
  - The thread cache is bypassed (`MALLOCX_TCACHE_NONE`).
  - `MALLOC_CONF=dirty_decay_ms:0,muzzy_decay_ms:0` makes jemalloc purge empty
    pages immediately (Assumption 1(b) in the paper). Run logs record both
    settings.
  - Bookkeeping memory comes from `mmap`, not jemalloc.
- **Measurement:** jemalloc's per-arena count of active pages
  (`stats.arenas.<i>.pactive`), sampled every 50 requests at request
  boundaries, after the request's short-lived objects have been freed. Retained
  granules are counted directly; nothing is inferred from RSS. The trough
  window is requests 400-599 and 1200-1399, before any long-lived object from
  the preceding peak expires.
- **Baseline sweep (`run_matrix.sh`):** 3 page sizes × 8 values of `p`
  (0 to 1) × 2 routing modes × 5 seeds = 240 runs.

## Prediction

Let V be the number of live long-lived objects and F the number of slabs the
peak request spans (F = 16,384 / objects per slab: 1,024, 256 and 64 for the
three page sizes).

- **Mixed routing:** each long-lived object lands in an effectively random slab
  of the peak footprint, so the expected number of slabs still holding one
  after the peak is occ(V, F) = F(1 − (1 − 1/F)^V), approximately
  F(1 − e^(−V/F)). When V is much smaller than F, that is close to V, the upper
  bound of Theorem 3. When V is much larger than F, it approaches F: the
  allocator cannot retain more than the peak ever used.
- **Isolated routing:** ⌈V / objects per slab⌉ slabs.

The occupancy formula is classical: it is Cardenas' estimate of the disk blocks touched by k records spread over m blocks (CACM 18(5), 1975), and Maas et al. (ASPLOS 2020) use its per-page form for huge pages. The experiment tests its use as a prediction of retained slabs.

## Baseline results

Trough-window means over 5 seeds (`results/summary.csv`). Amplification is
retained memory divided by the live bytes of the long-lived objects.

| page | p | V | mixed: retained slabs | predicted | mixed amplification | isolated amplification |
|---|---|---|---|---|---|---|
| 4 KiB | 0.01 | 3.7 | 3.6 | 3.7 | 15.6 | 3.9 |
| 4 KiB | 0.1 | 41.2 | 40.3 | 40.4 | 15.7 | 1.2 |
| 4 KiB | 1.0 | 400 | 334.9 | 331.3 | 13.4 | 1.0 |
| 16 KiB | 0.01 | 3.7 | 3.6 | 3.7 | 62.3 | 15.6 |
| 16 KiB | 0.1 | 41.2 | 38.3 | 38.1 | 59.5 | 1.6 |
| 16 KiB | 1.0 | 400 | 205.7 | 202.5 | 32.9 | 1.1 |
| 64 KiB | 0.01 | 3.7 | 3.5 | 3.6 | 242.2 | 62.3 |
| 64 KiB | 0.1 | 41.2 | 31.0 | 30.6 | 192.6 | 6.2 |
| 64 KiB | 1.0 | 400 | 65.2 | 63.9 | 41.7 | 1.3 |

- **The prediction holds.** All 42 baseline cells pass the pre-registered
  criterion (within 6% or 2 slabs; isolated within 1 slab)
  (`fig_collapse.png`).
- **Amplification under mixed routing grows with page size:** about 16× at
  4 KiB, about 60× at 16 KiB and up to about 240× at 64 KiB when long-lived
  objects are sparse. It falls as V approaches F, because retention is capped
  by the peak footprint (`fig_amplification.png`).
- **Isolated routing keeps amplification near 1×** once there are enough
  long-lived objects to fill a slab. With very few objects, isolation has a
  fixed cost of one slab per size class: the open-granule term of Theorem 2.
- **Retention is bounded.** It falls back as long-lived objects expire, and the
  next peak rebuilds it (`fig_timeseries.png`). With p = 0, retention is 0 in
  every run.
- **Under steady load the cost is hidden.** jemalloc refills free slots in
  pinned slabs, so retained slabs are reused while load stays high. The cost
  shows up when load falls after a peak. An early steady-load trial showed no
  difference between the modes.

## Robustness pass (pre-registered)

`predict.py` wrote `PREDICTIONS.md` before any robustness run: a rule for each
condition, stated in terms of the measured V, with the numbers it gives at the
expected V. `analyze_robustness.py` scores the runs against those rules
unchanged and writes `results/ROBUSTNESS.md` and `results/fig_robustness.png`.
The predictions file was not committed to git before the runs; its SHA-256
when written was `3b4cdaf2c272fc4c3d75b8afd574399f5cbf9f41763a5676718d84a13cb1a6d7`.

**Overall: 206 of 213 cells pass.**

| condition | cells passing | what it tests |
|---|---|---|
| C0 baseline, 5 seeds | 42 / 42 | the occupancy prediction above |
| C1 thread cache on | 42 / 45 | caches add a small, V-independent number of slabs |
| C2 default purging, background thread | 5 / 6 | resident memory after decay matches the active-page difference |
| C3 two threads | 30 / 30 | per-thread arenas: R = 2 occ(V/2, F) |
| C4 placement (start, end, burst) | 42 / 45 | where in a request long-lived objects are allocated |
| C5 four size classes | 30 / 30 | R = sum over classes of occ(V_k, F_k) |
| C6 exponential lifetimes | 15 / 15 | occ(V(t), F) at every trough sample |

**The seven failures:**

- **C1, 3 cells.** With the thread cache on, the cache held up to 7 more slabs
  than the occupancy prediction (prediction: at most 3). The occupancy
  prediction itself stayed within about 3%. The predicted cache overhead was
  too tight.
- **C2, 1 cell (4 KiB).** Under default purging, the difference in resident
  memory after a 12 s pause varied between about 0 and 1 MiB across seeds and
  samples, against an active-page difference of about 150 KiB. At 4 KiB pages
  the effect is smaller than the noise in resident memory, which includes
  jemalloc metadata that differs between modes and dirty pages that are not
  fully purged. At 64 KiB (difference about 2 MiB) resident memory tracked the
  active-page difference within 15%, as predicted.
- **C4, 3 cells (burst, p = 1).** Retention exceeded the prediction by 11-16%.
  At p = 1 the 3,200 long-lived objects take up a significant share of slots,
  so the request's footprint grows beyond F; the prediction held F fixed.
  Using F' = (16,384 + V) / objects per slab brings all three within about 6%
  (1% at 16 KiB, 3% at 64 KiB, 6% at 4 KiB), but this correction was made
  after seeing the data.

**What the robustness pass shows:**

- The occupancy prediction holds with threads, with several size classes and
  with exponential lifetimes, and within a few percent with the thread cache
  on.
- **Placement matters as much as routing.** When long-lived objects are
  allocated first in a request, jemalloc packs them into the oldest pinned
  slab: 3.2 slabs instead of about 40 for random placement at 4 KiB, p = 0.1,
  close to isolated routing with no routing change. When they are allocated
  last, each lands in a fresh slab, up to the cap the prediction gives (400
  slabs at 4 KiB, p = 1, against 331 for random placement). The order of
  allocation within a request acts as an implicit routing function.
- Resident memory follows the active-page difference once purging has run, at
  least when the effect is larger than the measurement noise.

## Round 2 (predictions committed before the runs)

`predict2.py` wrote `PREDICTIONS-2.md`, which was committed to git (`cdf95af`)
before any round-2 run. `analyze_round2.py` scores the runs and writes
`results/ROUND2.md`. **30 of 37 cells pass.**

- **R1, burst footprint correction on new burst sizes (24 of 27).** The
  correction found after the fact in round 1, F' = (16,384 + V) / objects per
  slab, was tested on bursts of 4, 16 and 32 (round 1 used 8). The
  uncorrected rule would have passed 13 of 27. The three failures are at
  4 KiB with dense bursts (16 or 32 at high p), where retention exceeded the
  prediction by 8-18%: the model still undercounts when bursts span several
  slabs.
- **R2a, every realistic setting at once (5 of 6).** Thread cache on, default
  purging with a background thread, two threads, four size classes and
  exponential lifetimes together. The prediction concerns the difference in
  active pages between mixed and isolated routing, which cancels most of the
  thread caches' overhead. It held within the tolerance in 5 of 6 cells; the
  failure (64 KiB, p = 0.25) missed by under one slab. At 64 KiB the measured
  difference ran 2-9 slabs above the prediction in every cell.
- **R2b, resident memory under default settings (1 of 4).** With every
  realistic setting on, jemalloc's estimate of resident memory (`stats.resident`)
  did not track the active-page difference: it ranged from 33% below to 15%
  above at 64 KiB. The cause has not been established. A likely factor is
  pages that empty during the trough as long-lived objects die and remain
  dirty until purged about 10 s later, but this has not been verified. With
  one setting relaxed at a time (round 1, C2), the two agreed within 15% at
  64 KiB.

### Diagnosis of the round 2 deviations (exploratory, not pre-registered)

`run_diag.sh` and `run_diag2.sh` rerun the R2 configuration at 64 KiB (3 values
of p, 2 seeds, both routings) with extra columns: jemalloc's dirty and muzzy
page counts, its metadata size, and kernel RSS from `/proc/self/statm`.
`diag_decompose.py` and `diag_occupancy.py` analyse them. Because these runs
came after the round 2 results, they explain the deviations but do not confirm
predictions.

- **Resident memory.** The mixed-minus-isolated difference in resident memory
  equals the active-page difference plus the dirty-page difference plus a
  constant metadata offset (about −390 KiB, from the isolated runs' extra
  arenas). After the 12 s pause, jemalloc's background purging had not
  finished, unevenly across arenas: in one trough the mixed arena's dirty
  pages were 0 and the isolated arenas still held 41 (about 2.6 MiB); in the
  next trough the reverse. With an explicit purge at the pause
  (`pause_action=purge`), dirty pages are 0 in both routings, and both
  jemalloc's resident estimate and kernel RSS match the active-page difference
  within 4% (kernel RSS: +4%, +1.5% and −0.5% at p = 0.1, 0.25 and 1.0).
- **The 64 KiB bias in R2a.** During troughs, long-lived objects die but active
  pages do not fall: the freed objects stay in the shared thread cache, which
  only allocation activity flushes. With the thread caches also flushed at the
  pause (`pause_action=both`), the occupancy prediction for the active-page
  difference is within 3-6% (30.1 vs 29.2, 62.9 vs 59.1, 104.9 vs 100.8 slabs),
  against up to 9 slabs above without flushing.

Both deviations come from allocator housekeeping (purge timing and thread
caches), which adds to retention for a while after objects die, rather than
from the occupancy of slabs. The raw data are in `results/diag/`.

## Round 3 (predictions committed before the runs)

`PREDICTIONS-3.md` (committed as `37f0a0c` before any round-3 run) tests the
round 2 diagnosis on fresh seeds (3-5) and all three page sizes, with thread
caches flushed and dirty pages purged at the pause and every realistic setting
on. Its tolerances were chosen after seeing the diagnostic data. Results:
`results/ROUND3.md`. **10 of 15 cells pass.**

- **P2, kernel RSS (6 of 6).** Once caches are flushed and dirty pages purged,
  the mixed-minus-isolated difference in kernel RSS matches the active-page
  difference within max(10%, 512 KiB) in every cell with at least 1 MiB of
  difference, at all three page sizes.
- **P1, occupancy (4 of 9).** With every realistic setting combined, the
  occupancy prediction for the active-page difference missed the tight
  tolerance (max(8%, 3 slabs)) in 5 of 9 cells. Deviations ranged from −20%
  (4 KiB, p = 0.1) to +15% (16 KiB, p = 0.25); 16 KiB was high in every cell.
  The 3-6% agreement seen in the 64 KiB diagnosis did not replicate at this
  precision. Under the combined realistic settings the estimate is accurate to
  roughly ±20%, against a few percent in the controlled conditions of the
  baseline and round 1.

## Limitations

- The workload is synthetic. Placement, lifetimes and load shape are
  controlled, and the random-placement case holds by construction.
- The 16 KiB and 64 KiB figures come from jemalloc builds with larger allocator
  pages on an arm64 Linux VM with a 4 KiB kernel page, not from a kernel with
  larger pages.
- No production workload has been measured.

## Files

- `drain_bench.c`: the workload. Options are documented at the top of the file.
- `Dockerfile`, `build.sh`: jemalloc 5.3.0 at three page sizes, and the
  benchmark linked against each.
- `run_matrix.sh`, `analyze.py`: baseline sweep and figures.
- `predict.py`, `PREDICTIONS.md`: robustness predictions, written before the runs.
- `run_robustness.sh`, `analyze_robustness.py`: robustness sweep and scoring.
- `predict2.py`, `PREDICTIONS-2.md`, `run_round2.sh`, `analyze_round2.py`: round 2.
- `run_diag.sh`, `run_diag2.sh`, `diag_decompose.py`, `diag_occupancy.py`: diagnosis of round 2 (exploratory).
- `predict3.py`, `PREDICTIONS-3.md`, `run_round3.sh`, `analyze_round3.py`: round 3.
- `results/`: summary tables, figures, `ROBUSTNESS.md`, `ROUND2.md`; raw time series and
  logs in `results/raw/` and `results/robust/`.

## Reproduce

Requires Docker. From this directory:

```sh
docker build -t drain-jemalloc .
docker run --rm -v "$PWD":/work drain-jemalloc ./run_matrix.sh       # about 10 minutes
docker run --rm -v "$PWD":/work drain-jemalloc ./run_robustness.sh   # about 25 minutes
docker run --rm -v "$PWD":/work drain-jemalloc ./run_round2.sh       # about 25 minutes
docker run --rm -v "$PWD":/work drain-jemalloc sh -c 'python3 analyze.py && python3 analyze_robustness.py && python3 analyze_round2.py'
```
