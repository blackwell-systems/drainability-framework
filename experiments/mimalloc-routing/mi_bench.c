/*
 * mi_bench.c: lifetime-mixed vs lifetime-isolated routing on mimalloc.
 *
 * Same workload as ../jemalloc-routing/drain_bench.c (single-threaded):
 * requests allocate short-lived objects and free them at the end of the
 * request; during peak phases a request allocates one long-lived object with
 * probability p, which lives L requests. Load alternates between peak and
 * trough phases of `phase` requests.
 *
 * Routing is the only thing that differs between modes:
 *   mixed:    short-lived and long-lived objects come from one mimalloc heap
 *   isolated: long-lived objects come from a second heap (mi_heap_new)
 *
 * Retained granules are counted directly: at each sample, mi_heap_visit_blocks
 * reports every page (area) of each heap, and we count the pages that still
 * hold live blocks.
 *
 * Run with MIMALLOC_PURGE_DELAY=0 so empty memory is purged immediately.
 *
 * Options (key=value):
 *   mode=mixed|isolated  p=0.1  L=600  N=1600  phase=400  dist=fixed|exp
 *   peak_objs=16384  trough_objs=64  size=256  ll_phase=peak|all
 *   ll_pos=random|start|end  sample=50  seed=1
 */
#define _GNU_SOURCE
#include <mimalloc.h>
#include <math.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>

static uint64_t rng;
static inline uint64_t xs(void) { rng ^= rng << 13; rng ^= rng >> 7; rng ^= rng << 17; return rng; }
static inline double unif(void) { return (xs() >> 11) * (1.0 / 9007199254740992.0); }

