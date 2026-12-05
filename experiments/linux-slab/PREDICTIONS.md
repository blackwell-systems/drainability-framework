# Linux SLUB predictions: retention in the kernel's own slab allocator

Committed before the scored runs. The paper's experiments use user-space
allocators (jemalloc, mimalloc). This tests the same predictions on the Linux
kernel's SLUB allocator, measured through the kernel's own interfaces
(`/sys/kernel/slab/<cache>/{slabs,objects}`, the data behind `/proc/slabinfo`).

## System

Linux 6.8.0-117-generic (Ubuntu), aarch64, 2 CPUs, 4 KiB pages, in a privileged
container. Two caches, both unmerged (`aliases=0`):

| cache | object size | objects per slab (c) | slab size | min_partial | cpu_partial |
|---|---:|---:|---:|---:|---:|
| `dentry` | 192 B | 21 | 4 KiB (order 0) | 5 | 120 objects |
| `shmem_inode_cache` | 792 B | 20 | 16 KiB (order 2) | 5 | 52 objects |

## Method (`slabexp.py`)

Each file created on tmpfs allocates one dentry and one inode; deleting it frees
both (after an RCU grace period). The process is pinned to CPU 0.

1. Mount a fresh tmpfs. Drop dentry and inode caches (`drop_caches=2`) and
   shrink both caches (`/sys/kernel/slab/<cache>/shrink`, which discards empty
   slabs).
2. Create 30,000 padding files, which fill partially used slabs, so that test
   objects go to fresh slabs. Drop and shrink again; record the baseline.
3. Create N = 105,000 test files in order: F = 5,000 dentry slabs and 5,250
   inode slabs.
4. Delete all but V test files. Survivors: `random` (uniform, seeded), `packed`
   (the first V created), or `stride` (every 21st file, so no two survivors
   share a slab in either cache).
5. Wait 3 s and record (`freed`: includes empty slabs SLUB keeps cached).
6. Drop and shrink; record (`shrunk`).

Retained slabs = `shrunk.slabs - base.slabs`. Grid: random V in {250, 1000,
2500, 5000, 10000, 21000}; packed and stride V in {1000, 5000}; 3 repetitions
(random seeds 1, 2, 3): 30 runs, each measuring both caches.

## Predicted retained slabs (`predict.py`)

Random survivors: Yao's formula, exact for survivors drawn without replacement;
Cardenas's estimate, which the paper uses, in parentheses. Packed: ceil(V/c),
the lower bound of Theorem 1. Stride: V, the upper bound min(V, F).

| pattern | V | dentry: predicted (Cardenas) | inode: predicted (Cardenas) | amplification, dentry/inode |
|---|---:|---:|---:|---:|
| random | 250 | 244 (244) | 244 (244) | 20.5 / 19.6 |
| random | 1000 | 910 (906) | 915 (911) | 19.1 / 18.3 |
| random | 2500 | 1986 (1967) | 2008 (1989) | 16.7 / 16.1 |
| random | 5000 | 3205 (3161) | 3272 (3225) | 13.5 / 13.1 |
| random | 10000 | 4389 (4323) | 4541 (4469) | 9.2 / 9.1 |
| random | 21000 | 4954 (4925) | 5189 (5154) | 5.0 / 4.9 |
| packed | 1000 | 48 | 50 | 1.0 / 1.0 |
| packed | 5000 | 239 | 250 | 1.0 / 1.0 |
| stride | 1000 | 1000 | 1000 | 21.0 / 20.0 |
| stride | 5000 | 5000 | 5000 | 21.0 / 20.0 |

Amplification = retained slab capacity / survivors = retained slabs x c / V.

## Predictions

- **S1 (occupancy, Yao):** random runs: |retained - Yao| <= max(2% of Yao, 10
  slabs). 36 cells (6 V x 2 caches x 3 runs).
- **S2 (occupancy, the paper's Cardenas estimate):** random runs:
  |retained - Cardenas| <= max(3% of Cardenas, 10 slabs). 36 cells.
- **S3 (allocation order packs survivors):** packed runs: retained in
  [ceil(V/c) - 2, ceil(V/c) + 5]. 12 cells.
- **S4 (one survivor per slab pins every slab):** stride runs: retained in
  [V - 2, V + 5]. 12 cells.
- **S5 (survivor accounting):** every run: `shrunk.objects - base.objects` = V
  within max(1%, 20). 60 cells.
- **S6 (bounded caches grow with CPUs):** every run: empty slabs SLUB keeps
  cached, `freed.slabs - shrunk.slabs`, is in [0, K], with
  K = min_partial + CPUs x (ceil(2 x cpu_partial / c) + 1): 31 slabs for
  `dentry`, 19 for `shmem_inode_cache` (SLUB's per-CPU partial-list limit is
  ceil(2 x cpu_partial / c) slabs, plus one active slab per CPU). 60 cells.

Tolerances allow for background kernel activity allocating in the same caches.

## Disclosure

One mechanics check was run before committing: `packed` with V = 0 (no
survivors), which is not a scored configuration. Retained slabs were -1
(dentry) and 0 (inode); cached empty slabs before shrinking were 7 and 12. S6
was written after seeing these two numbers.
