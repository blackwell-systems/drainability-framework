/*
 * drain_bench.c: lifetime-mixed vs lifetime-isolated routing on jemalloc.
 *
 * Each "request" allocates short-lived objects and frees them all at the end
 * of the request. During peak phases (or always, with ll_phase=all), a request
 * allocates long-lived objects with probability p; each lives L requests
 * (fixed, or exponential with mean L).
 *
 * Load alternates between peak and trough phases of `phase` requests each:
 * peak requests allocate peak_objs short-lived objects, trough requests
 * allocate trough_objs. With phase=0 every request is a peak request.
 *
 * Routing is the only thing that differs between modes:
 *   mixed:    short-lived and long-lived objects share one jemalloc arena
 *   isolated: long-lived objects go to their own arena
 * With threads=T, each thread runs the workload independently with its own
 * arenas (and its own explicit tcaches when tcache=on).
 *
 * Options (key=value):
 *   mode=mixed|isolated  p=0.1  L=5000  N=100000  dist=fixed|exp
 *   peak_objs=4096  trough_objs=64  phase=10000  sample=500  seed=1
 *   sizes=64,128,256,512      short-lived sizes, chosen uniformly
 *   ll_sizes=256              long-lived sizes, chosen uniformly
 *   ll_phase=all|peak         when long-lived objects are allocated
 *   ll_pos=random|start|end|burst   where in the request they are allocated
 *   burst=8                   long-lived objects per event when ll_pos=burst
 *   tcache=off|on             off: MALLOCX_TCACHE_NONE; on: explicit tcache
 *                             per arena per thread (tcache.create), shared by
 *                             both routes in mixed mode
 *   threads=1
 *   sleep_ms=0                if > 0, sleep this long once per trough, 50
 *                             requests into it (to let decay run)
 *   pause_action=none|flush|purge|both   at that point (also when sleep_ms=0),
 *                             flush the explicit thread caches and/or purge
 *                             all arenas' unused dirty pages (diagnostic)
 *   geometry=1                print small size-class geometry and exit
 *
 * Output: CSV on stdout, one row per sample, taken at request boundaries
 * (after the request's short-lived objects have been freed), summed over
 * threads. live_ll_by_class lists live long-lived counts per ll_sizes entry.
 */
#define _GNU_SOURCE
#include <jemalloc/jemalloc.h>
#include <math.h>
#include <pthread.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/types.h>
#include <time.h>

#define MAXC 16
#define MAXT 64

typedef struct {
    int id;
    uint64_t rng;
    unsigned arena_req, arena_ll;
    unsigned tc_req_id, tc_ll_id;
    int has_tc;
    int fl_req, fl_ll;
    void **wheel;
    void **req;
    long live_ll;
    long live_by_class[MAXC];
    size_t live_bytes;
} worker_t;

/* Parameters (read-only after main parses them). */
static int isolated, expo, tcache_on, ll_peak_only, nthreads = 1, burst = 8;
static enum { POS_RANDOM, POS_START, POS_END, POS_BURST } ll_pos = POS_RANDOM;
static double p;
static long L, N, phase, sample, W, sleep_ms;
static int pause_flush, pause_purge;
static int peak_objs, trough_objs;
static size_t sizes[MAXC], ll_sizes[MAXC];
static int nsz, nll;
static uint64_t seed;

static worker_t workers[MAXT];
static pthread_barrier_t bar;

static inline uint64_t xs(uint64_t *s) {
    *s ^= *s << 13; *s ^= *s >> 7; *s ^= *s << 17; return *s;
}
static inline double unif(uint64_t *s) { return (xs(s) >> 11) * (1.0 / 9007199254740992.0); }