static void *bk_alloc(size_t n) {
    void *q = mmap(NULL, n, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
    if (q == MAP_FAILED) { perror("mmap"); exit(1); }
    return q;
}

static const char *arg(int argc, char **argv, const char *key, const char *dflt) {
    size_t k = strlen(key);
    for (int i = 1; i < argc; i++)
        if (strncmp(argv[i], key, k) == 0 && argv[i][k] == '=') return argv[i] + k + 1;
    return dflt;
}

typedef struct {
    size_t pages;       /* pages with at least one live block */
    size_t blocks;      /* live blocks */
    size_t cap_min, cap_max;  /* blocks per page, over pages with live blocks */
} heapstat_t;

static bool visit_area(const mi_heap_t *heap, const mi_heap_area_t *area, void *block,
                       size_t block_size, void *arg_) {
    (void)heap; (void)block_size;
    heapstat_t *s = arg_;
    if (block != NULL || area == NULL || area->used == 0) return true;
    size_t cap = area->reserved / area->block_size;
    s->pages++;
    s->blocks += area->used;
    if (s->cap_min == 0 || cap < s->cap_min) s->cap_min = cap;
    if (cap > s->cap_max) s->cap_max = cap;
    return true;
}

static long rss_kib(void) {
    FILE *f = fopen("/proc/self/statm", "r");
    long sz = 0, res = 0;
    if (f) { if (fscanf(f, "%ld %ld", &sz, &res) != 2) res = 0; fclose(f); }
    return res * 4;  /* 4 KiB kernel pages */
}

static heapstat_t heap_stat(mi_heap_t *h) {
    heapstat_t s = {0};
    mi_heap_visit_blocks(h, false, visit_area, &s);
    return s;
}

int main(int argc, char **argv) {
    const char *mode = arg(argc, argv, "mode", "mixed");
    int isolated = strcmp(mode, "isolated") == 0;
    double p = atof(arg(argc, argv, "p", "0.1"));
    long L = atol(arg(argc, argv, "L", "600"));
    long N = atol(arg(argc, argv, "N", "1600"));
    long phase = atol(arg(argc, argv, "phase", "400"));
    int expo = strcmp(arg(argc, argv, "dist", "fixed"), "exp") == 0;
    int peak_objs = atoi(arg(argc, argv, "peak_objs", "16384"));
    int trough_objs = atoi(arg(argc, argv, "trough_objs", "64"));
    size_t size = (size_t)atol(arg(argc, argv, "size", "256"));
    int ll_peak_only = strcmp(arg(argc, argv, "ll_phase", "peak"), "peak") == 0;
    const char *pos = arg(argc, argv, "ll_pos", "random");
    int pos_start = !strcmp(pos, "start"), pos_end = !strcmp(pos, "end");
    long sample = atol(arg(argc, argv, "sample", "50"));
    uint64_t seed = strtoull(arg(argc, argv, "seed", "1"), NULL, 10);
    if ((!isolated && strcmp(mode, "mixed") != 0) || L < 1 || N < 1 || size < sizeof(void *) ||
        peak_objs < 1 || trough_objs < 1 || sample < 1) {
        fprintf(stderr, "bad arguments; see the comment at the top of mi_bench.c\n");
        return 2;
    }
    rng = 0x9E3779B97F4A7C15ull ^ (seed * 0x2545F4914F6CDD1Dull);
    for (int i = 0; i < 16; i++) xs();

    mi_heap_t *h_req = mi_heap_new();
    mi_heap_t *h_ll = isolated ? mi_heap_new() : h_req;
    long W = expo ? 20 * L + 1 : L + 1;
    void **wheel = bk_alloc((size_t)W * sizeof(void *));
    int max_objs = peak_objs > trough_objs ? peak_objs : trough_objs;
    void **req = bk_alloc((size_t)max_objs * sizeof(void *));
    long live_ll = 0;

    /* Probe: blocks per page for this size, from a scratch heap. */
    {
        mi_heap_t *t = mi_heap_new();
        void *x = mi_heap_malloc(t, size);
        heapstat_t s = heap_stat(t);
        fprintf(stderr, "# page_capacity=%zu\n", s.cap_max);
        mi_free(x);
        mi_heap_destroy(t);
    }
    fprintf(stderr, "# mode=%s p=%g L=%ld dist=%s N=%ld peak_objs=%d trough_objs=%d phase=%ld size=%zu "
            "ll_pos=%s seed=%llu mimalloc_version=%d purge_delay=%ld usable=%zu\n",
            mode, p, L, expo ? "exp" : "fixed", N, peak_objs, trough_objs, phase, size, pos,
            (unsigned long long)seed, mi_version(), mi_option_get(mi_option_purge_delay),
            mi_good_size(size));
    printf("request,phase,live_ll,live_ll_bytes,req_pages,ll_pages,req_blocks,ll_blocks,"
           "cap_min,cap_max,rss_kib\n");

    for (long r = 0; r <= N; r++) {
        int peak = phase == 0 || (r / phase) % 2 == 0;

        long slot = r % W;
        void *o = wheel[slot];
        wheel[slot] = NULL;
        while (o) {
            void *next = *(void **)o;
            mi_free(o);
            live_ll--;
            o = next;
        }

        if (r % sample == 0) {
            heapstat_t a = heap_stat(h_req);
            heapstat_t b = isolated ? heap_stat(h_ll) : (heapstat_t){0};
            size_t cmin = a.cap_min ? a.cap_min : b.cap_min, cmax = a.cap_max > b.cap_max ? a.cap_max : b.cap_max;
            if (b.cap_min && b.cap_min < cmin) cmin = b.cap_min;
            printf("%ld,%s,%ld,%zu,%zu,%zu,%zu,%zu,%zu,%zu,%ld\n", r, peak ? "peak" : "trough", live_ll,
                   (size_t)live_ll * mi_good_size(size), a.pages, b.pages, a.blocks, b.blocks, cmin, cmax,
                   rss_kib());
        }
        if (r == N) break;

        int n = peak ? peak_objs : trough_objs;
        int at = -1;
        if (unif() < p && (peak || !ll_peak_only))
            at = pos_start ? 0 : pos_end ? n : (int)(xs() % (uint64_t)n);
        for (int i = 0; i <= n; i++) {
            if (i == at) {
                void *ll = mi_heap_malloc(h_ll, size);
                if (!ll) { fprintf(stderr, "OOM\n"); return 1; }
                memset(ll, 0xAB, size);
                long life = expo ? (long)ceil(-log(1.0 - unif()) * (double)L) : L;
                if (life < 1) life = 1;
                if (life > W - 1) life = W - 1;
                long es = (r + life) % W;
                *(void **)ll = wheel[es];
                wheel[es] = ll;
                live_ll++;
            }
            if (i == n) break;
            req[i] = mi_heap_malloc(h_req, size);
            if (!req[i]) { fprintf(stderr, "OOM\n"); return 1; }
            memset(req[i], 0xCD, size);
        }
        for (int i = 0; i < n; i++) mi_free(req[i]);
    }
    fprintf(stderr, "# done: long-lived still live=%ld\n", live_ll);
    return 0;
}
