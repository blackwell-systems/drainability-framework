# Survey results: routing check on eight real workloads

Plan: `SURVEY_PLAN.md` (committed before any survey trace). Gate output: `GATES.txt`.
Descriptive only; no routing outcomes were measured.

| Workload | Events | Markers | G1 footprint (short-lived peak vs 10 x packed) | G2 predictability | Both |
|---|---|---|---|---|---|
| py-compileall | 14.4 M | 44 | FAIL (285 vs 2,610 slabs) | FAIL (catches 27.6%) | no |
| py-zipfile | 0.6 M | 2 | FAIL (17 vs 290) | PASS (88.5%, 1.8% misrouted) | no |
| sqlite-orm | 0.1 M | 1 | not scorable: the run finished within one marker interval | | n/a |
| sqlite-json | | 0 | failed: `speedtest1 --testset json` exited with an error | | n/a |
| git-gc | 0.5 M | 5 | FAIL (5 vs 740) | PASS (99.5%, 0.4%) | no |
| jq | 5.7 M | 38 | FAIL (1 vs 4,930) | FAIL (22.8% misrouted) | no |
| redis-lists | 17.6 M | 6 | FAIL (1 vs 20) | PASS (94.4%, 0.0%) | no |
| nginx-large | 0.5 M | 6 | FAIL (no long-lived objects allocated during peak 1) | PASS | no |

**None of the six scorable workloads meets both conditions; none meets the
footprint condition.** Call sites were predictable in four of the six. Where
long-lived objects exist, short-lived objects did not build a large footprint
in the same size classes.

**Recheck with dense sampling (2026-12-05).** The gate reads the short-lived
footprint at replay samples, about 200 across the trace, so a short first phase
could be under-sampled. Rerunning the six scorable workloads with the first
phase sampled at least 100 times changed the footprint by at most 3 slabs
(py-compileall 285 to 288, git-gc 5 to 7, the rest unchanged); all six still
fail the footprint condition by the same wide margins. The `check/` tool
samples densely by default.
