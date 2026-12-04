# Robustness results

Scored by `analyze_robustness.py` against the rules in `PREDICTIONS.md`. Retained slabs are means over the trough window and over seeds; V is the mean live long-lived count.

**Overall: 206 of 213 cells pass.**

## C0. Baseline (current binary, 5 seeds): 42 of 42 cells pass

| page | routing / quantity | p | V | measured | predicted | pass |
|---|---|---|---|---|---|---|
| 4 KiB | mixed | 0.01 | 3.7 | 3.6 | 3.7 | yes |
| 4 KiB | mixed | 0.025 | 7.5 | 7.4 | 7.5 | yes |
| 4 KiB | mixed | 0.05 | 20.6 | 20.3 | 20.4 | yes |
| 4 KiB | mixed | 0.1 | 41.2 | 40.3 | 40.4 | yes |
| 4 KiB | mixed | 0.25 | 100.2 | 95.2 | 95.5 | yes |
| 4 KiB | mixed | 0.5 | 204.1 | 187.3 | 185.1 | yes |
| 4 KiB | mixed | 1.0 | 400.0 | 334.9 | 331.3 | yes |
| 16 KiB | mixed | 0.01 | 3.7 | 3.6 | 3.7 | yes |
| 16 KiB | mixed | 0.025 | 7.5 | 7.4 | 7.4 | yes |
| 16 KiB | mixed | 0.05 | 20.6 | 19.4 | 19.8 | yes |
| 16 KiB | mixed | 0.1 | 41.2 | 38.3 | 38.1 | yes |
| 16 KiB | mixed | 0.25 | 100.2 | 84.0 | 83.0 | yes |
| 16 KiB | mixed | 0.5 | 204.1 | 140.6 | 140.8 | yes |
| 16 KiB | mixed | 1.0 | 400.0 | 205.7 | 202.5 | yes |
| 64 KiB | mixed | 0.01 | 3.7 | 3.5 | 3.6 | yes |
| 64 KiB | mixed | 0.025 | 7.5 | 7.1 | 7.1 | yes |
| 64 KiB | mixed | 0.05 | 20.6 | 17.0 | 17.7 | yes |
| 64 KiB | mixed | 0.1 | 41.2 | 31.0 | 30.5 | yes |
| 64 KiB | mixed | 0.25 | 100.2 | 51.8 | 50.8 | yes |
| 64 KiB | mixed | 0.5 | 204.1 | 60.9 | 61.4 | yes |
| 64 KiB | mixed | 1.0 | 400.0 | 65.2 | 63.9 | yes |
| 4 KiB | isolated | 0.01 | 3.7 | 0.9 | 1.0 | yes |
| 4 KiB | isolated | 0.025 | 7.5 | 1.0 | 1.0 | yes |
| 4 KiB | isolated | 0.05 | 20.6 | 1.9 | 2.0 | yes |
| 4 KiB | isolated | 0.1 | 41.2 | 3.0 | 3.0 | yes |
| 4 KiB | isolated | 0.25 | 100.2 | 6.7 | 6.6 | yes |
| 4 KiB | isolated | 0.5 | 204.1 | 13.2 | 13.2 | yes |
| 4 KiB | isolated | 1.0 | 400.0 | 25.0 | 25.0 | yes |
| 16 KiB | isolated | 0.01 | 3.7 | 0.9 | 1.0 | yes |
| 16 KiB | isolated | 0.025 | 7.5 | 1.0 | 1.0 | yes |
| 16 KiB | isolated | 0.05 | 20.6 | 1.0 | 1.0 | yes |
| 16 KiB | isolated | 0.1 | 41.2 | 1.0 | 1.0 | yes |
| 16 KiB | isolated | 0.25 | 100.2 | 2.0 | 2.0 | yes |
| 16 KiB | isolated | 0.5 | 204.1 | 3.9 | 4.0 | yes |
| 16 KiB | isolated | 1.0 | 400.0 | 7.0 | 7.0 | yes |
| 64 KiB | isolated | 0.01 | 3.7 | 0.9 | 1.0 | yes |
| 64 KiB | isolated | 0.025 | 7.5 | 1.0 | 1.0 | yes |
| 64 KiB | isolated | 0.05 | 20.6 | 1.0 | 1.0 | yes |
| 64 KiB | isolated | 0.1 | 41.2 | 1.0 | 1.0 | yes |
| 64 KiB | isolated | 0.25 | 100.2 | 1.0 | 1.0 | yes |
| 64 KiB | isolated | 0.5 | 204.1 | 1.0 | 1.0 | yes |
| 64 KiB | isolated | 1.0 | 400.0 | 2.0 | 2.0 | yes |

