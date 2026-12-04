# Server trace results (round 2)

Scored by `score_servers.py` against `PREDICTIONS-2.md`, committed before the main traces were recorded.
**P1: 6 of 6 pass; P2: 0 of 3 pass; P3: 3 of 3 pass; P4: 0 of 3 pass. Overall 9 of 15.**


## Redis with client connections

| page | trough samples | mixed slabs | packed | random | scatter | oracle slabs | site slabs | savings (site) | P1 | P2 | P4 predicted savings | P4 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 4 KiB | 4 | 1824.0 | 1824.0 | 1988.9 | 0.00 | 1827.5 | 1836.0 | -0.7% | yes | NO | 151.9 slabs (measured -12.0) | NO |
| 16 KiB | 4 | 475.5 | 475.5 | 530.4 | 0.00 | 479.0 | 489.5 | -2.9% | yes | NO | 40.4 slabs (measured -14.0) | NO |
| 64 KiB | 4 | 138.5 | 138.5 | 155.2 | 0.00 | 142.0 | 152.5 | -10.1% | yes | NO | 2.2 slabs (measured -14.0) | NO |

## nginx (control)

| page | trough samples | mixed slabs | packed | random | scatter | oracle slabs | site slabs | savings (site) | P1 | P3 |
|---|---|---|---|---|---|---|---|---|---|---|
| 4 KiB | 39 | 250.3 | 250.3 | 252.9 | 0.00 | 250.3 | 250.3 | 0.0% | yes | yes |
| 16 KiB | 39 | 65.5 | 65.5 | 66.1 | 0.00 | 65.5 | 65.5 | 0.0% | yes | yes |
| 64 KiB | 39 | 19.3 | 19.3 | 19.4 | 0.00 | 19.3 | 19.3 | 0.0% | yes | yes |

