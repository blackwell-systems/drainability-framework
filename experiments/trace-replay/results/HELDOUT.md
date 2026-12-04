# Held-out trace results

Scored by `score_heldout.py` against `PREDICTIONS.md`, committed before these programs were traced.

**H1 (within ±25% of random occupancy): 3 of 3 scorable cells pass. H2 (at most 1.10 x random): 3 of 3 pass.** 3 of 6 cells had no trough samples and are not scorable.

## As pre-registered (samples every 200,000 events)

### SQLite speedtest1

| page | trough samples (of total) | mixed slabs | packed | random occ | scatter index | oracle slabs | site slabs | H1 | H2 |
|---|---|---|---|---|---|---|---|---|---|
| 4 KiB | 1 (3) | 1.0 | 1.0 | 1.0 | nan | 1.0 | 1.0 | yes | yes |
| 16 KiB | 1 (3) | 1.0 | 1.0 | 1.0 | nan | 1.0 | 1.0 | yes | yes |
| 64 KiB | 1 (3) | 1.0 | 1.0 | 1.0 | nan | 1.0 | 1.0 | yes | yes |

### GCC (cc1) compiling sqlite3.c

| page | trough samples (of total) | mixed slabs | packed | random occ | scatter index | oracle slabs | site slabs | H1 | H2 |
|---|---|---|---|---|---|---|---|---|---|
| 4 KiB | 0 | not scorable | | | | | | n/a | n/a |
| 16 KiB | 0 | not scorable | | | | | | n/a | n/a |
| 64 KiB | 0 | not scorable | | | | | | n/a | n/a |

## Declared deviation: SQLite with samples every 2,000 events

The SQLite trace has about 217,000 events, so the pre-registered sampling gives only two samples. This finer-sampled run is reported separately and not counted above.

### SQLite speedtest1, fine sampling

| page | trough samples (of total) | mixed slabs | packed | random occ | scatter index | oracle slabs | site slabs | H1 | H2 |
|---|---|---|---|---|---|---|---|---|---|
| 4 KiB | 26 (110) | 126.8 | 126.8 | 208.7 | 0.00 | 128.1 | 130.9 | NO | yes |
| 16 KiB | 26 (110) | 44.1 | 44.1 | 72.0 | 0.00 | 45.4 | 48.2 | NO | yes |
| 64 KiB | 26 (110) | 23.9 | 23.9 | 30.7 | 0.00 | 25.2 | 29.0 | yes | yes |

