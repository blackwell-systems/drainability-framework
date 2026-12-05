# Linux SLUB: retention in the kernel's slab allocator

Tests the paper's occupancy estimate and retention bounds on the Linux kernel's
SLUB allocator, measured through the kernel's own slab counters
(`/sys/kernel/slab/<cache>/{slabs,objects}`, the data behind `/proc/slabinfo`).

Each file created on tmpfs allocates one dentry (192 B, 21 per 4 KiB slab) and
one inode (`shmem_inode_cache`, 792 B, 20 per 16 KiB slab). The experiment
creates 105,000 files, deletes all but V, drops the dentry and inode caches,
shrinks both caches so SLUB discards empty slabs, and counts the slabs still
held. See `PREDICTIONS.md` for the method and the predictions, committed before
the runs.

## Result

209 of 216 cells passed (`results/RESULTS.md`). With random survivors, retained
slabs matched Yao's formula within 2% and the paper's Cardenas estimate within
3% in all 72 cells; packed survivors occupied ceil(V/C) slabs and one survivor
per slab held every slab. The seven failures were all in the dentry cache,
which other processes share: packed and one-per-slab counts 3 to 4 slabs below
a bound the test files cannot violate, and two survivor counts off by 473 and
46 objects, from other processes' dentries changing during the run. The inode
cache passed every cell.

## Running

Needs Docker with a Linux kernel that allows privileged containers (the run
mounts tmpfs, writes `/proc/sys/vm/drop_caches` and `/sys/kernel/slab/*/shrink`).

```sh
./run.sh                 # 30 runs, about 30 minutes; writes results/runs.jsonl
python3 analyze.py       # scores the runs; writes results/RESULTS.md
python3 predict.py       # prints the prediction table
```

Recorded on Linux 6.8.0-117-generic (Ubuntu), aarch64, 2 CPUs, 4 KiB pages.

Note: `PREDICTIONS.md` (pre-registered, left unchanged) calls ceil(V/C) "the lower
bound of Theorem 1"; in the paper it is Theorem 3.
