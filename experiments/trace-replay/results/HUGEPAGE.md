# Huge-page results

Scored by `score_hugepage.py` against `HUGEPAGE_PREDICTIONS.md` (committed before the run).

**H1 (savings at 2 MiB >= savings at 4 KiB - 2 points): 5 of 12 traces.** **H2 (a real trace with < 10% savings at 4 KiB and >= 20% at 2 MiB): did not hold.**

| trace | scored samples | 4 KiB pages held, mixed -> oracle | savings at 4 KiB | 2 MiB regions held, mixed -> oracle | savings at 2 MiB | H1 |
|---|---|---|---|---|---|---|
| redis-deletes | 201 | 17411 -> 17702 | -1.7% | 36.3 -> 38.0 | -4.7% | NO |
| sqlite | 109 | 761 -> 765 | -0.6% | 3.1 -> 3.8 | -22.3% | NO |
| gcc | 201 | 4696 -> 4675 | 0.4% | 11.0 -> 10.0 | 8.8% | yes |
| redis-conn | 4 | 4308 -> 4315 | -0.2% | 11.0 -> 10.5 | 4.5% | yes |
| nginx | 39 | 2558 -> 2558 | -0.0% | 4.0 -> 4.9 | -23.7% | NO |
| python-batch (constructed) | 42 | 2092 -> 1193 | 43.0% | 22.0 -> 4.0 | 82.0% | yes |
| py-compileall | 245 | 2247 -> 2203 | 2.0% | 10.0 -> 11.1 | -10.6% | NO |
| py-zipfile | 203 | 1180 -> 1201 | -1.8% | 3.7 -> 4.7 | -25.5% | NO |
| git-gc | 206 | 2668 -> 2692 | -0.9% | 7.3 -> 7.6 | -4.9% | NO |
| jq | 239 | 37204 -> 37204 | -0.0% | 91.8 -> 91.9 | -0.1% | yes |
| redis-lists | 3 | 1320 -> 1324 | -0.3% | 4.3 -> 3.7 | 15.4% | yes |
| nginx-large | 50 | 2314 -> 2314 | 0.0% | 4.0 -> 5.0 | -24.0% | NO |
