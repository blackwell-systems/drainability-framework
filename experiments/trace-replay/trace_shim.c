/*
 * trace_shim.c: LD_PRELOAD allocation tracer.
 *
 * Records every malloc/calloc/realloc/free/posix_memalign/aligned_alloc/
 * memalign call of the traced process to a binary file, with a call-site id
 * computed from the stack. Realloc is recorded as a free of the old block
 * followed by an allocation of the new one.
 *
 * Environment:
 *   TRACE_OUT    output path prefix (default /tmp/trace); the file is
 *                <prefix>.<pid>.bin, plus <prefix>.<pid>.sites (site id ->
 *                return addresses) and <prefix>.<pid>.maps (/proc/self/maps)
 *   TRACE_DEPTH  stack frames hashed into the site id (default 6)
 *
 * Phase markers: each SIGRTMIN+3 delivered to the process increments a
 * counter; the next recorded event is preceded by an 'M' record whose size
 * field holds the marker number (1, 2, ...). The handler only increments an
 * atomic counter, so it never takes the trace lock.
 *
 * Forked children start their own trace file (<prefix>.<childpid>.bin).
 *
 * Record format (little-endian, 32 bytes):
 *   uint8  op        'A' allocate, 'F' free, 'M' phase marker
 *   uint8  pad[3]
 *   uint32 tid
 *   uint64 ptr
 *   uint64 size      requested size (0 for frees)
 *   uint64 site      call-site hash (0 for frees)
 */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <execinfo.h>
#include <fcntl.h>
#include <pthread.h>
#include <signal.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/syscall.h>
#include <unistd.h>

typedef struct __attribute__((packed)) {
    uint8_t op;
    uint8_t pad[3];
    uint32_t tid;
    uint64_t ptr;
    uint64_t size;
    uint64_t site;
} rec_t;

static void *(*real_malloc)(size_t);
static void (*real_free)(void *);
static void *(*real_calloc)(size_t, size_t);
static void *(*real_realloc)(void *, size_t);
static int (*real_posix_memalign)(void **, size_t, size_t);
static void *(*real_aligned_alloc)(size_t, size_t);
static void *(*real_memalign)(size_t, size_t);

/* Bootstrap arena for allocations made while dlsym is resolving symbols. */
static char boot_buf[1 << 16];
static size_t boot_off;
static int resolving;

static __thread int in_hook;
static int active;  /* set once initialised */
static int out_fd = -1;
static int depth = 6;
static pthread_mutex_t lock = PTHREAD_MUTEX_INITIALIZER;
#define BUF_RECS 65536
static rec_t buf[BUF_RECS];
static size_t nbuf;
static char prefix[512] = "/tmp/trace";
static atomic_uint markers_raised;
static unsigned markers_written;

/* Site table: open addressing, site hash -> frames. */
#define SITE_CAP (1 << 16)
#define MAXF 12
typedef struct { uint64_t h; int n; void *f[MAXF]; } site_t;
static site_t *sites;

static int is_boot(void *p) { return (char *)p >= boot_buf && (char *)p < boot_buf + sizeof(boot_buf); }

static void *boot_alloc(size_t n) {
    n = (n + 15) & ~(size_t)15;
    if (boot_off + n > sizeof(boot_buf)) return NULL;
    void *p = boot_buf + boot_off;
    boot_off += n;
    return p;
}

static void resolve(void) {
    if (real_malloc || resolving) return;
    resolving = 1;
    real_malloc = dlsym(RTLD_NEXT, "malloc");
    real_free = dlsym(RTLD_NEXT, "free");
    real_calloc = dlsym(RTLD_NEXT, "calloc");
    real_realloc = dlsym(RTLD_NEXT, "realloc");
    real_posix_memalign = dlsym(RTLD_NEXT, "posix_memalign");
    real_aligned_alloc = dlsym(RTLD_NEXT, "aligned_alloc");
    real_memalign = dlsym(RTLD_NEXT, "memalign");
    resolving = 0;
}

static void flush_locked(void) {
    size_t off = 0, len = nbuf * sizeof(rec_t);
    while (off < len) {
        ssize_t w = write(out_fd, (char *)buf + off, len - off);
        if (w <= 0) break;
        off += (size_t)w;
    }
    nbuf = 0;
}

static uint64_t site_of(void) {
    void *fr[MAXF + 3];
    int n = backtrace(fr, depth + 2);
    /* Frames 0 and 1 are inside the shim (site_of and the hook). */
    uint64_t h = 1469598103934665603ull;
    int start = n > 2 ? 2 : n, cnt = 0;
    for (int i = start; i < n && cnt < depth; i++, cnt++) {
        h ^= (uint64_t)(uintptr_t)fr[i];
        h *= 1099511628211ull;
    }
    if (h == 0) h = 1;
    if (sites) {
        uint64_t idx = h & (SITE_CAP - 1);
        for (int probe = 0; probe < 64; probe++, idx = (idx + 1) & (SITE_CAP - 1)) {
            if (sites[idx].h == h) break;
            if (sites[idx].h == 0) {
                sites[idx].h = h;
                sites[idx].n = cnt;
                for (int i = 0; i < cnt; i++) sites[idx].f[i] = fr[start + i];
                break;
            }
        }
    }
    return h;
}

