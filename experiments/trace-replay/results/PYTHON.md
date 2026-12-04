# Round 3 results: Python parse-big-keep-small

Scored by `score_python.py` against `PREDICTIONS-3.md`, committed before the main trace was recorded.

**P1: 3 of 3 pass; P2: 3 of 3 pass; P3: 3 of 3 pass; P4: 0 of 3 pass. Overall 9 of 12.**

| page | trough samples | mixed slabs | packed | random | scatter | oracle slabs | site slabs | record classes | record-class slabs, mixed -> site | total savings (site) | P4 predicted / measured savings | P1 | P2 | P3 | P4 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 4 KiB | 42 | 1207.4 | 438.0 | 5613.1 | 0.15 | 450.2 | 561.2 | [64] | 832.2 -> 167.8 (80%) | 53.5% | 2734.4 / 646.1 | yes | yes | yes | NO |
| 16 KiB | 42 | 780.0 | 148.4 | 1873.2 | 0.37 | 157.0 | 230.3 | [64] | 647.1 -> 72.7 (89%) | 70.5% | 344.5 / 549.8 | yes | yes | yes | NO |
| 64 KiB | 42 | 302.8 | 60.8 | 555.3 | 0.49 | 67.9 | 111.9 | [64] | 246.0 -> 29.5 (88%) | 63.0% | 6.4 / 190.9 | yes | yes | yes | NO |
