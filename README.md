[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.18653776.svg)](https://doi.org/10.5281/zenodo.18653776)

**Part of the [Drainability Project](https://github.com/blackwell-systems/drainability)**: theory and measurement tools for structural memory retention

# Drainability: Lifetime Alignment and Retention Amplification in Coarse-Grained Memory Reclamation

**Dayna Blackwell, 2026**

## Abstract

Slab, region and arena allocators reclaim memory in units, here called *granules*, that can be returned only when every object in them has been freed, so a single long-lived object can hold an entire granule. A granule is *drainable* if every allocation placed in it is freed by the time the allocator asks to reclaim it. We ask how much memory non-drainable granules cost, and when routing allocations by lifetime prevents it.

Retention is bounded: retained granules never outnumber the live allocations that outlived their granule, so unbounded growth requires a growing live population or an allocator that fails to reclaim emptied granules. Within that bound, a classical occupancy estimate gives the retention when long-lived objects are scattered at random, and the memory cost of each long-lived object approaches the ratio of granule size to object size, which grows as allocators adopt larger pages.

On jemalloc (4, 16 and 64 KiB pages) and mimalloc, with routing as the only variable, retained slabs follow the occupancy estimate, within a few percent in controlled conditions and about 20% with all realistic settings combined; amplification reached about 16$`\times`$, 62$`\times`$ and 240$`\times`$ at the three page sizes. In the Linux kernel’s SLUB allocator, measured through its own slab counters, retained dentry and inode slabs matched the estimate within 3% in every random-survivor cell (Yao’s exact form within 2%). In the controlled and kernel experiments, 486 of 512 predictions written before the runs held. The order of allocation within a unit of work acts as routing. In replayed traces of real programs, retention sat at or near the packed minimum unless survival was random (Redis under deletes, within 1% of the estimate), and lifetime routing recovered at most about 2%. It pays only when short-lived objects build a large footprint in the long-lived objects’ size classes: in a CPython batch job constructed to meet that condition, routing cut retention by 54–71%; that it would pay was predicted in advance, though not by how much. We give a check, computable from one allocation trace, of whether a program meets it; none of six further real workloads did, and counting 2 MiB huge pages instead of 4 KiB pages did not create the condition in any real trace.

## 1. Introduction

Consider a long-running service built on a slab or arena allocator: a cache that deletes most of its entries after a burst of writes, or a batch job that keeps a small record from each large document it processes. Every allocation is eventually freed, so Valgrind and AddressSanitizer report nothing, and a heap profiler reports a modest volume of live data. Yet after the burst, resident memory stays several times above that live volume, and falls only when the survivors are freed or the service restarts. Tuning cache flush intervals and free-list capacities makes little difference.

One cause of this pattern is the subject of this paper. Coarse-grained allocators organize memory into reclamation units (slabs, regions, arenas, or the memory freed at an epoch boundary), which we call *granules*. A granule can be returned to the system only when it contains no live allocations. If a long-lived object is placed in a granule whose other contents are short-lived, the object holds the whole granule after its neighbours are freed. The memory cost of that object is then the granule, not the object.

This paper isolates the condition under which that does not happen, which we call *drainability*, and quantifies what happens when it fails. The results are deliberately modest in form. The alignment theorem is a direct consequence of the definitions. The retention bound under violation is close to immediate as well, and has been observed at the level of physical pages in the huge-page literature. The occupancy estimate is a classical formula, which Maas et al. have already used to argue that huge pages make fragmentation harder \[16\]. The contribution is to combine these into a model of retained memory in slab allocators, and to test it in user space and in the kernel. Together they show that lifetime misalignment with finite lifetimes produces *bounded but amplified* retention, not unbounded growth. The useful quantities are the amplification factor and the occupancy level, and both depend on the granule size, which in practice has been increasing.

In one sentence: this paper gives a tested, quantitative account of how much memory long-lived objects cost in slab allocators, how that cost grows with page size, and when routing allocations by lifetime actually recovers it, together with a check, computable from one allocation trace, which found routing unnecessary in every ordinary program we tested.

**Contributions.**

- A model with an operational definition of the reclaim boundary (Section 2).

- The alignment theorem and the bound on retention when routing is drainable (Sections 3 and 4).

- A bound on retention when routing is not drainable, an application of the classical occupancy estimate to predict where retention falls within that bound, and an amplification factor that grows with granule size (Section 4).

- Experiments on jemalloc, mimalloc and the Linux kernel’s SLUB allocator, with predictions written before the runs, that support the bounds and the estimate and show that allocation order within a request acts as routing; and replayed allocation traces of real programs showing where they fall within the bounds and when lifetime routing pays (Section 8).

- A check, computable from a single allocation trace, of whether lifetime routing can reduce a given program’s retention, without trying the routing: whether short-lived objects build a large footprint in the same size classes as the long-lived ones, and whether the long-lived ones come from predictable call sites (Section 6.3).

- A discussion of remedies, including routing, granule sizing, and allocator configuration, and of how the model does and does not apply to RCU and related techniques (Sections 5 and 6).

**Scope.** The framework applies to allocators that do not relocate live objects across granules. Compacting collectors can evacuate live objects and are outside its scope (Section 6.5). The controlled experiments use synthetic workloads; the trace replays use real programs (Redis, SQLite, GCC, nginx, CPython and others), but no production deployment has been measured (Section 8.9).

## 2. Model

### 2.1 Allocations, Granules, and Routing

Let $`\mathbf{A}`$ be the set of allocations and $`\mathbf{G}`$ the set of granules. We use *granule* for any unit of memory that the allocator reclaims as a whole: a slab \[2\], a region or arena \[8, 29\], a page in a layered allocator \[17\], a huge page backing an allocator span, or the set of memory blocks freed together at an epoch boundary.

Each allocation $`a \in \mathbf{A}`$ has a lifetime $`[t_{\textit{alloc}}(a),\; t_{\textit{free}}(a)]`$. We assume $`t_{\textit{free}}(a) < \infty`$ except where stated; an allocation that is never freed is a logical leak. Lifetimes are properties of the running system, not only of the program text: a reader preempted for a long time, for example a vCPU descheduled on an overloaded host, can extend the lifetime of objects it references well beyond what the program logic intends.

Each allocation is placed in exactly one granule by a routing function $`\rho: \mathbf{A} \to \mathbf{G}`$. For a granule $`g`$ we write
``` math
\textit{allocs}(g) = \{a \in \mathbf{A} : \rho(a) = g\}, \qquad \textit{live}(g, t) = \{a \in \textit{allocs}(g) : t_{\textit{alloc}}(a) \leq t < t_{\textit{free}}(a)\}.
```
Routing is jointly determined by the program (which scope, cache, or arena it allocates from) and the allocator (which slab or page within that scope receives the object). The same program can produce very different retention under different routing.

### 2.2 Reclaim Boundaries

Each granule has a lifecycle $`[t_{\textit{open}}(g),\; t_{\textit{reclaim}}(g)]`$.

**Definition 1** (Reclaim boundary). *The reclaim boundary $`t_{\textit{reclaim}}(g)`$ is the first time at which the program or allocator issues a request to reclaim $`g`$ that would succeed if $`g`$ held no live allocations.*

The definition is operational: the boundary is an event in the allocator’s protocol, independent of the granule’s contents. Allocators differ in whether they have such an event.

**Designated boundaries.** Arenas and regions have one at reset or region exit; allocators that scope granules to epochs have one at epoch close.

**Eager reclamation.** Many allocators instead reclaim a granule when it becomes empty, subject to a bounded cache. Linux’s SLUB allocator discards a slab that becomes empty if its node already holds at least a configured minimum number of partial slabs, and otherwise keeps it on the partial list; per-CPU partial lists hold further slabs, empty ones included, up to a per-CPU limit \[14\]. The coalesce-to-page layer of McKenney and Slingwine’s allocator returns a page to the system once all of its blocks are free \[17, 18\]. Where such an allocator retires a granule from further allocation at some point, we take that point as $`t_{\textit{reclaim}}(g)`$ and the definitions below apply. Where it does not, drainability is not the useful lens, but the counting argument of Theorem 3 still gives a weaker statement: the number of non-empty granules never exceeds the number of live allocations, so retained memory is at most the live allocation count multiplied by the granule size.

### 2.3 Reclamation Rule and Assumptions

We consider *non-relocating* reclamation:
``` math
\textit{Reclaimable}(g, t) \iff \textit{live}(g, t) = \emptyset .
```
We say $`g`$ is *closed* at time $`t`$ if $`t \geq t_{\textit{reclaim}}(g)`$, and *retained* at $`t`$ if it is closed and has not been reclaimed.

<div id="asm:retention" class="assumption">

**Assumption 1** (Retention and eventual reclamation). *(a) A closed granule that is not reclaimable remains retained; live objects are not moved across granules and granules are not merged across boundaries. (b) A closed granule that becomes empty after its boundary is reclaimed within bounded time; until then it is counted in the cache bound $`K`$ below.*

Part (b) matters. An allocator that checks reclaimability only once, at the boundary event, and never revisits granules that empty later, violates (b). Such an allocator can retain unbounded memory even when the live population is bounded. That is an allocator defect, not a consequence of routing, and it is outside the model.

For the bounds in Section 4 we also assume:

1.  **Bounded caches.** Empty memory held in free lists or caches is at most $`K`$ bytes. In allocators with per-CPU or per-thread caches, $`K`$ grows with the number of CPUs or threads $`P`$: for example $`K = P \cdot K_{\textit{cpu}} + K_{\textit{global}}`$. In the allocator of \[18\], each per-CPU cache holds up to twice a configured target number of blocks per size, and the global layer up to twice a second target.

2.  **Bounded open granules.** At most $`G_{\textit{open}}`$ granules are open at once. This too may grow with $`P`$, for example with one open arena per thread.

## 3. Drainability

**Definition 2** (Drainability). *A granule $`g`$ is *drainable* if every allocation routed to it is freed by its reclaim boundary:
``` math
\textit{Drainable}(g) \iff \forall a \in \textit{allocs}(g):\; t_{\textit{free}}(a) \leq t_{\textit{reclaim}}(g).
```
An allocation $`a`$ with $`t_{\textit{free}}(a) > t_{\textit{reclaim}}(\rho(a))`$ is an *overhanging* allocation, and $`t_{\textit{free}}(a) - t_{\textit{reclaim}}(\rho(a))`$ is its *overhang*.*

<div id="thm:alignment" class="theorem">

**Theorem 1** (Alignment). *In a non-relocating allocator, a granule $`g`$ is reclaimable at $`t_{\textit{reclaim}}(g)`$ if and only if $`g`$ is drainable.*

*Proof.* $`g`$ is reclaimable at $`t_{\textit{reclaim}}(g)`$ iff $`\textit{live}(g, t_{\textit{reclaim}}(g)) = \emptyset`$ iff no $`a \in \textit{allocs}(g)`$ has $`t_{\textit{free}}(a) > t_{\textit{reclaim}}(g)`$ iff $`g`$ is drainable. ◻

The theorem is definitional. Its role is to name the condition precisely, so that the bounds below can be stated in terms of overhanging allocations.

## 4. Retention Bounds

Let $`S_g`$ be the memory retained by granule $`g`$ while it is retained, and $`S_{\max} = \max_g S_g`$. Let $`V(t)`$ be the set of overhanging allocations that are live at time $`t`$:
``` math
V(t) = \{a \in \mathbf{A} : t_{\textit{reclaim}}(\rho(a)) \leq t < t_{\textit{free}}(a)\}.
```
Let $`N_{\textit{ret}}(t)`$ be the number of retained granules at time $`t`$, excluding empty memory counted in $`K`$, and $`M(t)`$ the total memory held by the allocator.

### 4.1 Drainable Routing

<div id="thm:drainable" class="theorem">

**Theorem 2** (Bounded retention under drainability). *Under Assumption 1 and the bounds above, if every granule is drainable, then
``` math
M(t) \;\leq\; G_{\textit{open}} \cdot S_{\max} + K
```
for all $`t`$. The bound does not depend on uptime or total allocation volume; it depends on $`P`$ through $`K`$ and $`G_{\textit{open}}`$.*

*Proof.* Under drainability, every closed granule is empty at its boundary, so by Assumption 1(b) it is reclaimed, and counted in $`K`$ until it is. The remaining memory is in open granules, at most $`G_{\textit{open}} \cdot S_{\max}`$, and in caches, at most $`K`$. ◻

Long-lived allocations still occupy memory under drainable routing; they are simply in granules whose boundaries have not yet arrived (for example a per-connection arena), and they are counted among the open granules.

### 4.2 Non-Drainable Routing

<div id="thm:violation" class="theorem">

**Theorem 3** (Retention bound under violation). *Under Assumption 1, for every time $`t`$,
``` math
\left\lceil \frac{|V(t)|}{C_{\max}} \right\rceil \;\leq\; N_{\textit{ret}}(t) \;\leq\; |V(t)|,
```
where $`C_{\max}`$ is the largest number of allocations a granule can hold at once. Consequently the memory held in retained granules is at most $`|V(t)| \cdot S_{\max}`$.*

*Proof.* Each retained granule is closed and, by Assumption 1(b), non-empty, so it contains at least one live allocation; that allocation is overhanging because the granule is closed, so it belongs to $`V(t)`$. Choosing one such allocation per retained granule gives distinct allocations, because $`\rho`$ places each allocation in exactly one granule. Hence $`N_{\textit{ret}}(t) \leq |V(t)|`$. Conversely every element of $`V(t)`$ lies in some retained granule, and each granule holds at most $`C_{\max}`$ of them, giving the lower bound. ◻

<div id="cor:bounded" class="corollary">

**Corollary 1**. *If the number of live overhanging allocations is bounded by $`N`$, then retained memory is bounded by $`N \cdot S_{\max}`$, in addition to the terms of Theorem 2. In particular, lifetime misalignment alone, with finite lifetimes and a bounded live population, cannot produce unbounded growth.*

The bound is elementary: a system needs at least one live allocation per retained granule, so retention is at most the number of such allocations multiplied by the granule size. The same observation appears at the level of physical memory, where a single unmovable 4 KiB page prevents a 2 MiB pageblock, or a 1 GiB region, from being used as a huge page \[22, 32\]. Unbounded growth therefore requires one of the following: a live population of overhanging allocations that itself grows without bound (a logical leak, or a working set that grows); or an allocator that violates Assumption 1(b).

Linear growth of retention is possible only under a condition on the live population:

<div id="prop:linear" class="proposition">

**Proposition 1** (Conditional linear retention). *Let $`m(t)`$ be the number of granules closed by time $`t`$. If for all $`t \geq t_0`$ at least $`p \cdot m(t)`$ granules are retained at $`t`$, then $`|V(t)| \geq p \cdot m(t)`$ for all $`t \geq t_0`$.*

*Proof.* Immediate from $`N_{\textit{ret}}(t) \leq |V(t)|`$. ◻

In words: retention that grows linearly with the number of granule closes requires a population of live overhanging allocations that grows at the same rate. That describes a growing live set, not misalignment with a stable live set.

### 4.3 Occupancy, Placement, and Transients

Theorem 3 places the number of retained granules between $`\lceil |V(t)|/C_{\max} \rceil`$ and $`|V(t)|`$. Where it falls in that range depends on how many overhanging allocations share a granule. The following is an estimate under explicit assumptions, not a general theorem; Section 8 tests it.

**The live overhanging population.** Suppose overhanging allocations arise at rate $`\lambda`$ and their overhangs $`D`$ are independent with finite mean. In the granule-close formulation, if granules close at rate $`\mu`$ and each independently receives an overhanging allocation with probability $`p`$ (the *violation fraction*), then $`\lambda = p\mu`$. By Little’s law \[15\] the time-average number of live overhanging allocations is
``` math
\overline{V} = \lambda \, \mathbb{E}[D].
```

**Occupancy.** Suppose the $`V`$ live overhanging allocations were made while the allocator’s working set occupied a footprint of $`F`$ granules, each landing in one of those granules uniformly at random, and suppose the allocator refills free slots in partly occupied granules before using new ones, so that later demand does not spread them further. The expected number of distinct granules they occupy is then
``` math
\mathbb{E}[N_{\textit{ret}}] \;=\; \textit{occ}(V, F) \;=\; F\left(1 - \left(1 - \tfrac{1}{F}\right)^{V}\right) \;\approx\; F\left(1 - e^{-V/F}\right).
```
When $`V \ll F`$ this is close to $`V`$, the upper bound of Theorem 3: almost every overhanging allocation pins its own granule. As $`V`$ grows it approaches $`F`$: the allocator cannot retain more granules than its working set ever used. The simpler estimate $`N_{\textit{ret}} \approx p\mu\,\mathbb{E}[D]`$, which assumes one overhanging allocation per granule, is the $`V \ll F`$ limit. The retained memory is about $`\textit{occ}(V, F)\,\bar{S}`$, where $`\bar{S}`$ is the memory retained per pinned granule.

The formula is not new. It is Cardenas’s estimate of the number of disk blocks touched when $`k`$ records are spread uniformly over $`m`$ blocks \[3\]; Yao gave the exact form for blocks that hold a fixed number of records \[31\]. Maas et al. use its per-page form to show that a huge page is far more likely than a 4 KiB page to hold at least one long-lived object \[16\]. What we add is its use as a prediction of retained granules after a peak, with the peak footprint as the number of bins, and the measurements in Section 8.

**Placement acts as routing.** The uniform assumption concerns where in the allocation sequence the overhanging allocations occur, relative to the order in which the allocator fills granules. Other placements land elsewhere within the bounds of Theorem 3. In an allocator that fills the oldest partly occupied granule first, an overhanging allocation made at the start of a unit of work lands in a granule already pinned by an earlier one, so overhanging allocations pack together and retention approaches the lower bound $`\lceil V/C_{\max} \rceil`$, as under lifetime-aligned routing. One made at the end lands in a fresh granule each time, until the pinned granules’ free slots can absorb a whole unit of work, so retention stays near $`V`$ up to roughly the footprint. The order of allocation within a shared granule pool is therefore an implicit routing function. The packing policies themselves are deliberate anti-fragmentation choices: jemalloc serves allocations from the lowest-addressed partly full run \[4\], TCMalloc fills the spans least likely to be freed \[33\], and TEMERAIRE favours fuller huge pages \[28\]. The observation here is that, given such a policy, where long-lived allocations occur in the sequence decides where retention falls between the bounds of Theorem 3. Section 8 measures all three cases.

**Transients.** If overhanging allocations start arriving at time 0 as a Poisson process, the expected live population at time $`t`$ is $`\lambda \int_0^t \Pr[D > u]\, du`$. It grows approximately linearly while $`t`$ is small compared with typical overhangs and approaches $`\lambda\,\mathbb{E}[D]`$ afterwards; for a fixed overhang $`D = d`$, it grows linearly until $`t = d`$ and is flat thereafter. A measurement window shorter than the overhang therefore shows linear growth even though the system is headed for a plateau. Experiments intended to distinguish the regimes must run for several overhang durations.

### 4.4 Amplification

Define the *amplification* at time $`t`$ as the ratio of memory in retained granules to the live bytes of overhanging allocations:
``` math
\alpha(t) = \frac{\sum_{g \text{ retained}} S_g}{\sum_{a \in V(t)} \textit{size}(a)} .
```
When each pinned granule holds one overhanging object of size $`s`$, $`\alpha \approx \bar{S}/s`$; more generally, under the occupancy estimate, $`\alpha \approx \textit{occ}(V, F)\,\bar{S} / (V s)`$, which falls as $`V`$ approaches $`F`$. Under lifetime-aligned routing, the same long-lived objects would occupy their own granules at close to their own size, so the excess memory attributable to routing is approximately $`|V(t)| \cdot (\bar{S} - s)`$.

Illustrative values for a 256-byte overhanging object are 16 for a 4 KiB slab, 256 for a 64 KiB arena, 8,192 for a 2 MiB huge page, and about $`4 \times 10^{6}`$ for a 1 GiB page. Whether a pinned granule actually retains its full size depends on the allocator. An arena typically retains all of its memory. A pinned slab can reuse its free slots for later allocations of the same size class, which reduces the effective cost when demand refills those slots. Physical memory within a pinned virtual range can sometimes be released page by page or remapped \[23\]. The amplification factor is therefore an upper bound on the per-object cost, reached by arena-style granules and, as Section 8 shows, by slabs when long-lived objects are sparse.

Slot reuse also makes the cost depend on the shape of the load. While demand stays near its peak, the free slots of pinned granules are refilled by short-lived allocations and the retained granules are largely put to use. The excess appears when demand falls below the footprint: the pinned granules cannot be returned, although most of their slots are empty. This matches the long-standing observation that fragmentation at peaks matters because of the survivors a peak leaves behind \[30\], and the fragmentation Maas et al. attribute to long-lived objects allocated during peak usage \[16\]. In the experiments of Section 8, mixed and isolated routing are indistinguishable under steady load and differ by the full amplification during troughs. Allocator housekeeping also matters: thread caches hold freed objects, and dirty pages wait to be purged, so retention lags behind the deaths of long-lived objects (Section 8).

The trend in granule size matters. Allocators increasingly manage memory in huge pages to reduce TLB misses. TEMERAIRE, for example, is a hugepage-aware TCMalloc whose design notes observe that every allocation on a huge page must be freed for the page to become empty, and which releases parts of mostly-empty huge pages only as a last resort \[10, 28\]. Maas et al. report persistent heap fragmentation of up to 2$`\times`$ in C++ servers from long-lived objects allocated during peak usage, and manage a huge-page heap by predicted object lifetime \[16\]. At the level of physical pages, Panwar et al. note that misplaced unmovable pages amounting to only 0.19% of memory can, in the worst case, prevent every 2 MiB region from becoming a huge page \[22\]. Under the bound of Theorem 3, the worst-case memory cost of misrouted long-lived allocations scales linearly with the granule size. In the experiments, amplification with sparse long-lived objects was 15.6, 62 and 242 at 4, 16 and 64 KiB pages, against ratios of granule to object size of 16, 64 and 256. As granules grow, lifetime-aligned routing matters more.

### 4.5 Summary of Regimes

| **Condition** | **Retention** |
|:---|:---|
| Drainable routing | At most $`G_{\textit{open}} S_{\max} + K`$ (Theorem 2). |
| Non-drainable routing, bounded live population, finite overhang | Bounded by $`\lvert V(t)\rvert \, S_{\max}`$ (Theorem 3); about $`\textit{occ}(V, F)\,\bar{S}`$ with $`V \approx \lambda\,\mathbb{E}[D]`$, depending on placement; amplification up to $`\bar{S}/s`$. |
| Growing live population (including never-freed allocations) | Grows with the live population, amplified by up to $`\bar{S}/s`$. |
| Allocator does not reclaim granules that empty after their boundary | Can grow without bound with a bounded live population; violates Assumption 1(b). |

## 5. Failure Modes and Diagnosis

Two failure modes inflate memory in coarse-grained allocators.

**Logical leak.** Some allocation is never freed: $`\exists a: t_{\textit{free}}(a) = \infty`$. Object-level tools such as Valgrind and AddressSanitizer report it.

**Structural retention.** All allocations are freed, but some outlive their granule’s boundary, so granules are retained beyond the memory their live contents need. We avoid calling this a leak because, with a bounded live population, the retention is bounded (Corollary 1).

Structural retention is not reported by object-level leak detectors, because every allocation is matched by a free. It is, however, visible to granule-level tools. On Linux, `/proc/slabinfo` reports active and total objects per slab cache, so a cache whose total objects greatly exceed its active objects is holding partially occupied slabs. When RCU defers frees, the drgn script `tools/rcu/rcu-cbs.py` in the Linux kernel source reports the number of outstanding RCU callbacks. The broader observability tooling described by Gregg \[7\] covers many related measurements. What these tools generally show is the symptom (low occupancy of retained granules); attributing a retained granule to the allocation site of the object that pins it requires per-granule instrumentation, discussed in Section 9.

**Remedies.**

| **Remedy** | **Effect in the model** |
|:---|:---|
| Lifetime-aligned routing | Removes overhanging allocations; retention as in Theorem 2. |
| Smaller granules | Reduces $`\bar{S}`$ and hence amplification, at the cost of more tracking overhead and, for pages, more TLB pressure. |
| Configuration that changes routing | Can change $`p`$, for better or worse; see below. |
| Shorter overhang | Reduces $`\mathbb{E}[D]`$ and hence the steady-state level. |
| Cache flushing, free-list sizing | Changes $`K`$; does not change the retained-granule term. |

Some allocator configuration does change routing or granule size, and so can change structural retention. On Linux, the `slab_nomerge` boot parameter (formerly `slub_nomerge`) disables the merging of slab caches with similar object sizes. The kernel documentation motivates it chiefly by heap hardening, but its effect in this model is to stop objects from different caches, which may have very different lifetimes, from sharing slabs. The `slab_min_order`, `slab_max_order`, and `slab_min_objects` parameters change the slab order, and therefore the granule size $`S`$.

## 6. Discussion

### 6.1 Is the Lifetime Known at Allocation Time?

Lifetime-aligned routing requires deciding, when an object is allocated, which granule’s boundary it will fit within. Often this is straightforward: the lifetime follows from the object’s type (per-type slab caches \[2\]), from the scope that allocates it (per-request arenas \[8\]), or from its allocation site, which has long been used to predict lifetimes \[1, 16\]. Wilson et al. \[30\] survey the program behaviour, including phase behaviour, that makes such prediction work.

It is not always possible. An object allocated as part of a request may later be retained in a cache, or a connection may turn out to be long-lived only after the fact. Options then include copying the object into a longer-lived granule when its lifetime changes (a programmer-directed relocation), reducing granule size to limit amplification, or accepting a bounded amplification cost. A key-value store under random deletes is the extreme case: which keys survive is decided after they are allocated, so no routing rule can separate them (Section 8.7). The framework does not say which is best; it says what each costs.

### 6.2 A Worked Example

Consider an HTTP service that allocates each request’s objects from a per-request arena of 64 KiB and resets the arena when the response completes. When a client connects, the service allocates a 512-byte connection object (TLS state, identity, rate-limit counters) from whichever request arena is active. Connections last minutes to hours; requests last milliseconds.

Each arena that serves a new connection is pinned until that connection closes. With $`N`$ concurrent connections that were allocated this way, retention is about $`N \times 64`$ KiB, against $`N \times 512`$ bytes of live connection data: an amplification of 128. At 10,000 connections that is about 625 MiB of retained arenas holding about 5 MiB of live data. Resident memory tracks the number of open connections, not the request rate, and plateaus when the connection count does. Every object is freed eventually, so object-level leak detectors report nothing, while the heap profile shows live data far below resident memory.

The remedy is a routing change: allocate connection objects from a connection-scoped arena (or a dedicated slab cache), so that every request arena drains at reset. The example is constructed to show the mechanism: it assumes per-request arenas large enough that each one pinned by a connection object is costly. The servers traced in Section 8.7 did not show this pattern; there, long-lived connection state ended up packed without any routing change.

    fn accept_connection(conn_arena: &Arena) {
        let conn = conn_arena.alloc::<ConnMetadata>();
        connection_pool.register(conn);
    }

    fn handle_request(req_arena: &Arena) {
        let req = req_arena.alloc::<RequestData>();
        process(req);
    }   // req_arena reset: drainable

### 6.3 Checking Whether Routing Will Pay

Routing reduces retention only under two conditions, and both can be checked from one allocation trace before changing any code. The procedure below is the gate used in Section 8.7; the research tools are in the `experiments/trace-replay` directory of the accompanying repository, and the `check` directory packages them as a single command that traces a program and reports both checks.

1.  **Record a trace** of every allocation and free, with a call-site identifier taken from the stack, while the program runs a representative load that rises and falls. Mark the phase boundaries (for example, the end of a burst of work).

2.  **Classify** an allocation as long-lived if it is still alive at the next phase boundary after it was made. A threshold measured in time or events can misclassify the temporaries of long units of work. Where the program cannot mark its own phases, markers at a fixed interval much longer than one unit of work approximate this, as in the survey of Section 8.7.

3.  **Footprint check.** For the size classes that hold most of the long-lived objects allocated during busy phases, compare the largest number of slabs the short-lived objects occupy during those phases with the number of slabs the long-lived objects would need if packed. If the ratio is small, the long-lived objects cannot be scattered and routing has nothing to recover; if the long-lived objects fall in size classes the short-lived ones do not use, the allocator’s size classes already separate them.

4.  **Predictability check.** Measure what fraction of long-lived allocations a per-call-site rule would route correctly, and what fraction of short-lived allocations it would misroute. If survival is not predictable at the call site, as when a cache evicts or deletes entries at random, routing cannot separate the objects; compaction or smaller granules are the remaining options.

5.  **If both checks pass,** route the long-lived call sites to their own arena or heap (in jemalloc, `arenas.create` and `MALLOCX_ARENA`; in mimalloc, `mi_heap_new`), or allocate those objects at the start of each unit of work, which in allocators that fill the oldest partly full slab first packs them without a separate arena (Section 8). Random occupancy, $`\textit{occ}(V, F)`$ per size class, estimates the retention that one arena incurs when survivors are scattered; it was an upper estimate in every traced program, though placement at the end of a unit of work can exceed it (Section 4.3), and the hard bound is Theorem 3. The actual savings can be smaller, because real survivors are often less scattered than at random.

The thresholds used in this paper (a footprint at least 10 times the packed size of the long-lived objects; at least 80% of long-lived allocations caught and at most 5% of short-lived ones misrouted) are working values chosen for the experiments, not derived limits. Of the six replayed workloads, the one admitted through both checks gained 54–71% from routing; the other five, which were not gated in advance (checked afterwards, the two server workloads fail the footprint condition), gained at most about 2%.

### 6.4 RCU, Epoch-Based Reclamation, and Deferred Freeing

EBR is a family of techniques for implementing read-copy update (RCU) \[26, 27, 5, 9\], and RCU is used for much more than memory reclamation \[19, 20\]. In RCU, what delays the end of a grace period is a reader in a read-side critical section, not an allocation routed to a granule. A reader that never exits its critical section is a bug, whereas an allocation that is never freed may be entirely legitimate. And a stalled reader delays the completion of the grace period, and with it the reclamation of everything waiting on that and later grace periods; it postpones boundaries rather than pinning one granule. The drainability model takes boundaries as given, so stalled readers are outside it.

We suggest, as a modelling conjecture we have not checked against any RCU implementation, that the model applies to the memory occupied by objects awaiting RCU-deferred freeing: such an object remains allocated until its grace period ends, so the grace-period latency adds to its overhang in the slab or page that holds it.

Closer analogues to the drainability setting are reference counting and hazard pointers \[21\]. There, holding a reference indefinitely can be legitimate, and a long-held reference keeps its object, and therefore its granule, alive. Theorem 3 then bounds the resulting retention by the number of long-held references multiplied by the granule size.

### 6.5 Relationship to Compacting Collection

Compacting and relocating generational collectors can move live objects out of a granule and reclaim it, so a granule need not be drainable to be reclaimed. Generational collectors do this when they promote survivors from a young generation. Drainability is therefore a condition for reclamation in non-relocating systems specifically: those with raw pointers, foreign-function interfaces, or latency constraints that rule out moving objects.

### 6.6 Relationship to Fragmentation

“Fragmentation” covers several phenomena: internal fragmentation (unused space within an allocated block), external fragmentation (free memory that cannot satisfy a request because it is not contiguous), and the retention of partially occupied granules studied here. Robson’s bounds \[24, 25\] concern the second; drainability concerns the third. A system can satisfy every allocation request while holding many partially occupied granules, and vice versa. Johnstone and Wilson \[12\] found practical fragmentation far below Robson’s worst case; we expect, but have not shown, that practical structural retention is similarly driven by how well routing follows lifetimes.

## 7. Related Work

**Lifetime-based allocation.** Allocating objects with similar lifetimes together is an old idea. Hanson \[8\] allocated objects into arenas by lifetime so that whole arenas could be freed at once. Barrett and Zorn \[1\] predicted short-lived objects from allocation sites and segregated them. Wilson et al. \[30\] survey the allocator literature and the program behaviour that motivates such policies. Maas et al. \[16\] predict lifetime classes from calling contexts with a learned model and manage a huge-page heap by lifetime; their motivating argument uses the per-page occupancy probability discussed in Section 4.3. The present report does not introduce lifetime segregation; it states the condition under which segregation eliminates granule retention, and bounds the retention when it does not.

**Granularity-based allocators.** Slab allocation \[2\] reclaims a slab when all of its objects are free. McKenney and Slingwine’s parallel kernel allocator \[17, 18\] organizes memory in four layers (per-CPU caches, a global layer, a coalesce-to-page layer, and a layer managing large blocks of virtual memory). Its coalesce-to-page layer returns a page once all of its blocks are free, and keeps pages with in-use blocks on a radix-sorted free list so that pages with the fewest free blocks are allocated from first, which gives nearly empty pages more time to drain. In the terms of this paper, that is a placement policy within a size class that reduces retention under lifetime mixing. Regions \[29\] and arenas reclaim at scope exit. mimalloc \[13\] reclaims at two levels, pages and segments, and its thread-local allocation tends to group objects with related lifetimes.

**Page mobility and huge pages.** The Linux page allocator groups pages by mobility, keeping unmovable allocations apart from movable and reclaimable ones so that large contiguous regions can still be formed \[6\]: routing by lifetime, applied at the level of physical pages. Panwar et al. show that unmovable pages that escape this grouping pollute pageblocks and undermine huge pages \[22\], and Contiguitas identifies unmovable allocations scattered across the address space as the main cause of fragmentation in Meta’s datacenters, confining them to a dedicated region \[32\]. In user space, TCMalloc’s span prioritization packs allocations onto the spans least likely to be freed, noting that long-lived objects prevent spans from being released \[33\]. These systems act on the same mechanism as this paper; its contribution is a quantitative model of how much a given mixture costs.

**Block-access estimation.** The occupancy formula of Section 4.3 originates in database cost models for the number of blocks a query touches \[3, 31\].

**Physical memory reclamation.** Mesh \[23\] merges partially occupied virtual pages with non-overlapping contents onto a single physical page, reducing the physical cost of pinned granules without moving objects at the virtual level. TEMERAIRE \[10, 28\] makes TCMalloc hugepage-aware and releases parts of mostly-empty huge pages only as a last resort, so the huge page comes close to being a granule in the sense of this paper, with the larger amplification that implies (Section 4.4).

**Safe memory reclamation.** Hart et al. \[9\] compare quiescent-state-based reclamation, EBR, and hazard pointers. See Section 6.4 for how these relate to the model.

**Fragmentation theory.** See Robson \[24, 25\] and Johnstone and Wilson \[12\], discussed above.

## 8. Empirical Evaluation

We test the retention bound (Theorem 3), the occupancy estimate (Section 4.3), the dependence of amplification on granule size (Section 4.4), and the conditions under which routing pays, in three ways: controlled experiments on two production allocators with routing as the only variable; an experiment on the Linux kernel’s slab allocator that varies which objects survive rather than routing (Section 8.3); and replayed allocation traces of real programs. Predictions were written before the runs that test them, and most were committed to version control first. This section presents the findings; Appendix A gives the full record, grouped by experiment, including every failed prediction and every design that did not work. Code, raw data and analysis scripts are in the `experiments/` directory of <https://github.com/blackwell-systems/drainability-framework>.

### 8.1 Methods

**Controlled experiments.** jemalloc 5.3.0 was built with allocator page sizes of 4, 16 and 64 KiB; for 256-byte objects a slab is one page, holding 16, 64 or 256 objects, and the slab is the granule. mimalloc 2.1.2, whose 64 KiB pages hold 256 such objects, was used as a second allocator. Single-threaded “requests” allocate short-lived 256-byte objects and free them when the request ends. Load alternates between peak phases (400 requests of 16,384 objects, about 4 MiB each) and trough phases (400 requests of 64 objects). During peaks, each request allocates one long-lived object with probability $`p`$, at a random position among its short-lived allocations; long-lived objects live 600 requests, so a peak’s long-lived objects survive into the next trough and then expire. A peak request spans $`F = 16{,}384/C`$ slabs: 1,024, 256 and 64 at the three page sizes. We take the end of a request as the reclaim boundary of the slabs it allocated into: after it, a slab holding only that request’s short-lived objects is empty and, with immediate purging, returned. *Mixed* routing allocates everything from one arena (or heap); *isolated* routing allocates long-lived objects from a second one. In the baseline, the thread cache is bypassed and empty pages are purged immediately, enforcing Assumption 1(b); robustness conditions relax these settings. Retained slabs are counted directly from the allocator’s own per-arena counters, at request boundaries, during the *trough window* (requests 400–599 and 1200–1399). A formula prediction passes if the mean over seeds is within 6% or 2 slabs of it, using the measured $`V`$.

**Trace replay.** An `LD_PRELOAD` tracer records every allocation and free of a program, with a call-site identifier hashed from the stack and markers at phase boundaries sent by the workload. A replayer feeds the trace through jemalloc at the three page sizes under three routings: one arena, as the program ran; a second arena for long-lived allocations (an oracle bound on what lifetime routing could save); and a second arena for call sites where most allocations are long-lived (what a programmer could do). The first five replayed workloads, recorded without phase markers or before the classification below was adopted, count an allocation as long-lived if it lives longer than 5% of the trace’s events; the constructed batch job and the survey count it as long-lived if it is still alive at the next phase boundary, the rule of Section 6.3. For each size class we compare measured slabs $`S`$ with the packed minimum $`\lceil N/C \rceil`$ and the random-occupancy estimate $`\textit{occ}(N, F)`$, where $`F`$ is the most slabs the class has used, and summarize placement by a *scatter index*, $`(S - \text{packed})/(\text{random} - \text{packed})`$: 0 when survivors are perfectly packed, 1 when they are scattered as if at random.

### 8.2 Retention Follows Occupancy in Controlled Conditions

| **Page** | $`p`$ | $`V`$ | **Mixed: slabs** | **occ$`(V, F)`$** | **Mixed $`\alpha`$** | **Isolated $`\alpha`$** |
|---:|---:|---:|---:|---:|---:|---:|
| 4 KiB | 0.01 | 3.7 | 3.6 | 3.7 | 15.6 | 3.9 |
| 4 KiB | 0.1 | 41.2 | 40.3 | 40.4 | 15.7 | 1.2 |
| 4 KiB | 1.0 | 400 | 334.9 | 331.3 | 13.4 | 1.0 |
| 16 KiB | 0.01 | 3.7 | 3.6 | 3.7 | 62.3 | 15.6 |
| 16 KiB | 0.1 | 41.2 | 38.3 | 38.1 | 59.5 | 1.6 |
| 16 KiB | 1.0 | 400 | 205.7 | 202.5 | 32.9 | 1.1 |
| 64 KiB | 0.01 | 3.7 | 3.5 | 3.6 | 242.2 | 62.3 |
| 64 KiB | 0.1 | 41.2 | 31.0 | 30.6 | 192.6 | 6.2 |
| 64 KiB | 1.0 | 400 | 65.2 | 63.9 | 41.7 | 1.3 |

Trough-window means over five seeds for selected cells of the baseline sweep (240 runs: 3 page sizes, 8 values of $`p`$, 2 routings, 5 seeds). $`\alpha`$ is retained memory divided by the live bytes of long-lived objects.

<figure id="fig:collapse" data-latex-placement="t">
<img src="experiments/jemalloc-routing/results/fig_collapse.png" style="width:62.0%" />
<figcaption>Mixed routing, all three page sizes: retained slabs divided by <math display="inline" xmlns="http://www.w3.org/1998/Math/MathML"><semantics><mi>F</mi><annotation encoding="application/x-tex">F</annotation></semantics></math> against <math display="inline" xmlns="http://www.w3.org/1998/Math/MathML"><semantics><mrow><mi>V</mi><mi>/</mi><mi>F</mi></mrow><annotation encoding="application/x-tex">V/F</annotation></semantics></math>. The points fall on the occupancy curve; for small <math display="inline" xmlns="http://www.w3.org/1998/Math/MathML"><semantics><mrow><mi>V</mi><mi>/</mi><mi>F</mi></mrow><annotation encoding="application/x-tex">V/F</annotation></semantics></math> they also follow the upper bound of Theorem 3.</figcaption>
</figure>

In the baseline, all 42 jemalloc cells pass (Table 1, Figure 1): for sparse long-lived objects retained slabs are close to $`V`$, the upper bound of Theorem 3, and for dense ones they approach the footprint $`F`$. The estimate continued to hold with two threads (30 of 30 cells), four size classes (30 of 30) and exponential lifetimes (15 of 15), and on mimalloc (all 31 cells; mixed retention within about 3%); at the same geometry the two allocators retained 31.0 slabs and 28.6 pages at $`p = 0.1`$, against predictions of about 30. Retention is bounded: it falls as long-lived objects expire and is rebuilt by the next peak, and with $`p = 0`$ it is zero in every run (Figure 2). The cost appears when load falls: in an exploratory run with steady peak load, mixed and isolated routing were indistinguishable, because later requests refill the free slots of pinned slabs. With every realistic allocator setting enabled at once (thread caches, default purging, threads, mixed sizes and exponential lifetimes), the estimate is accurate to roughly $`\pm`$<!-- -->20% rather than a few percent (Appendix A.2). The occupancy estimate was adopted after an initial exploratory sweep, so the baseline confirms it; the robustness conditions and the mimalloc replication test it on conditions it was not fitted to.

<figure id="fig:timeseries" data-latex-placement="t">
<img src="experiments/jemalloc-routing/results/fig_timeseries.png" />
<figcaption>Memory held between requests by the workload’s arenas, <math display="inline" xmlns="http://www.w3.org/1998/Math/MathML"><semantics><mrow><mi>p</mi><mo>=</mo><mn>0.1</mn></mrow><annotation encoding="application/x-tex">p = 0.1</annotation></semantics></math>. Mixed routing retains slabs pinned by long-lived objects through each trough and returns them as the objects expire; isolated routing holds little more than the long-lived data itself.</figcaption>
</figure>

### 8.3 The Same Holds in the Linux Kernel’s Slab Allocator

To test the estimate outside user-space allocators, we measured the Linux kernel’s SLUB allocator (Linux 6.8, arm64, two CPUs, 4 KiB pages) through its own slab counters, the data behind `/proc/slabinfo`. Each file created on tmpfs allocates one dentry (192 bytes, 21 to a 4 KiB slab) and one inode (792 bytes, 20 to a 16 KiB slab); deleting the file frees both after an RCU grace period. After padding files had filled partly used slabs, we created 105,000 test files (5,000 dentry slabs and 5,250 inode slabs), deleted all but $`V`$ of them, dropped the kernel’s dentry and inode caches, asked SLUB to discard empty slabs, and counted the slabs still held. Survivors were chosen at random, as the first $`V`$ files created, or one per slab. Predictions were committed before the runs; ten configurations were each run three times.

<table id="tab:slub">
<caption>Linux SLUB, random survivors: retained slabs predicted by Yao’s formula and measured (mean of three runs). The Cardenas estimate used elsewhere in this paper is up to 1.5% lower, and every measurement was within 3% of it. Amplification is retained object slots divided by survivors (retained slabs <math display="inline" xmlns="http://www.w3.org/1998/Math/MathML"><semantics><mrow><mi>×</mi><mspace width="0.167em"></mspace><mi>C</mi><mi>/</mi><mi>V</mi></mrow><annotation encoding="application/x-tex">\times\, C / V</annotation></semantics></math>), for dentry / inode.</caption>
<tbody>
<tr>
<td style="text-align: right;"></td>
<td colspan="2" style="text-align: center;"><strong>dentry (<math display="inline" xmlns="http://www.w3.org/1998/Math/MathML"><semantics><mrow><mi>C</mi><mo>=</mo><mn>21</mn></mrow><annotation encoding="application/x-tex">C = 21</annotation></semantics></math>)</strong></td>
<td colspan="2" style="text-align: center;"><strong>inode (<math display="inline" xmlns="http://www.w3.org/1998/Math/MathML"><semantics><mrow><mi>C</mi><mo>=</mo><mn>20</mn></mrow><annotation encoding="application/x-tex">C = 20</annotation></semantics></math>)</strong></td>
<td style="text-align: right;"></td>
</tr>
<tr>
<td style="text-align: right;"><math display="inline" xmlns="http://www.w3.org/1998/Math/MathML"><semantics><mi>V</mi><annotation encoding="application/x-tex">V</annotation></semantics></math></td>
<td style="text-align: right;"><strong>predicted</strong></td>
<td style="text-align: right;"><strong>measured</strong></td>
<td style="text-align: right;"><strong>predicted</strong></td>
<td style="text-align: right;"><strong>measured</strong></td>
<td style="text-align: right;"><strong>Amplification</strong></td>
</tr>
<tr>
<td style="text-align: right;">250</td>
<td style="text-align: right;">244</td>
<td style="text-align: right;">245</td>
<td style="text-align: right;">244</td>
<td style="text-align: right;">245</td>
<td style="text-align: right;">20.6 / 19.6</td>
</tr>
<tr>
<td style="text-align: right;">1<span>,</span>000</td>
<td style="text-align: right;">910</td>
<td style="text-align: right;">909</td>
<td style="text-align: right;">915</td>
<td style="text-align: right;">914</td>
<td style="text-align: right;">19.1 / 18.3</td>
</tr>
<tr>
<td style="text-align: right;">2<span>,</span>500</td>
<td style="text-align: right;">1<span>,</span>986</td>
<td style="text-align: right;">1<span>,</span>982</td>
<td style="text-align: right;">2<span>,</span>008</td>
<td style="text-align: right;">1<span>,</span>997</td>
<td style="text-align: right;">16.6 / 16.0</td>
</tr>
<tr>
<td style="text-align: right;">5<span>,</span>000</td>
<td style="text-align: right;">3<span>,</span>205</td>
<td style="text-align: right;">3<span>,</span>220</td>
<td style="text-align: right;">3<span>,</span>272</td>
<td style="text-align: right;">3<span>,</span>286</td>
<td style="text-align: right;">13.5 / 13.1</td>
</tr>
<tr>
<td style="text-align: right;">10<span>,</span>000</td>
<td style="text-align: right;">4<span>,</span>389</td>
<td style="text-align: right;">4<span>,</span>401</td>
<td style="text-align: right;">4<span>,</span>541</td>
<td style="text-align: right;">4<span>,</span>538</td>
<td style="text-align: right;">9.2 / 9.1</td>
</tr>
<tr>
<td style="text-align: right;">21<span>,</span>000</td>
<td style="text-align: right;">4<span>,</span>954</td>
<td style="text-align: right;">4<span>,</span>954</td>
<td style="text-align: right;">5<span>,</span>189</td>
<td style="text-align: right;">5<span>,</span>191</td>
<td style="text-align: right;">5.0 / 4.9</td>
</tr>
</tbody>
</table>

With random survivors, retained slabs matched Yao’s exact form of the occupancy estimate \[31\] within 2% in all 36 cells, and the Cardenas form used in this paper within 3% in all 36 (Table 2). With sparse survivors, each surviving dentry held a slab of about 20 object slots, approaching the 21 a slab holds. When the first $`V`$ files survived, allocation order packed them into $`\lceil V/C \rceil`$ slabs; when one file per slab survived, every slab was held: the two bounds of Theorem 3. Before the discard, SLUB kept at most 15 empty slabs in either cache, within the bounds of 31 (dentry) and 19 (inode) computed from its per-CPU partial-list limits, which grow with the number of CPUs as the bounded-cache assumption of Section 2.3 allows. Of 216 cells, 209 passed. All seven failures were in the dentry cache, which other processes also use: in two runs the survivor count was off by 473 and 46 objects, and in five the packed and one-per-slab counts fell 3 to 4 slabs below a bound that the test files alone cannot violate, which shows the baseline moving as other processes’ dentries were created or reclaimed. The inode cache, used here only by the test files, passed every cell (Appendix A.6). The explicit request to discard empty slabs serves as the reclaim boundary in this experiment.

### 8.4 Amplification Grows With Granule Size

With sparse long-lived objects, mixed routing retains 15.6, 62 and 242 times the live long-lived bytes at 4, 16 and 64 KiB pages, close to the ratios of slab size to object size (16, 64 and 256). Amplification falls as $`V`$ approaches $`F`$, as the occupancy estimate predicts. Isolated routing keeps amplification near 1 once the long-lived objects fill a slab; with very few of them, isolation costs one partly empty slab, the open-granule term of Theorem 2. In the replayed Python trace of Section 8.7, one arena retained 2.7 times as much as lifetime routing at 4 KiB and 4.5 times at 64 KiB.

### 8.5 Allocation Order Acts as Routing

Where long-lived objects are allocated within a unit of work decides where retention falls between the bounds of Theorem 3. Allocated first in each request, they land in the oldest partly full slab and pack together: on jemalloc, 3.2 retained slabs at 4 KiB and $`p = 0.1`$, against about 40 for random placement, close to isolated routing with no change of arena; on mimalloc, one or two pages at every $`p`$. Allocated last, each lands in a fresh slab, up to the footprint: 400 retained slabs at 4 KiB and $`p = 1`$ on jemalloc, against 331 for random placement. In real programs this effect appears unprompted: SQLite and GCC allocate in an order that already packs their survivors (Section 8.7).

### 8.6 Retained Slabs Become Resident Memory, After Housekeeping

Allocator housekeeping delays the release of retained memory. Thread caches hold freed objects, keeping their slabs active until allocation activity flushes them, and dirty pages wait to be purged; under jemalloc’s default purging, a 12 s pause was not enough for every arena. Once caches are flushed and dirty pages purged, the difference in kernel RSS between mixed and isolated routing matches the retained-slab difference: within 4% in a diagnostic run, in all 6 scored cells of a pre-registered replication on fresh seeds and all three page sizes, and within 3% on mimalloc (Appendices 11.2 and 11.3). Retained slabs are therefore memory the operating system sees, but retention can exceed the occupancy estimate for a while after long-lived objects die.

### 8.7 In Real Programs, Routing Pays Only When Its Conditions Hold

| **Workload** | **Scatter** | **Per-site routing** | **Why** |
|:---|:---|:---|:---|
| Redis, random deletes | 1.00 | 0–4% worse | survival not predictable at allocation |
| SQLite `speedtest1` | 0.00 | 3–21% worse | allocation order packs survivors |
| GCC compiling `sqlite3.c` | 0.13–0.35 | 1–13% worse (oracle: at most 2% better) | allocation order mostly packs survivors |
| Redis, long-lived connections | 0.00 | 1–10% worse | short-lived footprint at most one slab per class |
| nginx, keepalive connections | 0.00 | no change | long-lived pools in a size class of their own |
| Python batch job (constructed) | 0.15–0.49 | 54–71% better | large short-lived footprint in the same size class; predictable call sites |

Six replayed workloads: scatter index of one-arena retention (at 4 KiB; ranges are over page sizes for the Python job and over the course of the compile for GCC), and the change in retention during troughs under per-site routing, over the three page sizes. SQLite and GCC figures come from exploratory analysis. Details in Appendix A.4.

Table 3 summarizes six replayed workloads on five programs. Real programs span the range between the bounds: Redis under random deletes sits at the random end, where the occupancy estimate matched its retention within 1% at every page size, 3.5–4.2 times the packed minimum; the others sit at or near the packed end. In the five workloads that arose from ordinary use, lifetime routing recovered at most about 2%, for three reasons: allocation order already packed survivors (SQLite, GCC); short-lived objects were too few at any moment, or in different size classes, to scatter the long-lived ones (Redis with connections, nginx); or survival was random and could not be predicted when objects were allocated (Redis under deletes), where only compaction, such as Redis’s own active defragmentation, can help. Size classes act as a routing function of their own: objects of different sizes never share a slab.

Routing can only pay where short-lived objects build a large footprint in the same size classes as predictable long-lived ones. The sixth workload was constructed to meet that condition, and admitted only after a pilot passed the check of Section 6.3: a batch job, run on CPython’s interpreter and JSON parser with `PYTHONMALLOC=malloc`, that parses 500 JSON documents per peak, keeps them all alive, and after each parse creates a small summary record kept in a long-lived index. As predicted in advance, per-site routing cut trough retention by 54%, 71% and 63% at 4, 16 and 64 KiB pages, and by 80–89% in the records’ size class; routing by actual lifetime cut it further. The occupancy estimate was an upper estimate of one-arena retention, but its prediction of the size of the savings failed in both directions, because survivors were scattered less than at random. The workload is constructed, and bypassing pymalloc changes how a normal CPython process allocates, so this shows that routing pays when its conditions hold, not how often real programs create them.

To get a first indication of how often real programs meet the condition, we ran the check of Section 6.3 alone, measuring no routing outcomes, on eight further workloads fixed in advance: Python compiling and zipping its standard library, two SQLite `speedtest1` test sets, `git gc --aggressive` on the Redis source, `jq` filtering 200,000 JSON records, Redis list traffic, and nginx serving a 1 MiB file. Batch programs received phase markers at a fixed interval, so that long-lived meant outliving a time slice. None of the six scorable workloads met the footprint condition, and so none met both; call sites were predictable in four of them. One SQLite run finished within a single marker interval and could not be scored, and the other failed to run. The survey is small and its workloads were chosen for convenience, so it suggests the condition is uncommon rather than measuring how common it is. It also covers programs of modest size. Maas et al. found lifetime-aware allocation worthwhile in large C++ servers with 2 MiB huge pages \[16\], so we tested whether huge pages alone change the picture, with predictions committed before the run (after one smoke test of the new counter): we replayed all twelve traces counting the 2 MiB regions that hold a live object, the huge pages that could not be released if memory were returned in whole huge pages (lifetimes classified by the next marker in traces with markers, and by the 5% threshold in the three without). In the constructed batch job, huge pages roughly doubled the benefit of lifetime routing: oracle routing, measured here as 4 KiB pages holding live data averaged over the trough samples (a different measure from the slab counts above), cut retention by 43%, and by 82% counted as 2 MiB regions (22 to 4). In the eleven real traces, routing saved at most 15% at 2 MiB (redis-lists, 4.3 to 3.7 regions over three samples; GCC 8.8%, 11 to 10), no trace crossed from under 10% to over 20%, and in seven routing was worse at 2 MiB than at 4 KiB, because a second arena needs at least one huge page of its own: these programs’ heaps spanned only 3 to 92 huge pages, so one extra page cost up to a quarter of the total. Both predictions failed: routing saved at least as much at 2 MiB as at 4 KiB in only 5 of the 12 traces, not all, and no real trace crossed from under 10% to over 20% savings. Huge pages therefore magnify the benefit where the condition holds, and the fixed cost of isolation where it does not; whether large servers, whose heaps span thousands of huge pages, meet the condition more often remains open.

### 8.8 Summary of the Evidence

Table 4 lists every set of scored predictions, how many cells passed, and how the predictions were fixed before the runs. In total, 486 of 512 cells in the synthetic experiments pass, 209 of 216 of them in the Linux kernel. On real servers, 9 of 15 pass; the 6 failures are the predictions that routing would recover memory, in a workload that turned out to lack the short-lived footprint those predictions assume. In a gated workload that has that footprint, the routing predictions held and the savings-size predictions failed, 9 of 12 (Section 8.7 and Appendix A.4). The precision of the occupancy estimate depends on conditions: within a few percent when allocator housekeeping is controlled, and within about 20% when every realistic setting is combined.

| **Set** | **Pass** | **How the predictions were fixed** |
|:---|---:|:---|
| jemalloc baseline (C0) | 42 / 42 | written before the five-seed rerun; formula adopted after an exploratory sweep |
| jemalloc robustness (C1–C6) | 164 / 171 | written before the runs; hash recorded, not committed |
| mimalloc replication | 31 / 31 | committed before the runs |
| jemalloc round 2 | 30 / 37 | committed before the runs |
| jemalloc round 3 | 10 / 15 | committed before the runs; tolerances chosen after a diagnostic |
| Linux SLUB (kernel) | 209 / 216 | committed before the runs; the cache-size bound written after one mechanics check (Appendix A.6) |
| Total (synthetic experiments) | 486 / 512 |  |
| Trace replay, SQLite and GCC | not counted | committed before tracing; SQLite’s cells pass trivially and GCC’s are not scorable (Appendix A.4) |
| Trace replay, servers | 9 / 15 | committed before the main traces; routing-pays and savings predictions failed in all 6 cells, in a workload that lacked the short-lived footprint they assume |
| Trace replay, Python batch job | 9 / 12 | committed after a gated pilot, before the main trace; routing-pays predictions held, savings-size predictions failed |
| Trace replay, 2 MiB huge pages | 5 / 12, H2 failed | committed before the run; in 4 of 11 real traces routing saved at least as much at 2 MiB, never 20% (Appendix A.5) |

All scored predictions. Every failure is reported in Appendix A and in the experiment directories.

### 8.9 Limitations

- The workloads are synthetic. Placement, lifetimes and load shape are controlled, and in the random-placement conditions the occupancy estimate’s uniformity assumption holds by construction.

- The kernel experiment covers one kernel (Linux 6.8 on arm64, two CPUs) and two caches, with survivors chosen by the experiment rather than by a workload, and no routing variable. The dentry cache is shared with other processes, which caused all seven of its failures.

- The 16 KiB and 64 KiB jemalloc results come from builds with larger allocator pages, run on an arm64 Linux virtual machine with 4 KiB kernel pages, not from kernels with larger pages; mimalloc was tested at one page size.

- The baseline conditions bypass the thread cache and purge immediately. With all realistic settings together, the active-page prediction largely held; resident memory tracked it once dirty pages were purged, but under default purging the time until that happens varies by arena, and thread caches delay the release of freed objects. Retention can therefore exceed the occupancy prediction for a while after long-lived objects die, and even with caches flushed and pages purged, the estimate is accurate only to roughly $`\pm`$<!-- -->20% under the combined settings (Appendix A.2), against a few percent in controlled conditions.

- Twelve real-program workloads were analysed: six replayed under routing and six more put through the routing check only. Only one, constructed for the purpose, had a large footprint of short-lived objects in the same size classes as long-lived ones; there per-site routing cut slab retention by 54–71%, and oracle routing cut the 2 MiB regions held by 82%. The survey is small, chosen for convenience, and limited to programs whose heaps span at most about a hundred huge pages; large servers were not traced, and the occupancy formula did not predict the size of the savings. The trace replay is single-threaded and its oracle and per-site policies classify lifetimes using the whole trace.

## 9. Future Work

**Experiments.** Extend the survey of Section 8.7 to a larger and more systematically chosen set of programs, to measure how common the condition under which routing pays is; and develop an estimate of the savings that accounts for partial scattering, since random occupancy only estimates them from above in the programs traced. Compare routing with compaction (for example Redis’s active defragmentation) on workloads where survival cannot be predicted at allocation. Extend the measurements to kernels with 16 KiB and 64 KiB pages, to allocators that actually back spans with 2 MiB huge pages (the replay only counted 2 MiB regions holding live data), and beyond the kernel’s slab caches to other allocators without explicit routing, where only allocation order and threads route objects. Under combined realistic settings, identify the sources of the remaining error, such as long-lived objects that survive several load cycles and the small footprints of individual size classes.

**Attribution.** Granule-level tools show low occupancy but not which allocation pins a granule. Recording, for each retained granule, the allocation sites of its live objects and their overhang would distinguish near misses (an object freed shortly after the boundary, addressable by moving the boundary) from routing errors (an object outliving its granule by orders of magnitude). A prototype profiler along these lines is available at <https://github.com/blackwell-systems/drainability-profiler>; it has not yet been evaluated on production workloads.

**Static checking.** Ownership and region type systems \[29, 11\] enforce restricted forms of scope-bounded allocation, which are sufficient conditions for drainability when scopes correspond to granules. Which routing disciplines can be checked statically, and at what cost in precision, is open.

**Huge pages.** Measure amplification in allocators that return memory in whole 2 MiB or 1 GiB pages, and the interaction between slab-level and page-level retention in layered allocators.

## 10. Conclusion

In a non-relocating allocator, a granule can be reclaimed at its boundary exactly when every allocation in it has been freed by then. When routing respects that condition, retained memory is bounded by the open granules and caches. When it does not, retained memory is still bounded, by the number of live overhanging allocations multiplied by the granule size. Where it falls within that bound is predicted by the occupancy of those allocations over the allocator’s footprint, and depends on where in the allocation sequence they occur. The cost of misrouting a long-lived object is an amplification of its footprint by up to the ratio of granule size to object size, a ratio that grows with page and granule sizes. Unbounded growth requires a growing live population or an allocator that fails to reclaim granules that empty late. Experiments on jemalloc, mimalloc and the Linux kernel’s SLUB allocator, with predictions written before the runs, agree with these results: within a few percent in controlled conditions, and within about 20% with all realistic allocator settings combined, where thread caches and delayed purging add retention for a while after objects die. In traces of five real workloads, retention sat at or near the packed minimum except under random deletes, and lifetime-based routing recovered at most about 2%: allocation order and size classes already kept long-lived objects apart from short-lived ones, or survival could not be predicted. In a workload constructed so that short-lived objects build a large footprint around predictable long-lived ones, routing cut retention by more than half; that it would pay was predicted in advance, though not by how much. Counted in 2 MiB huge pages, the benefit there roughly doubled, while in real traces a second arena’s fixed cost often outweighed it. The amplification the model describes is real, and routing removes it when those conditions hold; a first survey of six further real workloads found none that creates them, which suggests the condition is uncommon, though a larger survey is needed to say how uncommon.


## Appendix A. Experimental Record

This appendix records the experiments, grouped by experiment, with every prediction set, failure and abandoned design. Section 8 summarizes the findings.

### A.1 jemalloc: Robustness Conditions (Round 1)

Before the robustness runs, a rule for each condition was written down, in terms of the measured $`V`$, together with the numbers it gives at the expected $`V`$. The runs were then scored against those rules without change. The predictions file was not committed to version control before these runs; its SHA-256 hash was recorded when it was written.

| **Condition** | **Pass** | **Prediction** |
|:---|---:|:---|
| C0: baseline, five seeds | 42 / 42 | occ$`(V, F)`$; isolated $`\lceil V/C \rceil`$ |
| C1: thread cache on | 42 / 45 | cache adds at most 3 slabs |
| C2: default purging, background thread | 5 / 6 | resident memory tracks active pages after purging |
| C3: two threads, separate arenas | 30 / 30 | $`2\,\textit{occ}(V/2, F)`$ |
| C4: placement (first, last, bursts of 8) | 42 / 45 | placement-specific rules (see text) |
| C5: four size classes | 30 / 30 | $`\sum_k \textit{occ}(V_k, F_k)`$ |
| C6: exponential lifetimes | 15 / 15 | occ$`(V(t), F)`$ at every trough sample |

Robustness conditions on jemalloc: 206 of 213 cells pass.

The placement rules in condition C4 were: allocated first, at most $`\lceil V/C \rceil + 2`$ slabs; allocated last, $`\min(V, \lceil 16{,}384/(C-1) \rceil)`$; bursts of 8 at a random point, the occupancy of the bursts, each covering $`1 + 7/C`$ slabs on average.

The seven failures are as follows. With the thread cache on, the cache held up to 7 slabs beyond the occupancy prediction, not the predicted 3; the occupancy prediction itself remained within about 3%. Under default purging at 4 KiB pages, the mixed–isolated difference in resident memory varied by up to 1 MiB across samples, against an active-page difference of about 150 KiB, so the effect was below the noise of the measurement; at 64 KiB, where the difference is about 2 MiB, resident memory tracked active pages within 15% as predicted. With bursts at $`p = 1`$, the 3,200 long-lived objects occupy enough slots to enlarge the footprint beyond $`F`$, and retention exceeded the prediction by 11–16%; replacing $`F`$ by $`(16{,}384 + V)/C`$ brings all three cells within about 6%, but that correction was made after seeing the data.

**Placement.** When long-lived objects were allocated first in a request, jemalloc placed them in the oldest pinned slab and they packed together: 3.2 retained slabs at 4 KiB and $`p = 0.1`$, against about 40 for random placement, close to isolated routing with no change of arena. When they were allocated last, each landed in a fresh slab until the cap: 400 retained slabs at 4 KiB and $`p = 1`$, against 331 for random placement. This is the behaviour Section 4.3 describes: the order of allocation within a shared arena acts as routing.

### A.2 jemalloc: Follow-up Rounds and Diagnosis

**Round 2.** A second set of predictions was committed to version control before its runs. The burst correction, found after the fact above, was tested on burst sizes of 4, 16 and 32 (round 1 used 8): it passed 24 of 27 cells, against 13 of 27 for the uncorrected rule; the three failures, at 4 KiB with dense bursts spanning several slabs, exceeded the prediction by 8–18%. With every realistic setting enabled at once (thread cache, default purging with a background thread, two threads, four size classes and exponential lifetimes), the occupancy prediction for the difference in active pages between mixed and isolated routing passed 5 of 6 cells; the failure missed the tolerance by under one slab, and at 64 KiB the measured difference ran 2–9 slabs above the prediction in every cell. Under these default settings, however, jemalloc’s estimate of resident memory tracked the active-page difference in only 1 of 4 cells, deviating by $`-33\%`$ to $`+15\%`$ at 64 KiB. A follow-up diagnostic, run after these results and therefore not a confirmed prediction, traced both deviations to allocator housekeeping. jemalloc’s background purging had not finished within the 12 s pause, unevenly across arenas, so unpurged dirty pages shifted the resident difference by several MiB; with an explicit purge, both jemalloc’s resident estimate and kernel RSS matched the active-page difference within 4%. And freed long-lived objects stayed in the shared thread cache during troughs, keeping their slabs active; with the caches flushed, the occupancy prediction for the active-page difference was within 3–6% at 64 KiB.

**Round 3.** A third set of predictions, committed before its runs but with tolerances chosen after the diagnostic, repeated that configuration (caches flushed and dirty pages purged at the pause, every realistic setting on) on fresh seeds and all three page sizes. Kernel RSS matched the active-page difference in all 6 cells where that difference was at least 1 MiB, so retained slabs do become resident memory once the allocator’s housekeeping has run. The occupancy prediction, however, met its tolerance of 8% or 3 slabs in only 4 of 9 cells, with deviations from $`-20\%`$ to $`+15\%`$; the 3–6% agreement of the diagnosis did not replicate at that precision. Under the combined realistic settings, the estimate is accurate to roughly $`\pm`$<!-- -->20%.

### A.3 mimalloc Replication

mimalloc 2.1.2 places small objects in 64 KiB pages, each holding 256 blocks of 256 bytes, the same geometry as the 64 KiB jemalloc build ($`F = 64`$). The workload was the same; mixed routing used one heap and isolated routing a second heap for long-lived objects, and pages holding live blocks were counted with `mi_heap_visit_blocks`. Predictions for every condition were committed to version control after a smoke test with $`p = 0`$ only and before any run with long-lived objects.

All 31 cells pass. Mixed retention followed occ$`(V, F)`$ within 3% in all seven cells; the isolated long-lived heap held $`\lceil V/256 \rceil`$ pages and the request heap none; occupancy held at every trough sample with exponential lifetimes; and in the five cells where the predicted difference was at least 1 MiB, the difference in resident memory between mixed and isolated routing matched the retained-page difference times 64 KiB within 3%. At $`p = 0.1`$, jemalloc retained 31.0 slabs and mimalloc 28.6 pages, against predictions of about 30. Exploratory placement runs, for which no prediction was made, showed the same effect as on jemalloc: allocated first, long-lived objects packed into one or two pages at every $`p`$; allocated last, each occupied its own page up to the cap.

### A.4 Trace Replay

**Redis** (development trace, exploratory): two cycles of loading 200,000 keys with 256-byte values and deleting about 90% of them at random. At troughs, measured slabs matched random occupancy within 1% at every page size (6,578 against 6,582 at 4 KiB; 438 against 439 at 64 KiB), 3.5–4.2 times the packed minimum. Surviving keys are a random subset of keys packed together at peak, which is the estimate’s assumption. Neither routing reduced retention: deleted and surviving keys come from the same call sites and are equally long-lived when allocated, so no routing rule separates them. In this regime the remedy is compaction, such as Redis’s own active defragmentation.

**SQLite and GCC** (held out): predictions were committed before these programs were traced, but the pre-registered design proved uninformative. The sampling interval yielded only two samples for SQLite’s short trace, whose single trough sample (the end of the run, with about one live slab) passes trivially; and GCC’s live memory never fell below half of its peak, so it had no trough samples to score. Exploratory analysis shows SQLite `speedtest1` at the packed minimum (scatter index 0.00; random occupancy overestimates by up to 65%) and GCC compiling `sqlite3.c` close to it (scatter index about 0.13–0.35). Neither benefits from isolation: oracle routing saved at most 2.2% in GCC, and per-site routing was worse than one arena in both (by up to 21% in SQLite at 64 KiB), because of the second arena’s own overhead.

**Servers with long-lived connections.** (pre-registered, committed before the main traces were recorded, after a pilot that was profiled but not replayed): intending a favourable case for routing, we traced Redis while 2,000 client connections opened gradually during peak GET traffic and stayed open through the trough, and nginx under the same connection pattern as a control. The tracer marked phase boundaries on a signal from the workload, so trough windows were exact. In the pilot, the per-site rule identified Redis’s long-lived allocations almost perfectly. Even so, trough retention under one arena was already at the packed minimum (scatter index 0.00 at every page size), and per-site routing was 0.7–10% worse than one arena. The predictions that routing saves at least 20%, and that the occupancy formula predicts the savings within 25%, failed in all 3 cells each. A check made after scoring shows why: during the peaks, short-lived objects in each size class numbered at most about 100 at any moment and fitted in a single slab, because each command’s temporary objects are freed almost immediately. With a short-lived footprint of one slab per class, long-lived objects cannot be scattered, and the occupancy formula’s assumption of a large footprint did not hold. The workload tested whether long-lived allocations come from predictable call sites (they do), but not the other condition for routing to pay; the pilot checked only the first. This is a limitation of the workload design rather than evidence that routing cannot pay. nginx was packed and unaffected by routing, as predicted for a design that already allocates from per-connection and per-request pools; its long-lived allocations (connection pools) fell in a size class that held no short-lived objects at all, so jemalloc’s size classes already separated them. The upper-estimate prediction held in all 6 cells.

**A workload with a large short-lived footprint** (pre-registered). The server traces showed that routing can only pay if short-lived objects build a large footprint in the same size classes as predictable long-lived ones. For this workload, a pilot had to pass a gate on exactly those conditions (Section 6.3), computed from footprints and call-site profiles without looking at routing outcomes, before predictions were committed. Long-lived was defined as still alive at the next phase marker, because a threshold measured in events misclassified the temporaries of long batches. A Redis workload with large set unions failed the gate by construction (the temporary union cannot outgrow the long-lived sets it reads), and two Python configurations failed it before a third passed: a batch job, run on CPython’s interpreter and JSON parser with `PYTHONMALLOC=malloc`, that parses 500 JSON documents per peak, keeps them all alive, and after each parse creates a small summary record kept in a long-lived index. In the pilot, the 893 records allocated in a peak needed 14 slabs packed, against a short-lived footprint of 3,797 slabs in their size class, and the call-site rule caught 86% of long-lived allocations while misrouting 0.04% of short-lived ones.

In the main trace, recorded after the predictions were committed, per-site routing cut trough retention by 54%, 71% and 63% at 4, 16 and 64 KiB pages (1,207 to 561, 780 to 230, and 303 to 112 slabs), and by 80–89% in the records’ size class; routing by actual lifetime cut it further, to 450, 157 and 68 slabs. One arena retained 2.7 times as much as lifetime routing at 4 KiB and 4.5 times at 64 KiB, so the amplification grew with page size. The predictions that routing would cut the record class by at least half, cut the total by at least 10%, and that one arena stays below 1.10 times random occupancy all held (9 of 9 cells). The prediction of the size of the savings from the occupancy formula failed in all 3 cells, in both directions: survivors were scattered less than at random (scatter index 0.15–0.49), so the formula overstated retention under one arena at 4 KiB and overstated the short-lived remainder under routing at 64 KiB. The workload is constructed, and bypassing pymalloc changes how a normal CPython process allocates, so this shows that routing pays when the conditions hold, not how often real programs create them.

### A.5 Routing-Condition Survey and Huge Pages

**Survey** (plan committed before any survey trace). Eight workloads were fixed in advance and put through the check of Section 6.3 only, with no routing outcomes measured. Batch programs received a phase marker every 0.5 or 1 s; the servers were marked between load phases. Results, footprint condition (short-lived peak against 10 times the packed long-lived size): Python compileall, 285 against 2,610 slabs; Python zipfile, 17 against 290; `git gc`, 5 against 740; `jq`, 1 against 4,930; Redis lists, 1 against 20; nginx serving a large file, no long-lived objects allocated during the first phase. All six fail; call sites were predictable (at least 80% of long-lived allocations caught, at most 5% of short-lived misrouted) in zipfile, `git gc`, Redis lists and nginx. One SQLite test set finished within one marker interval and the other exited with an error. A later recheck sampling each first phase at least 100 times changed the footprints by at most 3 slabs.

**Huge pages** (predictions committed before the run, after one smoke test of the new counter). H1, that oracle routing saves at least as much at 2 MiB as at 4 KiB (within 2 points), held in 5 of 12 traces: the constructed batch job (43% to 82%), GCC (0.4% to 8.8%), Redis with connections ($`-`$<!-- -->0.2% to 4.5%), Redis lists ($`-`$<!-- -->0.3% to 15.4%, over three samples) and `jq` (both about 0%). It failed in Redis under deletes, SQLite, nginx, Python compileall and zipfile, `git gc` and nginx serving a large file, where savings at 2 MiB ranged from $`-`$<!-- -->4.7% to $`-`$<!-- -->25.5%. H2, that some real trace would have savings under 10% at 4 KiB and at least 20% at 2 MiB, failed.

### A.6 Linux SLUB

Predictions (`experiments/linux-slab/PREDICTIONS.md`) were committed before the scored runs. One unscored mechanics check was run first, with no survivors; the bound on cached empty slabs was written after seeing its two numbers (7 and 12). The 36 random-survivor cells scored against Yao’s formula (tolerance 2% or 10 slabs) and the 36 against Cardenas’s (3% or 10 slabs) all passed, as did all 60 cached-slab cells. Packed survivors passed 10 of 12 cells and one-per-slab survivors 9 of 12, with tolerances of 2 slabs below and 5 above; the five failures, all in the dentry cache, were 3 to 4 slabs below the bound. Survivor accounting passed 58 of 60 cells; the two failures, also in the dentry cache, were off by 473 and 46 objects. Because the one-per-slab pattern guarantees exactly $`V`$ slabs holding test files, a count below $`V`$ can only come from the baseline, so we attribute these failures to other processes’ dentries being created or reclaimed during the run, and report them as failures.

## References

\[1\]  
D. A. Barrett and B. G. Zorn. Using lifetime predictors to improve memory allocation performance. In *Proc. ACM SIGPLAN PLDI*, pp. 187–196, 1993.

\[2\]  
J. Bonwick. The slab allocator: An object-caching kernel memory allocator. In *Proc. USENIX Summer 1994 Technical Conference*, pp. 87–98, 1994.

\[3\]  
A. F. Cardenas. Analysis and performance of inverted data base structures. *Communications of the ACM*, 18(5):253–263, 1975.

\[4\]  
J. Evans. Scalable memory allocation using jemalloc. Facebook Engineering blog, January 3, 2011. <https://engineering.fb.com/2011/01/03/core-infra/scalable-memory-allocation-using-jemalloc/>.

\[5\]  
K. Fraser. *Practical Lock-Freedom*. PhD dissertation, University of Cambridge, 2004.

\[6\]  
M. Gorman and A. Whitcroft. Supporting the allocation of large contiguous regions of memory. In *Proc. Ottawa Linux Symposium*, vol. 1, pp. 141–152, 2007.

\[7\]  
B. Gregg. Brendan Gregg’s homepage (performance and observability tools and writing). <https://www.brendangregg.com/>.

\[8\]  
D. R. Hanson. Fast allocation and deallocation of memory based on object lifetimes. *Software: Practice and Experience*, 20(1):5–12, 1990.

\[9\]  
T. E. Hart, P. E. McKenney, A. Demke Brown, and J. Walpole. Performance of memory reclamation for lockless synchronization. *Journal of Parallel and Distributed Computing*, 67(12):1270–1285, 2007.

\[10\]  
A. H. Hunter, C. Kennelly, P. Turner, D. Gove, T. Moseley, and P. Ranganathan. Beyond malloc efficiency to fleet efficiency: A hugepage-aware memory allocator. In *Proc. 15th USENIX OSDI*, pp. 257–273, 2021.

\[11\]  
T. Jim, J. G. Morrisett, D. Grossman, M. W. Hicks, J. Cheney, and Y. Wang. Cyclone: A safe dialect of C. In *Proc. USENIX Annual Technical Conference*, pp. 275–288, 2002.

\[12\]  
M. S. Johnstone and P. R. Wilson. The memory fragmentation problem: Solved? In *Proc. ACM SIGPLAN ISMM*, pp. 26–36, 1998.

\[13\]  
D. Leijen, B. Zorn, and L. de Moura. mimalloc: Free list sharding in action. In *Proc. APLAS*, pp. 244–265, 2019.

\[14\]  
Linux kernel source, `mm/slub.c` (free path and `min_partial`). <https://git.kernel.org/pub/scm/linux/kernel/git/torvalds/linux.git/tree/mm/slub.c>.

\[15\]  
J. D. C. Little. A proof for the queuing formula: $`L = \lambda W`$. *Operations Research*, 9(3):383–387, 1961.

\[16\]  
M. Maas, D. G. Andersen, M. Isard, M. M. Javanmard, K. S. McKinley, and C. Raffel. Learning-based memory allocation for C++ server workloads. In *Proc. 25th ACM ASPLOS*, pp. 541–556, 2020.

\[17\]  
P. E. McKenney and J. Slingwine. Efficient kernel memory allocation on shared-memory multiprocessors. In *USENIX Conference Proceedings*, pp. 295–306, Berkeley, CA, February 1993. USENIX Association. Available: <http://www.rdrop.com/users/paulmck/scalability/paper/mpalloc.pdf> \[Viewed January 30, 2005\].

\[18\]  
P. E. McKenney, J. Slingwine, and P. Krueger. Experience with an efficient parallel kernel memory allocator. *Software: Practice and Experience*, 31(3):235–257, 2001. A version dated June 4, 2002 is available at the URL given for \[17\].

\[19\]  
P. E. McKenney. Unraveling RCU-usage mysteries (fundamentals). Linux Foundation Mentorship Series, December 7, 2021. <https://linuxfoundation.org/webinars/unraveling-rcu-usage-mysteries/>. Slides: <http://www2.rdrop.com/~paulmck/RCU/RCUusageFundamental.2021.12.07a.LF.pdf>.

\[20\]  
P. E. McKenney. Unraveling RCU-usage mysteries (additional use cases). Linux Foundation Mentorship Series, February 23, 2022. <https://linuxfoundation.org/webinars/unraveling-rcu-usage-mysteries-additional-use-cases/>. Slides: <https://events.linuxfoundation.org/wp-content/uploads/2022/02/RCUusageAdditional.2022.02.22b.LF-1.pdf>.

\[21\]  
M. M. Michael. Hazard pointers: Safe memory reclamation for lock-free objects. *IEEE Transactions on Parallel and Distributed Systems*, 15(6):491–504, 2004.

\[22\]  
A. Panwar, A. Prasad, and K. Gopinath. Making huge pages actually useful. In *Proc. 23rd ACM ASPLOS*, pp. 679–692, 2018.

\[23\]  
B. Powers, D. Emery, and E. D. Berger. Mesh: Compacting memory management for C/C++ applications. In *Proc. 40th ACM SIGPLAN PLDI*, pp. 333–346, 2019.

\[24\]  
J. M. Robson. An estimate of the store size required for dynamic storage allocation. *Journal of the ACM*, 18(3):416–423, 1971.

\[25\]  
J. M. Robson. Worst case fragmentation of first fit and best fit storage allocation strategies. *The Computer Journal*, 20(3):242–244, 1977.

\[26\]  
J. D. Slingwine and P. E. McKenney. Apparatus and method for achieving reduced overhead mutual exclusion and maintaining coherency in a multiprocessor system utilizing execution history and thread monitoring. US Patent 5,442,758, August 1995. Assigned to International Business Machines Corp. <https://www.google.com/patents/US5442758>.

\[27\]  
J. D. Slingwine and P. E. McKenney. Apparatus and method for achieving reduced overhead mutual exclusion and maintaining coherency in a multiprocessor system utilizing execution history and thread monitoring. US Patent 5,727,209, March 1998. Assigned to International Business Machines Corp. <https://www.google.com/patents/US5727209>.

\[28\]  
A. Hunter and C. Kennelly. Temeraire: Hugepage-aware allocator. TCMalloc design documentation. <https://google.github.io/tcmalloc/temeraire.html>.

\[29\]  
M. Tofte and J.-P. Talpin. Region-based memory management. *Information and Computation*, 132(2):109–176, 1997.

\[30\]  
P. R. Wilson, M. S. Johnstone, M. Neely, and D. Boles. Dynamic storage allocation: A survey and critical review. In *Proc. International Workshop on Memory Management (IWMM)*, LNCS 986, pp. 1–116, 1995.

\[31\]  
S. B. Yao. Approximating block accesses in database organizations. *Communications of the ACM*, 20(4):260–261, 1977.

\[32\]  
K. Zhao, K. Xue, Z. Wang, D. Schatzberg, L. Yang, A. Manousis, J. Weiner, R. van Riel, B. Sharma, C. Tang, and D. Skarlatos. Contiguitas: The pursuit of physical memory contiguity in datacenters. In *Proc. 50th ACM/IEEE ISCA*, 2023.

\[33\]  
Z. Zhou, V. Gogte, N. Vaish, C. Kennelly, P. Xia, S. Kanev, T. Moseley, C. Delimitrou, and P. Ranganathan. Characterizing a memory allocator at warehouse scale. In *Proc. 29th ACM ASPLOS*, pp. 192–206, 2024.

------------------------------------------------------------------------

*If you use this work, please cite:*

Blackwell, D. (2026). Drainability: Lifetime Alignment and Retention Amplification in Coarse-Grained Memory Reclamation. Preprint. `doi:10.5281/zenodo.18653776`

    @misc{blackwell2026drainability,
      title   = {Drainability: Lifetime Alignment and Retention
                 Amplification in Coarse-Grained Memory Reclamation},
      author  = {Blackwell, Dayna},
      year    = {2026},
      doi     = {10.5281/zenodo.18653776},
      howpublished = {Preprint},
      license = {CC-BY-4.0}
    }

*Licensed under CC-BY-4.0.*