static void record(uint8_t op, void *p, size_t size, int want_site) {
    if (!active || in_hook || !p) return;
    in_hook = 1;
    uint64_t site = 0;
    rec_t r;
    memset(&r, 0, sizeof(r));
    r.op = op;
    r.tid = (uint32_t)syscall(SYS_gettid);
    r.ptr = (uint64_t)(uintptr_t)p;
    r.size = size;
    pthread_mutex_lock(&lock);
    unsigned raised = atomic_load(&markers_raised);
    while (markers_written < raised) {
        rec_t mk;
        memset(&mk, 0, sizeof(mk));
        mk.op = 'M';
        mk.tid = r.tid;
        mk.size = ++markers_written;
        buf[nbuf++] = mk;
        if (nbuf == BUF_RECS) flush_locked();
    }
    if (want_site) site = site_of();
    r.site = site;
    buf[nbuf++] = r;
    if (nbuf == BUF_RECS) flush_locked();
    pthread_mutex_unlock(&lock);
    in_hook = 0;
}

__attribute__((constructor)) static void init(void) {
    resolve();
    in_hook = 1;
    const char *pre = getenv("TRACE_OUT");
    if (pre) snprintf(prefix, sizeof(prefix), "%s", pre);
    const char *d = getenv("TRACE_DEPTH");
    if (d) { depth = atoi(d); if (depth < 1) depth = 1; if (depth > MAXF) depth = MAXF; }
    char path[640];
    snprintf(path, sizeof(path), "%s.%d.bin", prefix, (int)getpid());
    out_fd = open(path, O_WRONLY | O_CREAT | O_TRUNC, 0644);
    sites = real_calloc(SITE_CAP, sizeof(site_t));
    void *warm[4];
    backtrace(warm, 4);  /* loads the unwinder now, outside any hook */
    in_hook = 0;
    if (out_fd >= 0 && sites) active = 1;
}

__attribute__((destructor)) static void fini(void) {
    if (!active) return;
    in_hook = 1;
    pthread_mutex_lock(&lock);
    flush_locked();
    active = 0;
    pthread_mutex_unlock(&lock);
    close(out_fd);
    char path[640];
    snprintf(path, sizeof(path), "%s.%d.sites", prefix, (int)getpid());
    FILE *f = fopen(path, "w");
    if (f) {
        for (int i = 0; i < SITE_CAP; i++) {
            if (!sites[i].h) continue;
            fprintf(f, "%016llx", (unsigned long long)sites[i].h);
            for (int j = 0; j < sites[i].n; j++) fprintf(f, " %p", sites[i].f[j]);
            fprintf(f, "\n");
        }
        fclose(f);
    }
    snprintf(path, sizeof(path), "%s.%d.maps", prefix, (int)getpid());
    FILE *in = fopen("/proc/self/maps", "r"), *out = fopen(path, "w");
    if (in && out) {
        char line[1024];
        while (fgets(line, sizeof(line), in)) fputs(line, out);
    }
    if (in) fclose(in);
    if (out) fclose(out);
}

static void on_marker(int sig) { (void)sig; atomic_fetch_add(&markers_raised, 1); }

/* Hold the trace lock across fork so the buffer is consistent; in the child,
 * drop the parent's buffered records and start the child's own file. */
static void atfork_prepare(void) { pthread_mutex_lock(&lock); }
static void atfork_parent(void) { pthread_mutex_unlock(&lock); }
static void atfork_child(void) {
    nbuf = 0;
    if (out_fd >= 0) close(out_fd);
    char path[640];
    snprintf(path, sizeof(path), "%s.%d.bin", prefix, (int)getpid());
    out_fd = open(path, O_WRONLY | O_CREAT | O_TRUNC, 0644);
    if (out_fd < 0) active = 0;
    pthread_mutex_init(&lock, NULL);
}
__attribute__((constructor(200))) static void reg_fork(void) {
    pthread_atfork(atfork_prepare, atfork_parent, atfork_child);
    struct sigaction sa;
    memset(&sa, 0, sizeof(sa));
    sa.sa_handler = on_marker;
    sa.sa_flags = SA_RESTART;
    sigaction(SIGRTMIN + 3, &sa, NULL);
}

void *malloc(size_t n) {
    if (!real_malloc) { resolve(); if (!real_malloc) return boot_alloc(n); }
    void *p = real_malloc(n);
    record('A', p, n, 1);
    return p;
}

void *calloc(size_t a, size_t b) {
    if (!real_calloc) {
        if (resolving) { void *p = boot_alloc(a * b); if (p) memset(p, 0, a * b); return p; }
        resolve();
        if (!real_calloc) { void *p = boot_alloc(a * b); if (p) memset(p, 0, a * b); return p; }
    }
    void *p = real_calloc(a, b);
    record('A', p, a * b, 1);
    return p;
}

void free(void *p) {
    if (!p || is_boot(p)) return;
    if (!real_free) resolve();
    record('F', p, 0, 0);
    real_free(p);
}

void *realloc(void *p, size_t n) {
    if (is_boot(p)) {
        void *q = malloc(n);
        if (q) memcpy(q, p, n);  /* boot blocks are small; over-read is within boot_buf */
        return q;
    }
    if (!real_realloc) resolve();
    void *q = real_realloc(p, n);
    if (q) {
        if (p) record('F', p, 0, 0);
        record('A', q, n, 1);
    }
    return q;
}

int posix_memalign(void **out, size_t al, size_t n) {
    if (!real_posix_memalign) resolve();
    int rc = real_posix_memalign(out, al, n);
    if (rc == 0) record('A', *out, n, 1);
    return rc;
}

void *aligned_alloc(size_t al, size_t n) {
    if (!real_aligned_alloc) resolve();
    void *p = real_aligned_alloc(al, n);
    record('A', p, n, 1);
    return p;
}

void *memalign(size_t al, size_t n) {
    if (!real_memalign) resolve();
    void *p = real_memalign(al, n);
    record('A', p, n, 1);
    return p;
}
