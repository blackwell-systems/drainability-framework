/*
 * replay.c: replay an allocation trace (from trace_shim.c) through jemalloc
 * under a chosen routing policy, and record retained slabs per size class.
 *
 * Pass 1 computes each allocation's lifetime (in trace events) and each call
 * site's lifetime profile. Pass 2 replays the trace in recorded order,
 * single-threaded, with the thread cache bypassed:
 *   mode=mixed   every allocation in one arena (as the program ran)
 *   mode=oracle  allocations whose lifetime exceeds T go to a second arena
 *                (an upper bound on what lifetime-aligned routing can save)
 *   mode=site    allocations from call sites where at least site_frac of the
 *                allocations live longer than T go to a second arena (what a
 *                programmer could do by routing at the call site)
 *
 * Usage: replay trace=PATH mode=mixed|oracle|site|profile T=EVENTS site_frac=0.5
 *               sample=EVENTS out=PREFIX
 * class=T (default) classifies an allocation as long-lived if it lives longer
 * than T events; class=phase classifies it as long-lived if it is still alive
 * at the first phase marker after it was allocated (it survives its phase).
 * sample=0 means about 200 samples across the trace. jitter=1 spaces samples
 * at random (uniform between 1 and 2 x sample - 1 events, fixed seed) instead
 * of every sample events, so that a workload with fixed-length units of work
 * cannot be sampled at the same point of every unit. Phase markers ('M'
 * records) set the current phase, which each summary row carries, and a
 * sample is also taken at every marker.
 * Each summary row also counts the 2 MiB-aligned address regions that hold at
 * least one live object (reg2m, and per arena reg2m_A, reg2m_B): the huge pages
 * that could not be released if memory were returned in whole 2 MiB pages.
 * Writes PREFIX.summary.csv (one row per sample) and PREFIX.bins.csv (one row
 * per sample, arena and small size class with live objects or slabs).
 * Run with MALLOC_CONF=dirty_decay_ms:0,muzzy_decay_ms:0.
 */
#define _GNU_SOURCE
#include <jemalloc/jemalloc.h>
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <unistd.h>

typedef struct __attribute__((packed)) {
    uint8_t op;
    uint8_t pad[3];
    uint32_t tid;
    uint64_t ptr;
    uint64_t size;
    uint64_t site;
} rec_t;

#define NONE UINT32_MAX

/* Open-addressing map (linear probing, backward-shift deletion, grows at
 * half load): traced pointer -> allocation index. Key 0 marks an empty slot. */
typedef struct { uint64_t key; uint32_t val; } slot_t;
static slot_t *tab;
static uint64_t tab_cap, tab_n;

static inline uint64_t hash64(uint64_t x) {
    x ^= x >> 33; x *= 0xff51afd7ed558ccdull; x ^= x >> 33; x *= 0xc4ceb9fe1a85ec53ull; x ^= x >> 33;
    return x;
}
static void map_insert_raw(slot_t *t, uint64_t cap, uint64_t k, uint32_t v) {
    uint64_t i = hash64(k) & (cap - 1);
    while (t[i].key && t[i].key != k) i = (i + 1) & (cap - 1);
    t[i].key = k; t[i].val = v;
}
static void map_put(uint64_t k, uint32_t v) {
    if ((tab_n + 1) * 2 > tab_cap) {
        uint64_t ncap = tab_cap * 2;
        slot_t *nt = calloc(ncap, sizeof(slot_t));
        if (!nt) { fprintf(stderr, "OOM growing map\n"); exit(1); }
        for (uint64_t i = 0; i < tab_cap; i++) if (tab[i].key) map_insert_raw(nt, ncap, tab[i].key, tab[i].val);
        free(tab); tab = nt; tab_cap = ncap;
    }
    uint64_t i = hash64(k) & (tab_cap - 1);
    while (tab[i].key && tab[i].key != k) i = (i + 1) & (tab_cap - 1);
    if (!tab[i].key) tab_n++;
    tab[i].key = k; tab[i].val = v;
}
static uint32_t map_take(uint64_t k) {
    uint64_t i = hash64(k) & (tab_cap - 1);
    while (tab[i].key && tab[i].key != k) i = (i + 1) & (tab_cap - 1);
    if (!tab[i].key) return NONE;
    uint32_t v = tab[i].val;
    /* Backward-shift deletion. */
    uint64_t j = i;
    for (;;) {
        j = (j + 1) & (tab_cap - 1);
        if (!tab[j].key) break;
        uint64_t h = hash64(tab[j].key) & (tab_cap - 1);
        /* Move j back to i if its home position h is not in the cyclic range (i, j]. */
        if ((i <= j) ? (h <= i || h > j) : (h <= i && h > j)) { tab[i] = tab[j]; i = j; }
    }
    tab[i].key = 0;
    tab_n--;
    return v;
}

