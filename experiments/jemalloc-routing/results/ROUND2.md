# Round 2 results

Scored by `analyze_round2.py` against `PREDICTIONS-2.md`, committed before the runs. **30 of 37 cells pass.**

## R1. Burst footprint correction on new burst sizes: 24 of 27 pass

(The uncorrected round-1 rule, shown for comparison and not scored, would pass 13 of 27.)

| page | B | p | V | measured slabs | predicted (F') | uncorrected (F) | pass |
|---|---|---|---|---|---|---|---|
| 4 KiB | 4 | 0.25 | 389 | 107.7 | 109.3 | 109.2 | yes |
| 4 KiB | 4 | 0.5 | 804 | 220.7 | 214.1 | 213.0 | yes |
| 4 KiB | 4 | 1.0 | 1600 | 399.0 | 387.5 | 380.2 | yes |
| 4 KiB | 16 | 0.25 | 1555 | 180.2 | 173.4 | 172.0 | yes |
| 4 KiB | 16 | 0.5 | 3216 | 361.2 | 333.7 | 324.1 | yes |
| 4 KiB | 16 | 1.0 | 6400 | 664.2 | 597.8 | 543.8 | NO |
| 4 KiB | 32 | 0.25 | 3109 | 272.0 | 254.5 | 249.2 | yes |
| 4 KiB | 32 | 0.5 | 6432 | 551.3 | 483.6 | 448.8 | NO |
| 4 KiB | 32 | 1.0 | 12800 | 1025.8 | 866.4 | 699.1 | NO |
| 16 KiB | 4 | 0.25 | 389 | 85.3 | 84.4 | 84.1 | yes |
| 16 KiB | 4 | 0.5 | 804 | 146.5 | 146.1 | 143.6 | yes |
| 16 KiB | 4 | 1.0 | 1600 | 220.0 | 217.9 | 206.3 | yes |
| 16 KiB | 16 | 0.25 | 1555 | 103.5 | 97.7 | 95.9 | yes |
| 16 KiB | 16 | 0.5 | 3216 | 175.5 | 170.2 | 159.0 | yes |
| 16 KiB | 16 | 1.0 | 6400 | 275.2 | 267.2 | 218.9 | yes |
| 16 KiB | 32 | 0.25 | 3109 | 125.3 | 115.0 | 110.4 | yes |
| 16 KiB | 32 | 0.5 | 6432 | 220.8 | 202.3 | 176.3 | yes |
| 16 KiB | 32 | 1.0 | 12800 | 355.3 | 332.2 | 230.9 | yes |
| 64 KiB | 4 | 0.25 | 389 | 51.8 | 51.1 | 50.4 | yes |
| 64 KiB | 4 | 0.5 | 804 | 63.2 | 64.0 | 61.4 | yes |
| 64 KiB | 4 | 1.0 | 1600 | 69.0 | 70.0 | 63.9 | yes |
| 64 KiB | 16 | 0.25 | 1555 | 54.8 | 54.1 | 51.3 | yes |
| 64 KiB | 16 | 0.5 | 3216 | 70.8 | 71.9 | 61.8 | yes |
| 64 KiB | 16 | 1.0 | 6400 | 85.0 | 88.3 | 63.9 | yes |
| 64 KiB | 32 | 0.25 | 3109 | 59.5 | 58.1 | 52.5 | yes |
| 64 KiB | 32 | 0.5 | 6432 | 80.7 | 82.1 | 62.2 | yes |
| 64 KiB | 32 | 1.0 | 12800 | 106.7 | 111.8 | 63.9 | yes |

## R2a. All realistic settings, active-page difference: 5 of 6 pass

| page | p | mean V (trough) | measured difference (slabs) | predicted | pass |
|---|---|---|---|---|---|
| 4 KiB | 0.1 | 51 | 43.6 | 41.0 | yes |
| 4 KiB | 0.25 | 131 | 120.7 | 111.6 | yes |
| 4 KiB | 1.0 | 508 | 407.0 | 376.6 | yes |
| 64 KiB | 0.1 | 51 | 36.7 | 29.7 | yes |
| 64 KiB | 0.25 | 131 | 69.3 | 60.6 | NO |
| 64 KiB | 1.0 | 508 | 103.4 | 101.8 | yes |

## R2b. Resident-memory difference after purging: 1 of 4 pass

| page | p | resident difference (KiB) | active difference (KiB) | pass |
|---|---|---|---|---|
| 4 KiB | 1.0 | 1738 | 1593 | yes |
| 64 KiB | 0.1 | 2699 | 2347 | NO |
| 64 KiB | 0.25 | 2816 | 4437 | NO |
| 64 KiB | 1.0 | 4427 | 6613 | NO |