## C1. Thread cache on: 42 of 45 cells pass

| page | routing / quantity | p | V | measured | predicted | pass |
|---|---|---|---|---|---|---|
| 4 KiB | mixed | 0.01 | 3.7 | 5.3 | 3.7 | yes |
| 4 KiB | mixed | 0.05 | 20.6 | 21.0 | 20.4 | yes |
| 4 KiB | mixed | 0.1 | 41.2 | 41.1 | 40.4 | yes |
| 4 KiB | mixed | 0.25 | 100.2 | 96.0 | 95.5 | yes |
| 4 KiB | mixed | 1.0 | 400.0 | 335.2 | 331.3 | NO |
| 16 KiB | mixed | 0.01 | 3.7 | 6.6 | 3.7 | yes |
| 16 KiB | mixed | 0.05 | 20.6 | 22.5 | 19.8 | yes |
| 16 KiB | mixed | 0.1 | 41.2 | 40.7 | 38.1 | yes |
| 16 KiB | mixed | 0.25 | 100.2 | 86.5 | 83.0 | NO |
| 16 KiB | mixed | 1.0 | 400.0 | 209.2 | 202.5 | NO |
| 64 KiB | mixed | 0.01 | 3.7 | 5.5 | 3.6 | yes |
| 64 KiB | mixed | 0.05 | 20.6 | 19.2 | 17.7 | yes |
| 64 KiB | mixed | 0.1 | 41.2 | 32.7 | 30.5 | yes |
| 64 KiB | mixed | 0.25 | 100.2 | 53.6 | 50.8 | yes |
| 64 KiB | mixed | 1.0 | 400.0 | 65.8 | 63.9 | yes |
| 4 KiB | isolated | 0.01 | 3.7 | 1.0 | 1.0 | yes |
| 4 KiB | isolated | 0.05 | 20.6 | 2.0 | 2.0 | yes |
| 4 KiB | isolated | 0.1 | 41.2 | 3.0 | 3.0 | yes |
| 4 KiB | isolated | 0.25 | 100.2 | 6.7 | 6.6 | yes |
| 4 KiB | isolated | 1.0 | 400.0 | 25.0 | 25.0 | yes |
| 16 KiB | isolated | 0.01 | 3.7 | 1.0 | 1.0 | yes |
| 16 KiB | isolated | 0.05 | 20.6 | 1.0 | 1.0 | yes |
| 16 KiB | isolated | 0.1 | 41.2 | 1.0 | 1.0 | yes |
| 16 KiB | isolated | 0.25 | 100.2 | 2.0 | 2.0 | yes |
| 16 KiB | isolated | 1.0 | 400.0 | 7.0 | 7.0 | yes |
| 64 KiB | isolated | 0.01 | 3.7 | 1.0 | 1.0 | yes |
| 64 KiB | isolated | 0.05 | 20.6 | 1.0 | 1.0 | yes |
| 64 KiB | isolated | 0.1 | 41.2 | 1.0 | 1.0 | yes |
| 64 KiB | isolated | 0.25 | 100.2 | 1.0 | 1.0 | yes |
| 64 KiB | isolated | 1.0 | 400.0 | 2.0 | 2.0 | yes |
| 4 KiB | isolated (request arena, bound) | 0.01 | 3.7 | 2.0 | 3.0 | yes |
| 4 KiB | isolated (request arena, bound) | 0.05 | 20.6 | 2.0 | 3.0 | yes |
| 4 KiB | isolated (request arena, bound) | 0.1 | 41.2 | 2.0 | 3.0 | yes |
| 4 KiB | isolated (request arena, bound) | 0.25 | 100.2 | 2.0 | 3.0 | yes |
| 4 KiB | isolated (request arena, bound) | 1.0 | 400.0 | 2.0 | 3.0 | yes |
| 16 KiB | isolated (request arena, bound) | 0.01 | 3.7 | 2.0 | 3.0 | yes |
| 16 KiB | isolated (request arena, bound) | 0.05 | 20.6 | 2.0 | 3.0 | yes |
| 16 KiB | isolated (request arena, bound) | 0.1 | 41.2 | 2.0 | 3.0 | yes |
| 16 KiB | isolated (request arena, bound) | 0.25 | 100.2 | 2.0 | 3.0 | yes |
| 16 KiB | isolated (request arena, bound) | 1.0 | 400.0 | 2.0 | 3.0 | yes |
| 64 KiB | isolated (request arena, bound) | 0.01 | 3.7 | 1.0 | 3.0 | yes |
| 64 KiB | isolated (request arena, bound) | 0.05 | 20.6 | 1.0 | 3.0 | yes |
| 64 KiB | isolated (request arena, bound) | 0.1 | 41.2 | 1.0 | 3.0 | yes |
| 64 KiB | isolated (request arena, bound) | 0.25 | 100.2 | 1.0 | 3.0 | yes |
| 64 KiB | isolated (request arena, bound) | 1.0 | 400.0 | 1.0 | 3.0 | yes |