/* Site map: site hash -> (count, long count). */
typedef struct { uint64_t h; uint64_t n, nlong; } site_t;
static site_t *stab;
static uint64_t stab_cap = 1 << 20;
static site_t *site_get(uint64_t h) {
    uint64_t i = hash64(h) & (stab_cap - 1);
    while (stab[i].h && stab[i].h != h) i = (i + 1) & (stab_cap - 1);
    stab[i].h = h;
    return &stab[i];
}

static const char *arg(int argc, char **argv, const char *key, const char *dflt) {
    size_t k = strlen(key);
    for (int i = 1; i < argc; i++)
        if (strncmp(argv[i], key, k) == 0 && argv[i][k] == '=') return argv[i] + k + 1;
    return dflt;
}

static size_t rd(const char *name) {
    size_t v = 0, sz = sizeof(v);
    if (mallctl(name, &v, &sz, NULL, 0) != 0) { fprintf(stderr, "mallctl %s failed\n", name); exit(1); }
    return v;
}

int main(int argc, char **argv) {
    const char *path = arg(argc, argv, "trace", NULL);
    const char *mode = arg(argc, argv, "mode", "mixed");
    uint64_t T = strtoull(arg(argc, argv, "T", "1000000"), NULL, 10);
    double site_frac = atof(arg(argc, argv, "site_frac", "0.5"));
    uint64_t sample = strtoull(arg(argc, argv, "sample", "0"), NULL, 10);
    int jitter = atoi(arg(argc, argv, "jitter", "0"));
    const char *out = arg(argc, argv, "out", "replay");
    int by_phase = !strcmp(arg(argc, argv, "class", "T"), "phase");
    int m_oracle = !strcmp(mode, "oracle"), m_site = !strcmp(mode, "site");
    if (!path || (!m_oracle && !m_site && strcmp(mode, "mixed") && strcmp(mode, "profile"))) {
        fprintf(stderr, "usage: replay trace=PATH mode=mixed|oracle|site T=N site_frac=F sample=N out=PREFIX\n");
        return 2;
    }

    int fd = open(path, O_RDONLY);
    if (fd < 0) { perror("open"); return 1; }
    struct stat st; fstat(fd, &st);
    uint64_t nev = (uint64_t)st.st_size / sizeof(rec_t);
    if (sample == 0) sample = nev / 200 ? nev / 200 : 1;
    const rec_t *ev = mmap(NULL, (size_t)st.st_size, PROT_READ, MAP_PRIVATE, fd, 0);
    if (ev == MAP_FAILED) { perror("mmap"); return 1; }

    /* Pass 1: allocation indices, lifetimes, free targets. */
    uint64_t nalloc_max = 0;
    for (uint64_t i = 0; i < nev; i++) nalloc_max += ev[i].op == 'A';
    uint64_t *birth = malloc(nalloc_max * sizeof(uint64_t));
    uint64_t *death = malloc(nalloc_max * sizeof(uint64_t));
    uint32_t *free_of = malloc(nev * sizeof(uint32_t));  /* for 'F' events: allocation index */
    tab_cap = 1 << 16;
    tab = calloc(tab_cap, sizeof(slot_t));
    stab = calloc(stab_cap, sizeof(site_t));
    if (!birth || !death || !free_of || !tab || !stab) { fprintf(stderr, "OOM in pass 1\n"); return 1; }
    uint32_t na = 0;
    uint64_t unmatched_frees = 0;
    for (uint64_t i = 0; i < nev; i++) {
        if (ev[i].op == 'M') { free_of[i] = NONE; continue; }
        if (ev[i].op == 'A') {
            birth[na] = i; death[na] = nev;  /* never freed: lives to the end */
            map_put(ev[i].ptr, na);
            free_of[i] = na;
            na++;
        } else {
            uint32_t a = map_take(ev[i].ptr);
            free_of[i] = a;
            if (a == NONE) unmatched_frees++;
            else death[a] = i;
        }
    }
    /* Next phase marker after each event (nev if none), for class=phase. */
    uint64_t *next_mark = NULL;
    if (by_phase) {
        next_mark = malloc(nev * sizeof(uint64_t));
        if (!next_mark) { fprintf(stderr, "OOM next_mark\n"); return 1; }
        uint64_t nm = nev;
        for (uint64_t i = nev; i-- > 0;) { next_mark[i] = nm; if (ev[i].op == 'M') nm = i; }
    }
#define IS_LONG(a) (by_phase ? (death[a] > next_mark[birth[a]]) : (death[a] - birth[a] > T))

    /* Site profiles. */
    for (uint64_t i = 0; i < nev; i++) {
        if (ev[i].op != 'A') continue;
        uint32_t a = free_of[i];
        site_t *s = site_get(ev[i].site);
        s->n++;
        if (IS_LONG(a)) s->nlong++;
    }
    uint64_t nsites = 0, nlong_sites = 0;
    for (uint64_t i = 0; i < stab_cap; i++)
        if (stab[i].h) { nsites++; nlong_sites += (double)stab[i].nlong / stab[i].n >= site_frac; }

    if (!strcmp(mode, "profile")) {
        if (by_phase) {
            uint64_t cnt = 0, caught = 0, misrouted = 0, nshort = 0, lsites = 0;
            for (uint64_t k = 0; k < stab_cap; k++) if (stab[k].h && (double)stab[k].nlong / stab[k].n >= site_frac) lsites++;
            for (uint64_t i = 0; i < nev; i++) {
                if (ev[i].op != 'A') continue;
                uint32_t a = free_of[i];
                site_t *st2 = site_get(ev[i].site);
                int lsite = (double)st2->nlong / st2->n >= site_frac;
                int lng = IS_LONG(a);
                if (lng) { cnt++; if (lsite) caught++; } else { nshort++; if (lsite) misrouted++; }
            }
            printf("class=phase long %.2f%% of allocs; long sites %llu; site rule catches %.1f%% of long allocs, "
                   "misroutes %.2f%% of short\n", 100.0 * cnt / na, (unsigned long long)lsites,
                   cnt ? 100.0 * caught / cnt : 0.0, nshort ? 100.0 * misrouted / nshort : 0.0);
            /* The ten call sites with the most long-lived allocations. */
            for (int r = 0; r < 10; r++) {
                site_t *best = NULL;
                for (uint64_t k = 0; k < stab_cap; k++)
                    if (stab[k].h && stab[k].nlong && (!best || stab[k].nlong > best->nlong)) best = &stab[k];
                if (!best) break;
                printf("longsite %016llx long %llu of %llu\n", (unsigned long long)best->h,
                       (unsigned long long)best->nlong, (unsigned long long)best->n);
                best->nlong = 0;  /* exclude from later ranks; profile mode exits below */
            }
            return 0;
        }
        uint64_t Ts[] = {1000, 10000, 100000, 1000000, 2000000, 5000000};
        uint64_t nev_alloc = na, never = 0;
        for (uint32_t a = 0; a < na; a++) never += death[a] == nev;
        printf("events %llu allocations %llu never_freed %llu unmatched_frees %llu sites %llu\n",
               (unsigned long long)nev, (unsigned long long)nev_alloc, (unsigned long long)never,
               (unsigned long long)unmatched_frees, (unsigned long long)nsites);
        for (int t = 0; t < 6; t++) {
            uint64_t cnt = 0, bytes = 0, allb = 0;
            for (uint64_t i = 0; i < nev; i++) {
                if (ev[i].op != 'A') continue;
                uint32_t a = free_of[i];
                allb += ev[i].size;
                if (death[a] - birth[a] > Ts[t]) { cnt++; bytes += ev[i].size; }
            }
            /* site rule coverage at this threshold */
            memset(stab, 0, stab_cap * sizeof(site_t));
            for (uint64_t i = 0; i < nev; i++) {
                if (ev[i].op != 'A') continue;
                site_t *s = site_get(ev[i].site);
                s->n++;
                if (death[free_of[i]] - birth[free_of[i]] > Ts[t]) s->nlong++;
            }
            uint64_t caught = 0, misrouted = 0, nshort = 0, lsites = 0;
            for (uint64_t k = 0; k < stab_cap; k++) if (stab[k].h && (double)stab[k].nlong / stab[k].n >= site_frac) lsites++;
            for (uint64_t i = 0; i < nev; i++) {
                if (ev[i].op != 'A') continue;
                site_t *s = site_get(ev[i].site);
                int lsite = (double)s->nlong / s->n >= site_frac;
                int lng = death[free_of[i]] - birth[free_of[i]] > Ts[t];
                if (lng && lsite) caught++;
                if (!lng) { nshort++; if (lsite) misrouted++; }
            }
            printf("T=%-8llu long %.2f%% of allocs, %.2f%% of bytes; long sites %llu; site rule catches %.1f%% of "
                   "long allocs, misroutes %.2f%% of short\n", (unsigned long long)Ts[t], 100.0 * cnt / na,
                   100.0 * bytes / allb, (unsigned long long)lsites, cnt ? 100.0 * caught / cnt : 0.0,
                   nshort ? 100.0 * misrouted / nshort : 0.0);
        }
        return 0;
    }

    /* Pass 2: replay. */
    unsigned arenaA, arenaB; size_t usz = sizeof(unsigned);
    mallctl("arenas.create", &arenaA, &usz, NULL, 0);
    arenaB = arenaA;
    if (m_oracle || m_site) mallctl("arenas.create", &arenaB, &usz, NULL, 0);
    int flA = MALLOCX_ARENA(arenaA) | MALLOCX_TCACHE_NONE, flB = MALLOCX_ARENA(arenaB) | MALLOCX_TCACHE_NONE;
    unsigned nbins; usz = sizeof(nbins);
    mallctl("arenas.nbins", &nbins, &usz, NULL, 0);
    size_t *bsize = malloc(nbins * sizeof(size_t));
    uint32_t *bnregs = malloc(nbins * sizeof(uint32_t));
    for (unsigned j = 0; j < nbins; j++) {
        char nm[64]; size_t sz;
        snprintf(nm, sizeof(nm), "arenas.bin.%u.size", j); bsize[j] = rd(nm);
        snprintf(nm, sizeof(nm), "arenas.bin.%u.nregs", j); sz = sizeof(uint32_t);
        mallctl(nm, &bnregs[j], &sz, NULL, 0);
    }

    void **rp = malloc((size_t)na * sizeof(void *));
    uint8_t *rarena = malloc(na);
    char fn[600];
    snprintf(fn, sizeof(fn), "%s.summary.csv", out);
    FILE *fs = fopen(fn, "w");
    snprintf(fn, sizeof(fn), "%s.bins.csv", out);
    FILE *fb = fopen(fn, "w");
    if (!rp || !rarena || !fs || !fb) { fprintf(stderr, "setup failed\n"); return 1; }
    fprintf(fs, "event,phase,live_bytes,live_objs,arenaA_pactive,arenaB_pactive,allocated,active,reg2m,reg2m_A,reg2m_B\n");
    /* Live-allocation list (swap-remove) and a per-sample region set, for reg2m. */
    uint32_t *live_list = malloc((size_t)na * sizeof(uint32_t));
    uint32_t *live_pos = malloc((size_t)na * sizeof(uint32_t));
    uint64_t nlive = 0;
    uint64_t rset_cap = 1 << 16;
    uint64_t *rset = malloc(rset_cap * sizeof(uint64_t));
    if (!live_list || !live_pos || !rset) { fprintf(stderr, "OOM live list\n"); return 1; }
    unsigned phase = 0;
    fprintf(fb, "event,arena,size,nregs,curslabs,curregs\n");
    uint64_t live_bytes = 0, live_objs = 0;
    uint64_t *rsize = malloc((size_t)na * sizeof(uint64_t));
    size_t page = rd("arenas.page");

    uint64_t next_s = 0, rng = 0x9e3779b97f4a7c15ull;
    for (uint64_t i = 0; i <= nev; i++) {
        int at_marker = 0;
        if (i < nev && ev[i].op == 'M') { phase = (unsigned)ev[i].size; at_marker = 1; }
        int due = jitter ? i == next_s : i % sample == 0;
        if (jitter && due) {
            rng ^= rng << 13; rng ^= rng >> 7; rng ^= rng << 17;
            next_s += 1 + rng % (2 * sample - 1);
        }
        if (due || i == nev || at_marker) {
            uint64_t e = 1; size_t esz = sizeof(e);
            mallctl("epoch", &e, &esz, &e, esz);
            char nm[96];
            snprintf(nm, sizeof(nm), "stats.arenas.%u.pactive", arenaA); size_t pa = rd(nm);
            size_t pb = 0;
            if (arenaB != arenaA) { snprintf(nm, sizeof(nm), "stats.arenas.%u.pactive", arenaB); pb = rd(nm); }
            /* Count distinct 2 MiB regions holding live objects (keys: region<<1 | arena). */
            uint64_t need = 1; while (need < nlive * 2 + 1024) need <<= 1;
            if (need > rset_cap) { free(rset); rset_cap = need; rset = malloc(rset_cap * sizeof(uint64_t)); }
            uint64_t cap = need < rset_cap ? need : rset_cap;
            memset(rset, 0xff, cap * sizeof(uint64_t));
            uint64_t regAll = 0, regA = 0, regB = 0;
            for (int pass = 0; pass < 2; pass++) {
                memset(rset, 0xff, cap * sizeof(uint64_t));
                for (uint64_t k = 0; k < nlive; k++) {
                    uint32_t a2 = live_list[k];
                    uint64_t region = ((uint64_t)(uintptr_t)rp[a2]) >> 21;
                    uint64_t key = pass == 0 ? region : ((region << 1) | rarena[a2]);
                    uint64_t h = hash64(key) & (cap - 1);
                    while (rset[h] != UINT64_MAX && rset[h] != key) h = (h + 1) & (cap - 1);
                    if (rset[h] == UINT64_MAX) {
                        rset[h] = key;
                        if (pass == 0) regAll++; else if (rarena[a2]) regB++; else regA++;
                    }
                }
            }
            fprintf(fs, "%llu,%u,%llu,%llu,%zu,%zu,%zu,%zu,%llu,%llu,%llu\n", (unsigned long long)i, phase, (unsigned long long)live_bytes,
                    (unsigned long long)live_objs, pa, pb, rd("stats.allocated"), rd("stats.active"),
                    (unsigned long long)regAll, (unsigned long long)regA, (unsigned long long)regB);
            unsigned ars[2] = {arenaA, arenaB};
            for (int k = 0; k < (arenaB != arenaA ? 2 : 1); k++)
                for (unsigned j = 0; j < nbins; j++) {
                    snprintf(nm, sizeof(nm), "stats.arenas.%u.bins.%u.curslabs", ars[k], j); size_t cs = rd(nm);
                    snprintf(nm, sizeof(nm), "stats.arenas.%u.bins.%u.curregs", ars[k], j); size_t cr = rd(nm);
                    if (cs || cr)
                        fprintf(fb, "%llu,%c,%zu,%u,%zu,%zu\n", (unsigned long long)i, k ? 'B' : 'A', bsize[j],
                                bnregs[j], cs, cr);
                }
        }
        if (i == nev) break;
        if (at_marker) continue;
        uint32_t a = free_of[i];
        if (ev[i].op == 'A') {
            int toB = 0;
            if (m_oracle) toB = IS_LONG(a);
            else if (m_site) { site_t *s = site_get(ev[i].site); toB = (double)s->nlong / s->n >= site_frac; }
            size_t sz = ev[i].size ? ev[i].size : 1;
            rp[a] = mallocx(sz, toB ? flB : flA);
            if (!rp[a]) { fprintf(stderr, "OOM at event %llu\n", (unsigned long long)i); return 1; }
            rarena[a] = (uint8_t)toB;
            rsize[a] = sz;
            live_bytes += sz; live_objs++;
            live_pos[a] = (uint32_t)nlive; live_list[nlive++] = a;
        } else if (a != NONE) {
            dallocx(rp[a], rarena[a] ? flB : flA);
            live_bytes -= rsize[a]; live_objs--;
            { uint32_t last = live_list[--nlive]; live_list[live_pos[a]] = last; live_pos[last] = live_pos[a]; }
        }
    }
    fclose(fs); fclose(fb);
    fprintf(stderr, "# class=%s trace=%s mode=%s T=%llu site_frac=%g events=%llu allocs=%u unmatched_frees=%llu "
            "sites=%llu long_sites=%llu jemalloc_page=%zu\n", by_phase ? "phase" : "T", path, mode, (unsigned long long)T, site_frac,
            (unsigned long long)nev, na, (unsigned long long)unmatched_frees, (unsigned long long)nsites,
            (unsigned long long)nlong_sites, page);
    return 0;
}