static void *bk_alloc(size_t n) {
    void *q = mmap(NULL, n, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
    if (q == MAP_FAILED) { perror("mmap"); exit(1); }
    return q;
}

static size_t rd_size(const char *name) {
    size_t v = 0, sz = sizeof(v);
    if (mallctl(name, &v, &sz, NULL, 0) != 0) { fprintf(stderr, "mallctl %s failed\n", name); exit(1); }
    return v;
}

static unsigned rd_unsigned_new(const char *name) {
    unsigned v; size_t sz = sizeof(v);
    if (mallctl(name, &v, &sz, NULL, 0) != 0) { fprintf(stderr, "mallctl %s failed\n", name); exit(1); }
    return v;
}

static size_t arena_stat(unsigned a, const char *field) {
    char name[64];
    snprintf(name, sizeof(name), "stats.arenas.%u.%s", a, field);
    return rd_size(name);
}

static size_t arena_pactive(unsigned a) { return arena_stat(a, "pactive"); }

static long rss_kib(void) {
    FILE *f = fopen("/proc/self/statm", "r");
    long sz = 0, res = 0;
    if (f) { if (fscanf(f, "%ld %ld", &sz, &res) != 2) res = 0; fclose(f); }
    return res * 4;  /* 4 KiB kernel pages */
}

static const char *arg(int argc, char **argv, const char *key, const char *dflt) {
    size_t k = strlen(key);
    for (int i = 1; i < argc; i++)
        if (strncmp(argv[i], key, k) == 0 && argv[i][k] == '=') return argv[i] + k + 1;
    return dflt;
}

static int parse_list(const char *s, size_t *out) {
    char buf[256]; int n = 0;
    strncpy(buf, s, sizeof(buf) - 1); buf[sizeof(buf) - 1] = 0;
    for (char *t = strtok(buf, ","); t && n < MAXC; t = strtok(NULL, ",")) out[n++] = (size_t)atol(t);
    return n;
}

static void print_geometry(void) {
    unsigned nbins = 0; size_t sz = sizeof(nbins);
    mallctl("arenas.nbins", &nbins, &sz, NULL, 0);
    printf("size,nregs,slab_size\n");
    for (unsigned i = 0; i < nbins; i++) {
        char name[64]; uint32_t nregs = 0; size_t s2 = sizeof(nregs);
        snprintf(name, sizeof(name), "arenas.bin.%u.nregs", i);
        mallctl(name, &nregs, &s2, NULL, 0);
        size_t bsz, slab;
        snprintf(name, sizeof(name), "arenas.bin.%u.size", i); bsz = rd_size(name);
        snprintf(name, sizeof(name), "arenas.bin.%u.slab_size", i); slab = rd_size(name);
        printf("%zu,%u,%zu\n", bsz, nregs, slab);
    }
}

static void alloc_ll(worker_t *w, long r) {
    int c = nll > 1 ? (int)(xs(&w->rng) % (uint64_t)nll) : 0;
    void *ll = mallocx(ll_sizes[c], w->fl_ll);
    if (!ll) { fprintf(stderr, "OOM\n"); exit(1); }
    memset(ll, 0xAB, ll_sizes[c]);
    long life = expo ? (long)ceil(-log(1.0 - unif(&w->rng)) * (double)L) : L;
    if (life < 1) life = 1;
    if (life > W - 1) life = W - 1;
    long es = (r + life) % W;
    /* Object layout: [next pointer][class index]... */
    ((void **)ll)[0] = w->wheel[es];
    ((uintptr_t *)ll)[1] = (uintptr_t)c;
    w->wheel[es] = ll;
    w->live_ll++;
    w->live_by_class[c]++;
    w->live_bytes += sallocx(ll, 0);
}

static void sample_row(long r, int peak) {
    uint64_t e = 1; size_t esz = sizeof(e);
    mallctl("epoch", &e, &esz, &e, esz);
    long live = 0, by_class[MAXC] = {0};
    size_t live_b = 0, req_pa = 0, ll_pa = 0, pdirty = 0, pmuzzy = 0;
    for (int t = 0; t < nthreads; t++) {
        worker_t *w = &workers[t];
        live += w->live_ll; live_b += w->live_bytes;
        for (int c = 0; c < nll; c++) by_class[c] += w->live_by_class[c];
        req_pa += arena_pactive(w->arena_req);
        pdirty += arena_stat(w->arena_req, "pdirty");
        pmuzzy += arena_stat(w->arena_req, "pmuzzy");
        if (isolated) {
            ll_pa += arena_pactive(w->arena_ll);
            pdirty += arena_stat(w->arena_ll, "pdirty");
            pmuzzy += arena_stat(w->arena_ll, "pmuzzy");
        }
    }
    char cls[256]; int off = 0;
    for (int c = 0; c < nll; c++) off += snprintf(cls + off, sizeof(cls) - off, c ? ";%ld" : "%ld", by_class[c]);
    printf("%ld,%s,%ld,%zu,%zu,%zu,%zu,%zu,%zu,%zu,%s,%zu,%zu,%zu,%ld\n", r, peak ? "peak" : "trough", live,
           live_b, rd_size("stats.allocated"), rd_size("stats.active"), rd_size("stats.resident"),
           rd_size("stats.mapped"), req_pa, ll_pa, cls, pdirty, pmuzzy, rd_size("stats.metadata"), rss_kib());
    fflush(stdout);
}

static void *run(void *arg_) {
    worker_t *w = arg_;
    for (long r = 0; r <= N; r++) {
        int peak = phase == 0 || (r / phase) % 2 == 0;

        long slot = r % W;
        void *o = w->wheel[slot];
        w->wheel[slot] = NULL;
        while (o) {
            void *next = ((void **)o)[0];
            int c = (int)((uintptr_t *)o)[1];
            w->live_bytes -= sallocx(o, 0);
            dallocx(o, w->fl_ll);
            w->live_ll--;
            w->live_by_class[c]--;
            o = next;
        }

        if ((sleep_ms > 0 || pause_flush || pause_purge) && phase > 0 && !peak && r % phase == 50 % phase) {
            pthread_barrier_wait(&bar);
            if (w->id == 0) {
                if (sleep_ms > 0) {
                    struct timespec ts = { sleep_ms / 1000, (sleep_ms % 1000) * 1000000L };
                    nanosleep(&ts, NULL);
                }
                if (pause_flush)
                    for (int t = 0; t < nthreads; t++) {
                        if (!workers[t].has_tc) continue;
                        mallctl("tcache.flush", NULL, NULL, &workers[t].tc_req_id, sizeof(unsigned));
                        if (isolated)
                            mallctl("tcache.flush", NULL, NULL, &workers[t].tc_ll_id, sizeof(unsigned));
                    }
                if (pause_purge) mallctl("arena.4096.purge", NULL, NULL, NULL, 0);  /* MALLCTL_ARENAS_ALL */
            }
            pthread_barrier_wait(&bar);
        }

        if (r % sample == 0) {
            pthread_barrier_wait(&bar);
            if (w->id == 0) sample_row(r, peak);
            pthread_barrier_wait(&bar);
        }
        if (r == N) break;

        int n = peak ? peak_objs : trough_objs;
        int events = (unif(&w->rng) < p && (peak || !ll_peak_only)) ? 1 : 0;
        int at = -1, count = 0;
        if (events) {
            count = ll_pos == POS_BURST ? burst : 1;
            at = ll_pos == POS_START ? 0 : ll_pos == POS_END ? n : (int)(xs(&w->rng) % (uint64_t)n);
        }
        for (int i = 0; i <= n; i++) {
            if (i == at)
                for (int k = 0; k < count; k++) alloc_ll(w, r);
            if (i == n) break;
            size_t s = sizes[xs(&w->rng) % (uint64_t)nsz];
            w->req[i] = mallocx(s, w->fl_req);
            if (!w->req[i]) { fprintf(stderr, "OOM\n"); exit(1); }
            memset(w->req[i], 0xCD, s);
        }
        for (int i = 0; i < n; i++) dallocx(w->req[i], w->fl_req);
    }
    return NULL;
}

int main(int argc, char **argv) {
    if (strcmp(arg(argc, argv, "geometry", "0"), "1") == 0) { print_geometry(); return 0; }
    const char *mode = arg(argc, argv, "mode", "mixed");
    isolated = strcmp(mode, "isolated") == 0;
    p = atof(arg(argc, argv, "p", "0.1"));
    L = atol(arg(argc, argv, "L", "5000"));
    N = atol(arg(argc, argv, "N", "100000"));
    expo = strcmp(arg(argc, argv, "dist", "fixed"), "exp") == 0;
    peak_objs = atoi(arg(argc, argv, "peak_objs", "4096"));
    trough_objs = atoi(arg(argc, argv, "trough_objs", "64"));
    phase = atol(arg(argc, argv, "phase", "10000"));
    sample = atol(arg(argc, argv, "sample", "500"));
    seed = strtoull(arg(argc, argv, "seed", "1"), NULL, 10);
    nsz = parse_list(arg(argc, argv, "sizes", "64,128,256,512"), sizes);
    nll = parse_list(arg(argc, argv, "ll_sizes", arg(argc, argv, "ll_size", "256")), ll_sizes);
    ll_peak_only = strcmp(arg(argc, argv, "ll_phase", "all"), "peak") == 0;
    const char *pos = arg(argc, argv, "ll_pos", "random");
    ll_pos = !strcmp(pos, "start") ? POS_START : !strcmp(pos, "end") ? POS_END
           : !strcmp(pos, "burst") ? POS_BURST : POS_RANDOM;
    burst = atoi(arg(argc, argv, "burst", "8"));
    tcache_on = strcmp(arg(argc, argv, "tcache", "off"), "on") == 0;
    nthreads = atoi(arg(argc, argv, "threads", "1"));
    sleep_ms = atol(arg(argc, argv, "sleep_ms", "0"));
    {
        const char *pa = arg(argc, argv, "pause_action", "none");
        pause_flush = !strcmp(pa, "flush") || !strcmp(pa, "both");
        pause_purge = !strcmp(pa, "purge") || !strcmp(pa, "both");
    }
    if ((!isolated && strcmp(mode, "mixed") != 0) || L < 1 || N < 1 || peak_objs < 1 || trough_objs < 1 ||
        sample < 1 || nsz < 1 || nll < 1 || nthreads < 1 || nthreads > MAXT || burst < 1) {
        fprintf(stderr, "bad arguments; see the comment at the top of drain_bench.c\n");
        return 2;
    }
    for (int c = 0; c < nll; c++)
        if (ll_sizes[c] < 2 * sizeof(void *)) { fprintf(stderr, "ll sizes must be >= 16\n"); return 2; }
    W = expo ? 20 * L + 1 : L + 1;

    for (int t = 0; t < nthreads; t++) {
        worker_t *w = &workers[t];
        w->id = t;
        w->rng = 0x9E3779B97F4A7C15ull ^ ((seed * 1000003ull + (uint64_t)t) * 0x2545F4914F6CDD1Dull);
        for (int i = 0; i < 16; i++) xs(&w->rng);
        w->arena_req = rd_unsigned_new("arenas.create");
        w->arena_ll = isolated ? rd_unsigned_new("arenas.create") : w->arena_req;
        int tc_req = MALLOCX_TCACHE_NONE, tc_ll = MALLOCX_TCACHE_NONE;
        if (tcache_on) {
            /* Like a real thread: one cache for everything the thread
             * allocates from a given arena. Mixed routing shares it between
             * short- and long-lived objects; isolated routing needs one per
             * arena, or the cache would hand objects across arenas. */
            w->tc_req_id = rd_unsigned_new("tcache.create");
            w->tc_ll_id = isolated ? rd_unsigned_new("tcache.create") : w->tc_req_id;
            w->has_tc = 1;
            tc_req = MALLOCX_TCACHE(w->tc_req_id);
            tc_ll = MALLOCX_TCACHE(w->tc_ll_id);
        }
        w->fl_req = MALLOCX_ARENA(w->arena_req) | tc_req;
        w->fl_ll = MALLOCX_ARENA(w->arena_ll) | tc_ll;
        w->wheel = bk_alloc((size_t)W * sizeof(void *));
        int max_objs = peak_objs > trough_objs ? peak_objs : trough_objs;
        w->req = bk_alloc((size_t)max_objs * sizeof(void *));
    }

    ssize_t dirty = -1, muzzy = -1; size_t sz = sizeof(dirty);
    mallctl("opt.dirty_decay_ms", &dirty, &sz, NULL, 0);
    sz = sizeof(muzzy);
    mallctl("opt.muzzy_decay_ms", &muzzy, &sz, NULL, 0);
    bool bg = false; sz = sizeof(bg);
    mallctl("background_thread", &bg, &sz, NULL, 0);
    fprintf(stderr,
            "# mode=%s p=%g L=%ld dist=%s N=%ld peak_objs=%d trough_objs=%d phase=%ld sizes=%s "
            "ll_sizes=%s ll_pos=%s burst=%d tcache=%s threads=%d sleep_ms=%ld pause_flush=%d pause_purge=%d seed=%llu "
            "jemalloc_page=%zu dirty_decay_ms=%zd muzzy_decay_ms=%zd background_thread=%d\n",
            mode, p, L, expo ? "exp" : "fixed", N, peak_objs, trough_objs, phase,
            arg(argc, argv, "sizes", "64,128,256,512"), arg(argc, argv, "ll_sizes", arg(argc, argv, "ll_size", "256")),
            pos, burst, tcache_on ? "on" : "off", nthreads, sleep_ms, pause_flush, pause_purge, (unsigned long long)seed,
            rd_size("arenas.page"), dirty, muzzy, (int)bg);

    /* Slab geometry of the first long-lived size class (used by analyze.py). */
    {
        size_t usable = nallocx(ll_sizes[0], 0);
        unsigned nbins = 0; size_t usz = sizeof(nbins);
        mallctl("arenas.nbins", &nbins, &usz, NULL, 0);
        for (unsigned i = 0; i < nbins; i++) {
            char name[64];
            snprintf(name, sizeof(name), "arenas.bin.%u.size", i);
            if (rd_size(name) != usable) continue;
            uint32_t nregs = 0; usz = sizeof(nregs);
            snprintf(name, sizeof(name), "arenas.bin.%u.nregs", i);
            mallctl(name, &nregs, &usz, NULL, 0);
            snprintf(name, sizeof(name), "arenas.bin.%u.slab_size", i);
            fprintf(stderr, "# ll_class usable=%zu nregs=%u slab_size=%zu\n", usable, nregs, rd_size(name));
        }
    }

    printf("request,phase,live_ll,live_ll_bytes,allocated,active,resident,mapped,"
           "arena_req_pactive,arena_ll_pactive,live_ll_by_class,pdirty,pmuzzy,metadata,rss_kib\n");
    pthread_barrier_init(&bar, NULL, (unsigned)nthreads);
    pthread_t th[MAXT];
    for (int t = 1; t < nthreads; t++) pthread_create(&th[t], NULL, run, &workers[t]);
    run(&workers[0]);
    for (int t = 1; t < nthreads; t++) pthread_join(th[t], NULL);
    long live = 0;
    for (int t = 0; t < nthreads; t++) live += workers[t].live_ll;
    fprintf(stderr, "# done: long-lived still live=%ld\n", live);
    return 0;
}