## C2. Default purging with background thread: 5 of 6 cells pass

| page | routing / quantity | p | V | measured | predicted | pass |
|---|---|---|---|---|---|---|
| 4 KiB | mixed (active slabs) | 0.1 | 41.5 | 40.5 | 40.7 | yes |
| 64 KiB | mixed (active slabs) | 0.1 | 41.5 | 31.7 | 30.7 | yes |
| 4 KiB | dRes before pause / dA | 0.1 |  | -0.11 | 0.25 | yes |
| 4 KiB | dRes after pause / dA | 0.1 |  | 2.77 | 1.00 | NO |
| 64 KiB | dRes before pause / dA | 0.1 |  | -0.10 | 0.25 | yes |
| 64 KiB | dRes after pause / dA | 0.1 |  | 0.88 | 1.00 | yes |

## C3. Two threads: 30 of 30 cells pass

| page | routing / quantity | p | V | measured | predicted | pass |
|---|---|---|---|---|---|---|
| 4 KiB | mixed | 0.01 | 8.0 | 7.8 | 8.0 | yes |
| 4 KiB | mixed | 0.05 | 41.8 | 41.5 | 41.4 | yes |
| 4 KiB | mixed | 0.1 | 79.7 | 78.2 | 78.2 | yes |
| 4 KiB | mixed | 0.25 | 200.2 | 189.2 | 190.8 | yes |
| 4 KiB | mixed | 1.0 | 800.0 | 670.5 | 662.5 | yes |
| 16 KiB | mixed | 0.01 | 8.0 | 7.8 | 8.0 | yes |
| 16 KiB | mixed | 0.05 | 41.8 | 39.7 | 40.2 | yes |
| 16 KiB | mixed | 0.1 | 79.7 | 73.2 | 73.9 | yes |
| 16 KiB | mixed | 0.25 | 200.2 | 167.0 | 165.9 | yes |
| 16 KiB | mixed | 1.0 | 800.0 | 414.0 | 405.0 | yes |
| 64 KiB | mixed | 0.01 | 8.0 | 7.8 | 7.8 | yes |
| 64 KiB | mixed | 0.05 | 41.8 | 34.0 | 35.9 | yes |
| 64 KiB | mixed | 0.1 | 79.7 | 61.0 | 59.6 | yes |
| 64 KiB | mixed | 0.25 | 200.2 | 102.2 | 101.5 | yes |
| 64 KiB | mixed | 1.0 | 800.0 | 130.7 | 127.8 | yes |
| 4 KiB | isolated | 0.01 | 8.0 | 1.8 | 2.0 | yes |
| 4 KiB | isolated | 0.05 | 41.8 | 3.7 | 4.0 | yes |
| 4 KiB | isolated | 0.1 | 79.7 | 6.0 | 6.0 | yes |
| 4 KiB | isolated | 0.25 | 200.2 | 13.5 | 14.0 | yes |
| 4 KiB | isolated | 1.0 | 800.0 | 50.0 | 50.0 | yes |
| 16 KiB | isolated | 0.01 | 8.0 | 1.8 | 2.0 | yes |
| 16 KiB | isolated | 0.05 | 41.8 | 2.0 | 2.0 | yes |
| 16 KiB | isolated | 0.1 | 79.7 | 2.0 | 2.0 | yes |
| 16 KiB | isolated | 0.25 | 200.2 | 4.0 | 4.0 | yes |
| 16 KiB | isolated | 1.0 | 800.0 | 14.0 | 14.0 | yes |
| 64 KiB | isolated | 0.01 | 8.0 | 1.8 | 2.0 | yes |
| 64 KiB | isolated | 0.05 | 41.8 | 2.0 | 2.0 | yes |
| 64 KiB | isolated | 0.1 | 79.7 | 2.0 | 2.0 | yes |
| 64 KiB | isolated | 0.25 | 200.2 | 2.0 | 2.0 | yes |
| 64 KiB | isolated | 1.0 | 800.0 | 4.0 | 4.0 | yes |

