# mimalloc results

Scored by `analyze.py` against `PREDICTIONS.md` (committed before the runs). **31 of 31 cells pass.**

| prediction | cell | V | measured | predicted | pass |
|---|---|---|---|---|---|
| M4 | exp lifetimes, p=0.01 | 1.9 | 1.4 | 1.4 | yes |
| M4 | exp lifetimes, p=0.05 | 13.0 | 10.2 | 10.2 | yes |
| M4 | exp lifetimes, p=0.1 | 26.2 | 19.3 | 19.4 | yes |
| M4 | exp lifetimes, p=0.25 | 78.8 | 40.2 | 41.5 | yes |
| M4 | exp lifetimes, p=1.0 | 297.1 | 64.0 | 62.6 | yes |
| M2 | isolated long-lived heap, p=0.01 | 3.7 | 1.0 | 1.0 | yes |
| M2 | isolated request heap (bound), p=0.01 | 3.7 | 0.0 | 1.0 | yes |
| M2 | isolated long-lived heap, p=0.025 | 9.8 | 1.0 | 1.0 | yes |
| M2 | isolated request heap (bound), p=0.025 | 9.8 | 0.0 | 1.0 | yes |
| M2 | isolated long-lived heap, p=0.05 | 20.5 | 1.0 | 1.0 | yes |
| M2 | isolated request heap (bound), p=0.05 | 20.5 | 0.0 | 1.0 | yes |
| M2 | isolated long-lived heap, p=0.1 | 39.0 | 1.0 | 1.0 | yes |
| M2 | isolated request heap (bound), p=0.1 | 39.0 | 0.0 | 1.0 | yes |
| M2 | isolated long-lived heap, p=0.25 | 98.3 | 1.0 | 1.0 | yes |
| M2 | isolated request heap (bound), p=0.25 | 98.3 | 0.0 | 1.0 | yes |
| M2 | isolated long-lived heap, p=0.5 | 204.2 | 1.0 | 1.0 | yes |
| M2 | isolated request heap (bound), p=0.5 | 204.2 | 0.0 | 1.0 | yes |
| M2 | isolated long-lived heap, p=1.0 | 400.0 | 2.0 | 2.0 | yes |
| M2 | isolated request heap (bound), p=1.0 | 400.0 | 0.0 | 1.0 | yes |
| M1 | mixed, p=0.01 | 3.7 | 3.7 | 3.6 | yes |
| M1 | mixed, p=0.025 | 9.8 | 9.2 | 9.2 | yes |
| M1 | mixed, p=0.05 | 20.5 | 17.5 | 17.7 | yes |
| M1 | mixed, p=0.1 | 39.0 | 28.6 | 29.4 | yes |
| M1 | mixed, p=0.25 | 98.3 | 49.1 | 50.5 | yes |
| M1 | mixed, p=0.5 | 204.2 | 61.8 | 61.6 | yes |
| M1 | mixed, p=1.0 | 400.0 | 65.6 | 64.1 | yes |
| M3 | RSS difference KiB, p=0.05 |  | 1088.8 | 1056.0 | yes |
| M3 | RSS difference KiB, p=0.1 |  | 1787.2 | 1766.4 | yes |
| M3 | RSS difference KiB, p=0.25 |  | 3090.8 | 3078.4 | yes |
| M3 | RSS difference KiB, p=0.5 |  | 3883.6 | 3891.2 | yes |
| M3 | RSS difference KiB, p=1.0 |  | 4071.2 | 4070.4 | yes |

## Exploratory: placement (no prediction)

| placement | p | V | retained pages | random-placement prediction |
|---|---|---|---|---|
| end | 0.01 | 3.0 | 3.0 | 3.0 |
| end | 0.05 | 20.2 | 20.2 | 17.4 |
| end | 0.1 | 39.5 | 39.5 | 29.7 |
| end | 0.25 | 100.0 | 65.0 | 50.9 |
| end | 1.0 | 400.0 | 66.0 | 64.1 |
| start | 0.01 | 3.0 | 1.0 | 3.0 |
| start | 0.05 | 20.2 | 1.0 | 17.4 |
| start | 0.1 | 39.5 | 1.0 | 29.7 |
| start | 0.25 | 100.0 | 1.0 | 50.9 |
| start | 1.0 | 400.0 | 2.0 | 64.1 |
