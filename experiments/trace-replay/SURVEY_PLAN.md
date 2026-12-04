# Survey: how often do real workloads meet the routing conditions?

Fixed before any survey trace was recorded. Exploratory and descriptive: no
routing outcomes are measured or predicted. Each workload is traced with the
LD_PRELOAD tracer, and its largest trace file is put through the routing check
of Section 6.3 (`gate.py`): G1 footprint (short-lived peak slabs at least 10x
the packed slabs of the long-lived objects, in the classes holding 80% of
them) and G2 predictability (call-site rule catches at least 80% of long-lived
allocations and misroutes at most 5% of short-lived ones), with long-lived
meaning still alive at the next phase marker (`class=phase`), at 4 KiB pages.

Batch programs have no natural load phases, so `ticker.py` sends a phase marker
to the process and its descendants at a fixed interval; long-lived then means
outliving its time slice. Servers get load phases (peak, trough) as in round 2.

| Workload | Command | Marker interval |
|---|---|---|
| py-compileall | `PYTHONMALLOC=malloc python3 -m compileall -f -q /usr/lib/python3.12` | 1 s |
| py-zipfile | `PYTHONMALLOC=malloc python3 -m zipfile -c /tmp/stdlib.zip /usr/lib/python3.12` | 1 s |
| sqlite-orm | `speedtest1 --testset orm --size 50` | 0.5 s |
| sqlite-json | `speedtest1 --testset json --size 50` | 0.5 s |
| git-gc | `git gc --aggressive` on a repository of the Redis 7.2.5 source | 1 s |
| jq | `jq '[.[] | select(.qty > 3) | {sku, qty}]'` on a generated 200,000-record JSON array | 0.5 s |
| redis-lists | redis-server; peak: LPUSH and LRANGE traffic on new list keys; trough: light GETs (2 cycles) | phases |
| nginx-large | nginx; peak: wrk with 200 connections fetching a 1 MiB file for 6 s; trough: light traffic (2 cycles) | phases |

The result reported is the count of workloads passing G1, G2 and both, with
their ratios. A workload whose run fails is reported as failed, not dropped.