## C4. Placement of long-lived objects: 42 of 45 cells pass

| page | routing / quantity | p | V | measured | predicted | pass |
|---|---|---|---|---|---|---|
| 4 KiB | mixed, start (bound) | 0.01 | 4.8 | 1.0 | 3.0 | yes |
| 4 KiB | mixed, start (bound) | 0.05 | 22.2 | 2.0 | 4.0 | yes |
| 4 KiB | mixed, start (bound) | 0.1 | 41.8 | 3.2 | 5.0 | yes |
| 4 KiB | mixed, start (bound) | 0.25 | 98.2 | 6.5 | 8.7 | yes |
| 4 KiB | mixed, start (bound) | 1.0 | 400.0 | 25.0 | 27.0 | yes |
| 16 KiB | mixed, start (bound) | 0.01 | 4.8 | 1.0 | 3.0 | yes |
| 16 KiB | mixed, start (bound) | 0.05 | 22.2 | 1.0 | 3.0 | yes |
| 16 KiB | mixed, start (bound) | 0.1 | 41.8 | 1.0 | 3.0 | yes |
| 16 KiB | mixed, start (bound) | 0.25 | 98.2 | 2.0 | 4.0 | yes |
| 16 KiB | mixed, start (bound) | 1.0 | 400.0 | 7.0 | 9.0 | yes |
| 64 KiB | mixed, start (bound) | 0.01 | 4.8 | 1.0 | 3.0 | yes |
| 64 KiB | mixed, start (bound) | 0.05 | 22.2 | 1.0 | 3.0 | yes |
| 64 KiB | mixed, start (bound) | 0.1 | 41.8 | 1.0 | 3.0 | yes |
| 64 KiB | mixed, start (bound) | 0.25 | 98.2 | 1.0 | 3.0 | yes |
| 64 KiB | mixed, start (bound) | 1.0 | 400.0 | 2.0 | 4.0 | yes |
| 4 KiB | mixed, end | 0.01 | 4.8 | 4.8 | 4.8 | yes |
| 4 KiB | mixed, end | 0.05 | 22.2 | 22.2 | 22.2 | yes |
| 4 KiB | mixed, end | 0.1 | 41.8 | 41.8 | 41.8 | yes |
| 4 KiB | mixed, end | 0.25 | 98.2 | 98.2 | 98.2 | yes |
| 4 KiB | mixed, end | 1.0 | 400.0 | 400.0 | 400.0 | yes |
| 16 KiB | mixed, end | 0.01 | 4.8 | 4.8 | 4.8 | yes |
| 16 KiB | mixed, end | 0.05 | 22.2 | 22.2 | 22.2 | yes |
| 16 KiB | mixed, end | 0.1 | 41.8 | 41.8 | 41.8 | yes |
| 16 KiB | mixed, end | 0.25 | 98.2 | 98.2 | 98.2 | yes |
| 16 KiB | mixed, end | 1.0 | 400.0 | 263.0 | 261.0 | yes |
| 64 KiB | mixed, end | 0.01 | 4.8 | 4.8 | 4.8 | yes |
| 64 KiB | mixed, end | 0.05 | 22.2 | 22.2 | 22.2 | yes |
| 64 KiB | mixed, end | 0.1 | 41.8 | 41.8 | 41.8 | yes |
| 64 KiB | mixed, end | 0.25 | 98.2 | 65.0 | 65.0 | yes |
| 64 KiB | mixed, end | 1.0 | 400.0 | 66.0 | 65.0 | yes |
| 4 KiB | mixed, burst | 0.01 | 28.0 | 5.7 | 5.0 | yes |
| 4 KiB | mixed, burst | 0.05 | 153.3 | 27.5 | 27.2 | yes |
| 4 KiB | mixed, burst | 0.1 | 332.0 | 56.2 | 58.0 | yes |
| 4 KiB | mixed, burst | 0.25 | 777.3 | 132.5 | 130.6 | yes |
| 4 KiB | mixed, burst | 1.0 | 3200.0 | 487.0 | 440.1 | NO |
| 16 KiB | mixed, burst | 0.01 | 28.0 | 4.2 | 3.9 | yes |
| 16 KiB | mixed, burst | 0.05 | 153.3 | 20.0 | 20.4 | yes |
| 16 KiB | mixed, burst | 0.1 | 332.0 | 42.2 | 42.2 | yes |
| 16 KiB | mixed, burst | 0.25 | 777.3 | 91.5 | 88.1 | yes |
| 16 KiB | mixed, burst | 1.0 | 3200.0 | 237.2 | 210.9 | NO |
| 64 KiB | mixed, burst | 0.01 | 28.0 | 3.5 | 3.5 | yes |
| 64 KiB | mixed, burst | 0.05 | 153.3 | 16.0 | 17.1 | yes |
| 64 KiB | mixed, burst | 0.1 | 332.0 | 32.5 | 31.3 | yes |
| 64 KiB | mixed, burst | 0.25 | 777.3 | 52.7 | 50.7 | yes |
| 64 KiB | mixed, burst | 1.0 | 3200.0 | 73.8 | 63.9 | NO |

