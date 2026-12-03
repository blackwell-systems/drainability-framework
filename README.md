[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.18653776.svg)](https://doi.org/10.5281/zenodo.18653776)

**Part of the [Drainability Project](https://github.com/blackwell-systems/drainability)**: theory and measurement tools for structural memory retention

# Drainability: Lifetime Alignment and Retention Amplification in Coarse-Grained Memory Reclamation

**Dayna Blackwell, 2026 (revised version 4)**

## Abstract

Coarse-grained, non-relocating memory allocators (slab allocators, region and arena allocators, and allocators that free memory at epoch boundaries) reclaim memory in units we call *granules*. A granule can be reclaimed only when it holds no live allocations, so a single long-lived allocation can retain an entire granule. We define *drainability*: a granule is drainable if every allocation routed to it is freed by the granule’s reclaim boundary, the point at which the allocator or program asks for the granule to be reclaimed.

We give three results and an estimate. (1) **Alignment.** A granule is reclaimable at its reclaim boundary if and only if it is drainable; this follows directly from the definitions. (2) **Bounded retention under drainability.** If every closed granule is drainable, retained memory is bounded by the open granules plus the allocator’s caches, a bound that does not grow with uptime but does grow with the number of CPUs or threads when caches are per-CPU. (3) **Retention bound under violation.** In any non-relocating allocator that reclaims empty granules, the number of retained closed granules never exceeds the number of live allocations that have outlived their granule’s boundary. Retained memory is therefore bounded by that count multiplied by the granule size. (4) **Steady state and amplification (an estimate).** Under stationary conditions the expected number of retained granules is the rate at which granules close with an overhanging allocation multiplied by the mean overhang time; the memory cost per overhanging allocation is roughly the granule size divided by the object size.

The consequence is that lifetime misalignment does not by itself cause unbounded growth. It multiplies the memory footprint of long-lived allocations by a factor of up to the granule size divided by the object size. That factor grows as granules grow, for example when allocators back their spans with 2 MiB or 1 GiB pages, which makes lifetime-aligned routing increasingly important. Unbounded growth requires either a growing population of live allocations or an allocator that never reclaims granules that empty after their boundary. An earlier version of this report claimed unbounded growth under violation and presented experiments as validation; that claim was incorrect and those experiments are withdrawn (Section 8).

> **Revision note (version 4).** Version 3 of this report stated that drainability violation produces retained memory that grows at least linearly and without bound, and that there is no regime between constant and unbounded retention. That statement is wrong whenever allocations have finite lifetimes and the live population is bounded: each retained granule must contain a live allocation, so retention is bounded by the live population multiplied by the granule size (Theorem 3). Version 3 also presented a parametric sweep and a two-point experiment as validation. On re-examination, the sweep’s harness performed no epoch advances or closes, and the two-point comparison used runs of different lengths and a metric that does not count retained granules. Both are withdrawn. The list of changes at the end of this report gives details.

## 1. Introduction

Consider a long-running service built on a slab or arena allocator. Every allocation is eventually freed, so Valgrind and AddressSanitizer report nothing. A heap profiler reports a modest, stable volume of live data. Yet resident memory sits many times above that live volume, rises when the number of connected clients rises, and falls only when clients disconnect or the service restarts. Tuning cache flush intervals and free-list capacities makes little difference.

One cause of this pattern is the subject of this paper. Coarse-grained allocators organize memory into reclamation units (slabs, regions, arenas, or the memory freed at an epoch boundary), which we call *granules*. A granule can be returned to the system only when it contains no live allocations. If a long-lived object is placed in a granule whose other contents are short-lived, the object holds the whole granule after its neighbours are freed. The memory cost of that object is then the granule, not the object.

This paper isolates the condition under which that does not happen, which we call *drainability*, and quantifies what happens when it fails. The results are deliberately modest in form. The alignment theorem is a direct consequence of the definitions. The retention bound under violation is close to immediate as well. Its value is that it corrects a tempting overstatement, including one made in an earlier version of this report: lifetime misalignment with finite lifetimes produces *bounded but amplified* retention, not unbounded growth. The useful quantities are the amplification factor and the steady-state level, and both depend on the granule size, which in practice has been increasing.

**Contributions.**

- A model with an operational definition of the reclaim boundary (Section 2).

- The alignment theorem and the bound on retention when routing is drainable (Sections 3 and 4).

- A bound on retention when routing is not drainable, a steady-state estimate, and an amplification factor that grows with granule size (Section 4).

- A discussion of remedies, including routing, granule sizing, and allocator configuration, and of how the model does and does not apply to RCU and related techniques (Section 6).

**Scope.** The framework applies to allocators that do not relocate live objects across granules. Compacting collectors can evacuate live objects and are outside its scope (Section 6.4). This report contains no empirical validation; Section 8 describes what was withdrawn and what an adequate experiment would need.

## 2. Model

### 2.1 Allocations, Granules, and Routing

Let $`\mathbf{A}`$ be the set of allocations and $`\mathbf{G}`$ the set of granules. We use *granule* for any unit of memory that the allocator reclaims as a whole: a slab \[2\], a region or arena \[5, 25\], a page in a layered allocator \[14\], a huge page backing an allocator span, or the set of memory blocks freed together at an epoch boundary.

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

**Eager reclamation.** Many allocators instead reclaim a granule when it becomes empty, subject to a bounded cache. Linux’s SLUB allocator discards a slab that becomes empty if its node already holds at least a configured minimum number of partial slabs, and otherwise keeps it on the partial list \[11\]. The coalesce-to-page layer of McKenney and Slingwine’s allocator returns a page to the system once all of its blocks are free \[14, 15\]. Where such an allocator retires a granule from further allocation at some point, we take that point as $`t_{\textit{reclaim}}(g)`$ and the definitions below apply. Where it does not, drainability is not the useful lens, but the counting argument of Theorem 3 still gives a weaker statement: the number of non-empty granules never exceeds the number of live allocations, so retained memory is at most the live allocation count multiplied by the granule size.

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

1.  **Bounded caches.** Empty memory held in free lists or caches is at most $`K`$ bytes. In allocators with per-CPU or per-thread caches, $`K`$ grows with the number of CPUs or threads $`P`$: for example $`K = P \cdot K_{\textit{cpu}} + K_{\textit{global}}`$. In the allocator of \[15\], each per-CPU cache holds up to twice a configured target number of blocks per size, and the global layer up to twice a second target.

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

The bound is elementary: a system needs at least one live allocation per retained granule, so retention is at most the number of such allocations multiplied by the granule size. Unbounded growth therefore requires one of the following: a live population of overhanging allocations that itself grows without bound (a logical leak, or a working set that grows); or an allocator that violates Assumption 1(b).

The statement that version 3 of this report presented as a theorem survives only as a conditional consequence:

<div id="prop:linear" class="proposition">

**Proposition 1** (Conditional linear retention). *Let $`m(t)`$ be the number of granules closed by time $`t`$. If for all $`t \geq t_0`$ at least $`p \cdot m(t)`$ granules are retained at $`t`$, then $`|V(t)| \geq p \cdot m(t)`$ for all $`t \geq t_0`$.*

*Proof.* Immediate from $`N_{\textit{ret}}(t) \leq |V(t)|`$. ◻

In words: retention that grows linearly with the number of granule closes requires a population of live overhanging allocations that grows at the same rate. That describes a growing live set, not misalignment with a stable live set.

### 4.3 Steady State and Transients

Theorem 3 bounds retention by the live overhanging population. The size of that population depends on how often granules close with overhanging allocations and how long the overhang lasts. The following is an estimate under explicit assumptions, not a general theorem.

Suppose granules close at rate $`\mu`$, each closed granule independently contains an overhanging allocation with probability $`p`$ (the *violation fraction*), at most one overhanging allocation per granule, and the overhang durations $`D`$ are independent with finite mean $`\mathbb{E}[D]`$. A retained granule then corresponds to a customer in an infinite-server queue with arrival rate $`p\mu`$ and service time $`D`$. By Little’s law \[12\], the time-average number of retained granules is
``` math
\overline{N_{\textit{ret}}} = p \, \mu \, \mathbb{E}[D],
```
and the time-average retained memory is approximately $`p \, \mu \, \mathbb{E}[D] \cdot \bar{S}`$, where $`\bar{S}`$ is the mean memory retained per pinned granule.

If closes form a Poisson process starting at time 0, the expected number at time $`t`$ is
``` math
\mathbb{E}[N_{\textit{ret}}(t)] = p\mu \int_0^t \Pr[D > u]\, du ,
```
which grows approximately linearly, at rate $`p\mu`$, while $`t`$ is small compared with typical overhangs, and approaches $`p\mu\,\mathbb{E}[D]`$ afterwards. For a fixed overhang $`D = d`$, retention grows linearly until $`t = d`$ and is flat thereafter. A measurement window shorter than the overhang therefore shows linear growth even though the system is headed for a plateau. Experiments intended to distinguish the regimes must run for several overhang durations.

If several overhanging allocations can share a granule, the count of distinct retained granules is smaller than the estimate above, by at most a factor of $`C_{\max}`$ (Theorem 3).

### 4.4 Amplification

Define the *amplification* at time $`t`$ as the ratio of memory in retained granules to the live bytes of overhanging allocations:
``` math
\alpha(t) = \frac{\sum_{g \text{ retained}} S_g}{\sum_{a \in V(t)} \textit{size}(a)} .
```
When each pinned granule holds one overhanging object of size $`s`$, $`\alpha \approx \bar{S}/s`$. Under lifetime-aligned routing, the same long-lived objects would occupy their own granules at close to their own size, so the excess memory attributable to routing is approximately $`|V(t)| \cdot (\bar{S} - s)`$.

Illustrative values for a 256-byte overhanging object are 16 for a 4 KiB slab, 256 for a 64 KiB arena, 8,192 for a 2 MiB huge page, and about $`4 \times 10^{6}`$ for a 1 GiB page. Whether a pinned granule actually retains its full size depends on the allocator. An arena typically retains all of its memory. A pinned slab can reuse its free slots for later allocations of the same size class, which reduces the effective cost when demand refills those slots. Physical memory within a pinned virtual range can sometimes be released page by page or remapped \[19\]. The amplification factor is therefore an upper bound on the per-object cost, reached by arena-style granules.

The trend in granule size matters. Allocators increasingly manage memory in huge pages to reduce TLB misses. TEMERAIRE, for example, is a hugepage-aware TCMalloc whose design notes observe that every allocation on a huge page must be freed for the page to become empty, and which releases parts of mostly-empty huge pages only as a last resort \[7, 24\]. Maas et al. report persistent heap fragmentation of up to 2$`\times`$ in C++ servers from long-lived objects allocated during peak usage, and manage a huge-page heap by predicted object lifetime \[13\]. Under the bound of Theorem 3, the worst-case memory cost of misrouted long-lived allocations scales linearly with the granule size. As granules grow, lifetime-aligned routing matters more.

### 4.5 Summary of Regimes

| **Condition** | **Retention** |
|:---|:---|
| Drainable routing | At most $`G_{\textit{open}} S_{\max} + K`$ (Theorem 2). |
| Non-drainable routing, bounded live population, finite overhang | Bounded by $`\lvert V(t)\rvert \, S_{\max}`$ (Theorem 3); about $`p\mu\,\mathbb{E}[D]\,\bar{S}`$ in steady state; amplification up to $`\bar{S}/s`$. |
| Growing live population (including never-freed allocations) | Grows with the live population, amplified by up to $`\bar{S}/s`$. |
| Allocator does not reclaim granules that empty after their boundary | Can grow without bound with a bounded live population; violates Assumption 1(b). |

## 5. Failure Modes and Diagnosis

Two failure modes inflate memory in coarse-grained allocators.

**Logical leak.** Some allocation is never freed: $`\exists a: t_{\textit{free}}(a) = \infty`$. Object-level tools such as Valgrind and AddressSanitizer report it.

**Structural retention.** All allocations are freed, but some outlive their granule’s boundary, so granules are retained beyond the memory their live contents need. Earlier versions of this report called this a “structural leak”; we now avoid that term because, with a bounded live population, the retention is bounded (Corollary 1).

Structural retention is not reported by object-level leak detectors, because every allocation is matched by a free. It is, however, visible to granule-level tools. On Linux, `/proc/slabinfo` reports active and total objects per slab cache, so a cache whose total objects greatly exceed its active objects is holding partially occupied slabs. When RCU defers frees, the drgn script `tools/rcu/rcu-cbs.py` in the Linux kernel source reports the number of outstanding RCU callbacks. The broader observability tooling described by Gregg \[4\] covers many related measurements. What these tools generally show is the symptom (low occupancy of retained granules); attributing a retained granule to the allocation site of the object that pins it requires per-granule instrumentation, discussed in Section 9.

**Remedies.**

| **Remedy** | **Effect in the model** |
|:---|:---|
| Lifetime-aligned routing | Removes overhanging allocations; retention as in Theorem 2. |
| Smaller granules | Reduces $`\bar{S}`$ and hence amplification, at the cost of more tracking overhead and, for pages, more TLB pressure. |
| Configuration that changes routing | Can change $`p`$, for better or worse; see below. |
| Shorter overhang | Reduces $`\mathbb{E}[D]`$ and hence the steady-state level. |
| Cache flushing, free-list sizing | Changes $`K`$; does not change the retained-granule term. |

Some allocator configuration does change routing or granule size, and so can change structural retention. On Linux, the `slab_nomerge` boot parameter (formerly `slub_nomerge`) disables the merging of slab caches with similar object sizes. The kernel documentation motivates it chiefly by heap hardening, but its effect in this model is to stop objects from different caches, which may have very different lifetimes, from sharing slabs. The `slab_min_order`, `slab_max_order`, and `slab_min_objects` parameters change the slab order, and therefore the granule size $`S`$. Version 3 of this report claimed that structural retention “cannot be remediated by allocator tuning”; that claim was too strong.

## 6. Discussion

### 6.1 Is the Lifetime Known at Allocation Time?

Lifetime-aligned routing requires deciding, when an object is allocated, which granule’s boundary it will fit within. Often this is straightforward: the lifetime follows from the object’s type (per-type slab caches \[2\]), from the scope that allocates it (per-request arenas \[5\]), or from its allocation site, which has long been used to predict lifetimes \[1, 13\]. Wilson et al. \[26\] survey the program behaviour, including phase behaviour, that makes such prediction work.

It is not always possible. An object allocated as part of a request may later be retained in a cache, or a connection may turn out to be long-lived only after the fact. Options then include copying the object into a longer-lived granule when its lifetime changes (a programmer-directed relocation), reducing granule size to limit amplification, or accepting a bounded amplification cost. The framework does not say which is best; it says what each costs.

### 6.2 A Worked Example

Consider an HTTP service that allocates each request’s objects from a per-request arena of 64 KiB and resets the arena when the response completes. When a client connects, the service allocates a 512-byte connection object (TLS state, identity, rate-limit counters) from whichever request arena is active. Connections last minutes to hours; requests last milliseconds.

Each arena that serves a new connection is pinned until that connection closes. With $`N`$ concurrent connections that were allocated this way, retention is about $`N \times 64`$ KiB, against $`N \times 512`$ bytes of live connection data: an amplification of 128. At 10,000 connections that is about 625 MiB of retained arenas holding about 5 MiB of live data. Resident memory tracks the number of open connections, not the request rate, and plateaus when the connection count does. Every object is freed eventually, so object-level leak detectors report nothing, while the heap profile shows live data far below resident memory.

The remedy is a routing change: allocate connection objects from a connection-scoped arena (or a dedicated slab cache), so that every request arena drains at reset.

    fn accept_connection(conn_arena: &Arena) {
        let conn = conn_arena.alloc::<ConnMetadata>();
        connection_pool.register(conn);
    }

    fn handle_request(req_arena: &Arena) {
        let req = req_arena.alloc::<RequestData>();
        process(req);
    }   // req_arena reset: drainable

### 6.3 RCU, Epoch-Based Reclamation, and Deferred Freeing

Version 3 of this report described epoch-based reclamation (EBR) as a coarse-grained allocator on a par with slabs and arenas, and described a stalled reader as a drainability violation. Both descriptions were inaccurate.

EBR is a family of techniques for implementing read-copy update (RCU) \[22, 23, 3, 6\], and RCU is used for much more than memory reclamation \[16, 17\]. In RCU, what delays the end of a grace period is a reader in a read-side critical section, not an allocation routed to a granule. A reader that never exits its critical section is a bug, whereas an allocation that is never freed may be entirely legitimate. And a stalled reader delays the completion of the grace period, and with it the reclamation of everything waiting on that and later grace periods; it postpones boundaries rather than pinning one granule. The drainability model takes boundaries as given, so stalled readers are outside it.

We suggest, as a modelling conjecture we have not checked against any RCU implementation, that the model applies to the memory occupied by objects awaiting RCU-deferred freeing: such an object remains allocated until its grace period ends, so the grace-period latency adds to its overhang in the slab or page that holds it.

Closer analogues to the drainability setting are reference counting and hazard pointers \[18\]. There, holding a reference indefinitely can be legitimate, and a long-held reference keeps its object, and therefore its granule, alive. Theorem 3 then bounds the resulting retention by the number of long-held references multiplied by the granule size.

### 6.4 Relationship to Compacting Collection

Compacting and relocating generational collectors can move live objects out of a granule and reclaim it, so a granule need not be drainable to be reclaimed. Generational collectors do this when they promote survivors from a young generation. Drainability is therefore a condition for reclamation in non-relocating systems specifically: those with raw pointers, foreign-function interfaces, or latency constraints that rule out moving objects.

### 6.5 Relationship to Fragmentation

“Fragmentation” covers several phenomena: internal fragmentation (unused space within an allocated block), external fragmentation (free memory that cannot satisfy a request because it is not contiguous), and the retention of partially occupied granules studied here. Robson’s bounds \[20, 21\] concern the second; drainability concerns the third. A system can satisfy every allocation request while holding many partially occupied granules, and vice versa. Johnstone and Wilson \[9\] found practical fragmentation far below Robson’s worst case; we expect, but have not shown, that practical structural retention is similarly driven by how well routing follows lifetimes.

## 7. Related Work

**Lifetime-based allocation.** Allocating objects with similar lifetimes together is an old idea. Hanson \[5\] allocated objects into arenas by lifetime so that whole arenas could be freed at once. Barrett and Zorn \[1\] predicted short-lived objects from allocation sites and segregated them. Wilson et al. \[26\] survey the allocator literature and the program behaviour that motivates such policies. Maas et al. \[13\] predict lifetime classes from calling contexts with a learned model and manage a huge-page heap by lifetime. The present report does not introduce lifetime segregation; it states the condition under which segregation eliminates granule retention, and bounds the retention when it does not.

**Granularity-based allocators.** Slab allocation \[2\] reclaims a slab when all of its objects are free. McKenney and Slingwine’s parallel kernel allocator \[14, 15\] organizes memory in four layers (per-CPU caches, a global layer, a coalesce-to-page layer, and a layer managing large blocks of virtual memory). Its coalesce-to-page layer returns a page once all of its blocks are free, and keeps pages with in-use blocks on a radix-sorted free list so that pages with the fewest free blocks are allocated from first, which gives nearly empty pages more time to drain. In the terms of this report, that is a placement policy within a size class that reduces retention under lifetime mixing. Regions \[25\] and arenas reclaim at scope exit. mimalloc \[10\] reclaims at two levels, pages and segments, and its thread-local allocation tends to group objects with related lifetimes.

**Physical memory reclamation.** Mesh \[19\] merges partially occupied virtual pages with non-overlapping contents onto a single physical page, reducing the physical cost of pinned granules without moving objects at the virtual level. TEMERAIRE \[7, 24\] makes TCMalloc hugepage-aware and releases parts of mostly-empty huge pages only as a last resort, so the huge page comes close to being a granule in the sense of this report, with the larger amplification that implies (Section 4.4).

**Safe memory reclamation.** Hart et al. \[6\] compare quiescent-state-based reclamation, EBR, and hazard pointers. See Section 6.3 for how these relate to the model.

**Fragmentation theory.** See Robson \[20, 21\] and Johnstone and Wilson \[9\], discussed above.

## 8. Empirical Status

Version 3 of this report presented two experiments as validation. Both are withdrawn, for the following reasons.

**Parametric sweep.** The sweep was intended to vary the fraction $`p`$ of epochs receiving a long-lived object and to measure retention across 100,000 epoch closes. The run logs show that the allocator’s epoch policy was left in a mode that never advances, and every run reports zero epoch advances and zero epoch closes. The long-lived objects were never freed. The observed growth (about 41 MB at $`p = 1`$) matches the never-freed objects themselves packed about ten per 4 KiB slab. The sweep therefore measured a logical leak whose size was proportional to $`p`$; it did not exercise routing or granule boundaries at all.

**Two-point comparison.** The lifetime-mixed run processed 200,000 requests and the lifetime-isolated run 20,000. The reported “retained slabs” figure was an allocator counter (new slabs minus recycled slabs), not a count of retained granules. The mixed run’s figure, about 493,000 slabs, far exceeds the number of objects the workload was configured to keep live (a pool of about 4,000 long-lived objects plus a few hundred request objects), so by Theorem 3 most of those slabs cannot have been pinned by live objects. A plausible explanation is that slabs emptied after their epoch closed were not recycled, which would violate Assumption 1(b); we have not verified this.

**What an adequate experiment needs.** A purpose-built testbed in which each granule is a separately mapped region that is unmapped when empty, with the following acceptance criteria: the number of granule closes matches the configured number; retained granules are counted directly, not inferred from RSS or allocator counters; lifetime-mixed and lifetime-isolated routing use the same population of long-lived objects with finite lifetimes; and runs last several overhang durations. Such an experiment should show retention plateauing at a level proportional to $`p\,\mu\,\mathbb{E}[D]`$, and should measure the amplification factor directly. No long-running production workload has been examined; whether the predicted amplification appears in real services, and at what magnitude, is open.

## 9. Future Work

**Experiments.** Carry out the experiment described in Section 8, then extend it to real application traces and long-running services, to several allocators, and to granule sizes from 4 KiB slabs to huge pages.

**Attribution.** Granule-level tools show low occupancy but not which allocation pins a granule. Recording, for each retained granule, the allocation sites of its live objects and their overhang would distinguish near misses (an object freed shortly after the boundary, addressable by moving the boundary) from routing errors (an object outliving its granule by orders of magnitude). A prototype profiler along these lines is available at <https://github.com/blackwell-systems/drainability-profiler>; it has not yet been evaluated on production workloads.

**Static checking.** Ownership and region type systems \[25, 8\] enforce restricted forms of scope-bounded allocation, which are sufficient conditions for drainability when scopes correspond to granules. Which routing disciplines can be checked statically, and at what cost in precision, is open.

**Huge pages.** Quantify amplification when the granule relevant to returning memory is a 2 MiB or 1 GiB page, and the interaction between slab-level and page-level retention in layered allocators.

## 10. Conclusion

In a non-relocating allocator, a granule can be reclaimed at its boundary exactly when every allocation in it has been freed by then. When routing respects that condition, retained memory is bounded by the open granules and caches. When it does not, retained memory is still bounded, by the number of live overhanging allocations multiplied by the granule size, and is about $`p\mu\,\mathbb{E}[D]\,\bar{S}`$ in steady state. The cost of misrouting a long-lived object is therefore an amplification of its footprint by up to the ratio of granule size to object size, a ratio that grows with page and granule sizes. Unbounded growth requires a growing live population or an allocator that fails to reclaim granules that empty late.

## Changes from Version 3

- Retitled from “Drainability: When Coarse-Grained Memory Reclamation Produces Bounded Retention.”

- Replaced the Pinning Growth Theorem (linear lower bound) with Theorem 3 (retention bounded by live overhanging allocations); the former result is kept only as Proposition 1. Removed the claim of a sharp bounded/unbounded dichotomy and the claim that drainability is necessary and sufficient for bounded retention.

- Added the steady-state estimate, transient analysis, and amplification factor (Sections 4.3 and 4.4).

- Defined the reclaim boundary operationally (Section 2.2); defined $`\textit{allocs}(g)`$ before use; defined the violation fraction.

- Made the cache bound depend on the number of CPUs or threads; added Assumption 1(b).

- Corrected the description of EBR and RCU (Section 6.3).

- Withdrew the claims that structural retention is invisible to standard tools and cannot be remedied by tuning (Section 5).

- Withdrew both experiments (Section 8).

- Added related work on lifetime-based allocation, layered kernel allocation, huge pages, and safe memory reclamation.

## References

\[1\]  
D. A. Barrett and B. G. Zorn. Using lifetime predictors to improve memory allocation performance. In *Proc. ACM SIGPLAN PLDI*, pp. 187–196, 1993.

\[2\]  
J. Bonwick. The slab allocator: An object-caching kernel memory allocator. In *Proc. USENIX Summer 1994 Technical Conference*, pp. 87–98, 1994.

\[3\]  
K. Fraser. *Practical Lock-Freedom*. PhD dissertation, University of Cambridge, 2004.

\[4\]  
B. Gregg. Brendan Gregg’s homepage (performance and observability tools and writing). <https://www.brendangregg.com/>.

\[5\]  
D. R. Hanson. Fast allocation and deallocation of memory based on object lifetimes. *Software: Practice and Experience*, 20(1):5–12, 1990.

\[6\]  
T. E. Hart, P. E. McKenney, A. Demke Brown, and J. Walpole. Performance of memory reclamation for lockless synchronization. *Journal of Parallel and Distributed Computing*, 67(12):1270–1285, 2007.

\[7\]  
A. H. Hunter, C. Kennelly, P. Turner, D. Gove, T. Moseley, and P. Ranganathan. Beyond malloc efficiency to fleet efficiency: A hugepage-aware memory allocator. In *Proc. 15th USENIX OSDI*, pp. 257–273, 2021.

\[8\]  
T. Jim, J. G. Morrisett, D. Grossman, M. W. Hicks, J. Cheney, and Y. Wang. Cyclone: A safe dialect of C. In *Proc. USENIX Annual Technical Conference*, pp. 275–288, 2002.

\[9\]  
M. S. Johnstone and P. R. Wilson. The memory fragmentation problem: Solved? In *Proc. ACM SIGPLAN ISMM*, pp. 26–36, 1998.

\[10\]  
D. Leijen, B. Zorn, and L. de Moura. mimalloc: Free list sharding in action. In *Proc. APLAS*, pp. 244–265, 2019.

\[11\]  
Linux kernel source, `mm/slub.c` (free path and `min_partial`). <https://git.kernel.org/pub/scm/linux/kernel/git/torvalds/linux.git/tree/mm/slub.c>.

\[12\]  
J. D. C. Little. A proof for the queuing formula: $`L = \lambda W`$. *Operations Research*, 9(3):383–387, 1961.

\[13\]  
M. Maas, D. G. Andersen, M. Isard, M. M. Javanmard, K. S. McKinley, and C. Raffel. Learning-based memory allocation for C++ server workloads. In *Proc. 25th ACM ASPLOS*, pp. 541–556, 2020.

\[14\]  
P. E. McKenney and J. Slingwine. Efficient kernel memory allocation on shared-memory multiprocessors. In *USENIX Conference Proceedings*, pp. 295–306, Berkeley, CA, February 1993. USENIX Association. Available: <http://www.rdrop.com/users/paulmck/scalability/paper/mpalloc.pdf> \[Viewed January 30, 2005\].

\[15\]  
P. E. McKenney, J. Slingwine, and P. Krueger. Experience with an efficient parallel kernel memory allocator. *Software: Practice and Experience*, 31(3):235–257, 2001. A version dated June 4, 2002 is available at the URL given for \[14\].

\[16\]  
P. E. McKenney. Unraveling RCU-usage mysteries (fundamentals). Linux Foundation Mentorship Series, December 7, 2021. <https://linuxfoundation.org/webinars/unraveling-rcu-usage-mysteries/>. Slides: <http://www2.rdrop.com/~paulmck/RCU/RCUusageFundamental.2021.12.07a.LF.pdf>.

\[17\]  
P. E. McKenney. Unraveling RCU-usage mysteries (additional use cases). Linux Foundation Mentorship Series, February 23, 2022. <https://linuxfoundation.org/webinars/unraveling-rcu-usage-mysteries-additional-use-cases/>. Slides: <https://events.linuxfoundation.org/wp-content/uploads/2022/02/RCUusageAdditional.2022.02.22b.LF-1.pdf>.

\[18\]  
M. M. Michael. Hazard pointers: Safe memory reclamation for lock-free objects. *IEEE Transactions on Parallel and Distributed Systems*, 15(6):491–504, 2004.

\[19\]  
B. Powers, D. Emery, and E. D. Berger. Mesh: Compacting memory management for C/C++ applications. In *Proc. 40th ACM SIGPLAN PLDI*, pp. 333–346, 2019.

\[20\]  
J. M. Robson. An estimate of the store size required for dynamic storage allocation. *Journal of the ACM*, 18(3):416–423, 1971.

\[21\]  
J. M. Robson. Worst case fragmentation of first fit and best fit storage allocation strategies. *The Computer Journal*, 20(3):242–244, 1977.

\[22\]  
J. D. Slingwine and P. E. McKenney. Apparatus and method for achieving reduced overhead mutual exclusion and maintaining coherency in a multiprocessor system utilizing execution history and thread monitoring. US Patent 5,442,758, August 1995. Assigned to International Business Machines Corp. <https://www.google.com/patents/US5442758>.

\[23\]  
J. D. Slingwine and P. E. McKenney. Apparatus and method for achieving reduced overhead mutual exclusion and maintaining coherency in a multiprocessor system utilizing execution history and thread monitoring. US Patent 5,727,209, March 1998. Assigned to International Business Machines Corp. <https://www.google.com/patents/US5727209>.

\[24\]  
A. Hunter and C. Kennelly. Temeraire: Hugepage-aware allocator. TCMalloc design documentation. <https://google.github.io/tcmalloc/temeraire.html>.

\[25\]  
M. Tofte and J.-P. Talpin. Region-based memory management. *Information and Computation*, 132(2):109–176, 1997.

\[26\]  
P. R. Wilson, M. S. Johnstone, M. Neely, and D. Boles. Dynamic storage allocation: A survey and critical review. In *Proc. International Workshop on Memory Management (IWMM)*, LNCS 986, pp. 1–116, 1995.

------------------------------------------------------------------------

*If you use this work, please cite:*

Blackwell, D. (2026). Drainability: Lifetime Alignment and Retention Amplification in Coarse-Grained Memory Reclamation. Technical Report, version 4. `doi:10.5281/zenodo.18653776`

    @techreport{blackwell2026drainability,
      title   = {Drainability: Lifetime Alignment and Retention
                 Amplification in Coarse-Grained Memory Reclamation},
      author  = {Blackwell, Dayna},
      year    = {2026},
      doi     = {10.5281/zenodo.18653776},
      note    = {Technical Report, version 4},
      license = {CC-BY-4.0}
    }

*Licensed under CC-BY-4.0.*
