# Related-work notes (novelty check, December 2026)

What prior work already covers, claim by claim, and what still appears new.
Quotes were checked against the papers unless marked otherwise.

## Already known

- **Occupancy formula.** F(1 − (1 − 1/F)^V) is Cardenas' estimate of disk
  blocks touched by k records spread over m blocks (CACM 18(5):253–263, 1975);
  Yao gave the exact form (CACM 20(4):260–261, 1977).
- **Per-page occupancy for huge pages.** Maas et al., LLAMA, ASPLOS 2020,
  Section 1: with 99.99% short-lived 64 B objects, "the probability that any
  given page contains a long-lived object is less than 1% (1 − (0.9999)^(4096/64)).
  Using 2 MB huge pages, the probability is 96%."
- **Retention bound at page level.** Panwar et al., Illuminator, ASPLOS 2018:
  "a single unmovable page is sufficient to pollute a pageblock and hence only
  0.19% misplaced unmovable pages ... can pollute all the pageblocks."
  Zhao et al., Contiguitas, ISCA 2023: "a single unmovable 4 KB page can render
  a 1 GB region unmovable."
- **Routing by mobility.** Gorman & Whitcroft, OLS 2007: Linux groups pages by
  mobility so contiguous regions can be formed.
- **Cost after peaks.** Wilson et al., IWMM 1995 ("Fragmentation at peaks is
  important"; scattered survivors of a phase); LLAMA (long-lived objects
  allocated at peak usage).
- **Packing policies.** jemalloc lowest-address-first (Evans, Facebook
  Engineering blog, 2011); TCMalloc span prioritization (Zhou et al., ASPLOS
  2024: allocate "from spans that have the least likelihood of being freed");
  TEMERAIRE favours fuller huge pages.

## Not found in prior work (as of this search)

1. Expected count of retained granules with the peak-footprint cap,
   validated on production allocators (jemalloc 5.3, mimalloc 2.1).
2. Measured amplification across page sizes (about 16×, 62×, 242× at
   4/16/64 KiB for 256 B objects).
3. Controlled demonstration that allocating long-lived objects first or last
   in a request moves retention from near-isolated to one granule per object.
4. Pre-registered, cross-allocator evidence.

## Open lead (unverified)

McAuliffe, Carey & Solomon, "Towards Effective and Efficient Free Space
Management," SIGMOD 1996, pp. 389–400. A search summary claims it contains an
expected-non-empty-pages formula. Paywalled; check before submission.

## Searched without finding a model

Linux SLUB/SLAB partial-slab fragmentation (LWN, mailing lists); Redis active
defragmentation docs; Mesh (its analysis concerns meshing probability, not
span occupancy); Hoard (blowup bound, different setting); Immix; Mansi & Swift,
"Characterizing Physical Memory Fragmentation" (arXiv 2401.03523, Markov model).