## C5. Four size classes: 30 of 30 cells pass

| page | routing / quantity | p | V | measured | predicted | pass |
|---|---|---|---|---|---|---|
| 4 KiB | mixed | 0.01 | 3.8 | 3.8 | 3.8 | yes |
| 4 KiB | mixed | 0.05 | 16.2 | 15.0 | 15.8 | yes |
| 4 KiB | mixed | 0.1 | 37.7 | 36.7 | 36.6 | yes |
| 4 KiB | mixed | 0.25 | 98.7 | 90.0 | 90.9 | yes |
| 4 KiB | mixed | 1.0 | 400.0 | 299.2 | 292.9 | yes |
| 16 KiB | mixed | 0.01 | 3.8 | 3.7 | 3.8 | yes |
| 16 KiB | mixed | 0.05 | 16.2 | 14.0 | 14.8 | yes |
| 16 KiB | mixed | 0.1 | 37.7 | 34.2 | 33.7 | yes |
| 16 KiB | mixed | 0.25 | 98.7 | 70.5 | 73.6 | yes |
| 16 KiB | mixed | 1.0 | 400.0 | 168.3 | 165.7 | yes |
| 64 KiB | mixed | 0.01 | 3.8 | 3.5 | 3.7 | yes |
| 64 KiB | mixed | 0.05 | 16.2 | 11.7 | 11.9 | yes |
| 64 KiB | mixed | 0.1 | 37.7 | 25.8 | 25.6 | yes |
| 64 KiB | mixed | 0.25 | 98.7 | 41.0 | 42.2 | yes |
| 64 KiB | mixed | 1.0 | 400.0 | 60.7 | 58.5 | yes |
| 4 KiB | isolated | 0.01 | 3.8 | 2.3 | 3.3 | yes |
| 4 KiB | isolated | 0.05 | 16.2 | 4.0 | 4.0 | yes |
| 4 KiB | isolated | 0.1 | 37.7 | 4.7 | 5.0 | yes |
| 4 KiB | isolated | 0.25 | 98.7 | 7.7 | 7.7 | yes |
| 4 KiB | isolated | 1.0 | 400.0 | 25.0 | 25.0 | yes |
| 16 KiB | isolated | 0.01 | 3.8 | 2.3 | 3.3 | yes |
| 16 KiB | isolated | 0.05 | 16.2 | 4.0 | 4.0 | yes |
| 16 KiB | isolated | 0.1 | 37.7 | 4.0 | 4.0 | yes |
| 16 KiB | isolated | 0.25 | 98.7 | 4.3 | 4.0 | yes |
| 16 KiB | isolated | 1.0 | 400.0 | 7.3 | 7.7 | yes |
| 64 KiB | isolated | 0.01 | 3.8 | 2.3 | 3.3 | yes |
| 64 KiB | isolated | 0.05 | 16.2 | 4.0 | 4.0 | yes |
| 64 KiB | isolated | 0.1 | 37.7 | 4.0 | 4.0 | yes |
| 64 KiB | isolated | 0.25 | 98.7 | 4.0 | 4.0 | yes |
| 64 KiB | isolated | 1.0 | 400.0 | 4.0 | 4.0 | yes |

