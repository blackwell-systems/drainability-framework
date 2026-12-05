# Linux SLUB results

30 runs; predictions in PREDICTIONS.md (committed before the runs).

| prediction | held | cells |
|---|---:|---:|
| S1 | 36 | 36 |
| S2 | 36 | 36 |
| S3 | 10 | 12 |
| S4 | 9 | 12 |
| S5 | 58 | 60 |
| S6 | 60 | 60 |

## Retained slabs (mean of runs, range) and amplification

| pattern | V | cache | predicted | measured mean | range | amplification | cached empty slabs |
|---|---:|---|---:|---:|---:|---:|---:|
| random | 250 | dentry | 244 | 245 | 244-246 | 20.6 | 7 max |
| random | 250 | shmem_inode_cache | 244 | 245 | 244-246 | 19.6 | 12 max |
| random | 1000 | dentry | 910 | 909 | 907-913 | 19.1 | 8 max |
| random | 1000 | shmem_inode_cache | 915 | 914 | 909-916 | 18.3 | 11 max |
| random | 2500 | dentry | 1986 | 1982 | 1968-1992 | 16.6 | 4 max |
| random | 2500 | shmem_inode_cache | 2008 | 1997 | 1985-2016 | 16.0 | 8 max |
| random | 5000 | dentry | 3205 | 3220 | 3191-3251 | 13.5 | 5 max |
| random | 5000 | shmem_inode_cache | 3272 | 3286 | 3270-3310 | 13.1 | 6 max |
| random | 10000 | dentry | 4389 | 4401 | 4390-4413 | 9.2 | 1 max |
| random | 10000 | shmem_inode_cache | 4541 | 4538 | 4525-4546 | 9.1 | 2 max |
| random | 21000 | dentry | 4954 | 4954 | 4949-4961 | 5.0 | 0 max |
| random | 21000 | shmem_inode_cache | 5189 | 5191 | 5185-5198 | 4.9 | 1 max |
| packed | 1000 | dentry | 48 | 47 | 45-49 | 1.0 | 14 max |
| packed | 1000 | shmem_inode_cache | 50 | 50 | 50-50 | 1.0 | 10 max |
| packed | 5000 | dentry | 239 | 237 | 236-238 | 1.0 | 15 max |
| packed | 5000 | shmem_inode_cache | 250 | 250 | 250-250 | 1.0 | 8 max |
| stride | 1000 | dentry | 1000 | 997 | 996-998 | 20.9 | 7 max |
| stride | 1000 | shmem_inode_cache | 1000 | 999 | 999-999 | 20.0 | 7 max |
| stride | 5000 | dentry | 5000 | 4997 | 4996-4998 | 21.0 | 2 max |
| stride | 5000 | shmem_inode_cache | 5000 | 4999 | 4999-4999 | 20.0 | 1 max |

## Misses

- S5: random V=5000 dentry seed=1: survivors 5473 vs 5000
- S3: packed V=1000 dentry seed=1: 45 vs 48
- S3: packed V=5000 dentry seed=2: 236 vs 239
- S4: stride V=5000 dentry seed=2: 4997 vs 5000
- S5: packed V=1000 dentry seed=3: survivors 954 vs 1000
- S4: stride V=1000 dentry seed=3: 996 vs 1000
- S4: stride V=5000 dentry seed=3: 4996 vs 5000
