# Huge-page predictions: does lifetime routing save more at 2 MiB?

Committed before the full run. The paper notes that lifetime-aware allocation
may pay more often with 2 MiB huge pages, where one live object keeps a whole
2 MiB page from being released. This tests that on the traces already
recorded, without new tracing.

Before committing, one smoke test was run to check the new counter: the
Python batch trace, one-arena replay only (no routed replay).

## Method

The replayer (`replay.c`) now also counts, at each sample, the 2 MiB-aligned
address regions holding at least one live object (`reg2m`): the huge pages that
could not be released if memory were returned in whole 2 MiB pages, as in
hugepage-aware allocators. Each trace is replayed through jemalloc built with
4 KiB pages, thread cache bypassed, immediate purging, under one arena (mixed)
and under lifetime-oracle routing.

- **4 KiB retention:** active pages of the workload's arenas (pages holding live
  data).
- **2 MiB retention:** `reg2m`.
- **Savings** at each granularity: (mixed - oracle) / mixed, means over the
  scored samples.
- **Scored samples:** for traces with peak/trough markers (Redis with
  connections, nginx, the Python batch job, redis-lists, nginx-large), the
  trough phases 2 and 5; for all other traces, every sample after the first.
- **Lifetime class:** `class=phase` (alive at the next marker) for traces with
  markers; `class=T` with T = 5% of the trace's events for the three traces
  recorded without markers (Redis with random deletes, SQLite speedtest1, GCC).

## Traces (12)

Redis random deletes (`redis.30`), SQLite speedtest1 (`sqlite.8`, samples every
2,000 events), GCC cc1 (`gcc.11`), Redis with connections (`main_redisconn.29`),
nginx keepalive (`main_nginx.56`), Python batch job (`main3_py.29`, constructed),
and the six survey traces (`py-compileall.30`, `py-zipfile.32`, `git-gc.55`,
`jq.65`, `redis-lists.66`, `nginx-large.88`).

## Predictions

- **H1 (routing saves at least as much at 2 MiB):** for each trace, savings at
  2 MiB >= savings at 4 KiB - 0.02 (12 cells).
- **H2 (the condition appears at 2 MiB where it did not at 4 KiB):** at least
  one of the 11 non-constructed traces has savings below 10% at 4 KiB and at
  least 20% at 2 MiB.