## C6. Exponential lifetimes: 15 of 15 cells pass

| page | routing / quantity | p | V | measured | predicted | pass |
|---|---|---|---|---|---|---|
| 4 KiB | mixed, exp lifetimes (all trough samples) | 0.01 | 3.1 | 2.9 | 2.9 | yes |
| 4 KiB | mixed, exp lifetimes (all trough samples) | 0.05 | 12.8 | 11.0 | 11.1 | yes |
| 4 KiB | mixed, exp lifetimes (all trough samples) | 0.1 | 27.5 | 22.9 | 22.9 | yes |
| 4 KiB | mixed, exp lifetimes (all trough samples) | 0.25 | 69.5 | 57.4 | 57.6 | yes |
| 4 KiB | mixed, exp lifetimes (all trough samples) | 1.0 | 295.5 | 226.8 | 222.8 | yes |
| 16 KiB | mixed, exp lifetimes (all trough samples) | 0.01 | 3.1 | 2.9 | 2.8 | yes |
| 16 KiB | mixed, exp lifetimes (all trough samples) | 0.05 | 12.8 | 10.4 | 10.9 | yes |
| 16 KiB | mixed, exp lifetimes (all trough samples) | 0.1 | 27.5 | 22.4 | 22.1 | yes |
| 16 KiB | mixed, exp lifetimes (all trough samples) | 0.25 | 69.5 | 52.4 | 52.8 | yes |
| 16 KiB | mixed, exp lifetimes (all trough samples) | 1.0 | 295.5 | 160.2 | 158.5 | yes |
| 64 KiB | mixed, exp lifetimes (all trough samples) | 0.01 | 3.1 | 2.9 | 2.8 | yes |
| 64 KiB | mixed, exp lifetimes (all trough samples) | 0.05 | 12.8 | 9.7 | 10.2 | yes |
| 64 KiB | mixed, exp lifetimes (all trough samples) | 0.1 | 27.5 | 20.0 | 19.3 | yes |
| 64 KiB | mixed, exp lifetimes (all trough samples) | 0.25 | 69.5 | 38.7 | 38.3 | yes |
| 64 KiB | mixed, exp lifetimes (all trough samples) | 1.0 | 295.5 | 63.6 | 62.3 | yes |

