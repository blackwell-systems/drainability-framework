# Round 3 results

Scored by `analyze_round3.py` against `PREDICTIONS-3.md`, committed before the runs. **10 of 15 cells pass.**

## P1. Occupancy of the active-page difference: 4 of 9 pass

| page | p | mean V | measured (slabs) | predicted | pass |
|---|---|---|---|---|---|
| 4 KiB | 0.1 | 42 | 26.7 | 33.2 | NO |
| 4 KiB | 0.25 | 124 | 108.4 | 105.9 | yes |
| 4 KiB | 1.0 | 478 | 381.2 | 360.4 | yes |
| 16 KiB | 0.1 | 42 | 35.1 | 31.1 | NO |
| 16 KiB | 0.25 | 124 | 107.5 | 93.5 | NO |
| 16 KiB | 1.0 | 478 | 277.6 | 246.9 | NO |
| 64 KiB | 0.1 | 42 | 25.3 | 24.4 | yes |
| 64 KiB | 0.25 | 124 | 64.1 | 58.6 | NO |
| 64 KiB | 1.0 | 478 | 106.1 | 101.0 | yes |

## P2. Kernel RSS difference vs active-page difference: 6 of 6 pass

| page | p | RSS difference (KiB) | active difference (KiB) | pass |
|---|---|---|---|---|
| 4 KiB | 1.0 | 1396 | 1525 | yes |
| 16 KiB | 0.25 | 1492 | 1720 | yes |
| 16 KiB | 1.0 | 4211 | 4442 | yes |
| 64 KiB | 0.1 | 2111 | 1620 | yes |
| 64 KiB | 0.25 | 4572 | 4105 | yes |
| 64 KiB | 1.0 | 7142 | 6793 | yes |
