# Check your own program: would lifetime routing reduce its memory?

In slab and arena allocators, a long-lived object can keep a whole slab from
being returned after its neighbours are freed. Giving long-lived objects their
own arena ("lifetime routing") fixes that, but only under two conditions
(Section 6.3 of the [paper](../README.md)):

1. **Footprint:** short-lived objects build a large footprint in the same size
   classes as the long-lived ones, so the long-lived objects end up scattered
   over many slabs.
2. **Predictability:** the call site that allocates an object predicts whether
   it will be long-lived.

`routecheck` traces one run of a program and reports both checks: no changes to
the program and no routing experiment. In the paper's tests, most real programs
failed the footprint check, so the usual answer is "routing would not help",
which is worth knowing before re-architecting an allocator.

## Run it

You need Docker. From the repository root, build the image once:

```sh
docker build -t routecheck -f check/Dockerfile .
```

Then run your program under it. The program must run inside the container (a
Linux user space), so mount its directory:

```sh
docker run --rm -v "$PWD:/work" routecheck -- ./my-program --its-args
```

For a Python program, add `-e PYTHONMALLOC=malloc` so that Python's objects are
allocated with `malloc`, where the tracer can see them:

```sh
docker run --rm -v "$PWD:/work" -e PYTHONMALLOC=malloc routecheck -- python3 my_job.py
```

A program you compile must be a Linux build; a macOS binary will not run in the
container. The image has GCC, so build it there:

```sh
docker run --rm -v "$PWD:/work" --entrypoint gcc routecheck -g -O2 -o my-program my-program.c
```

`-g` lets the report name functions. On Linux you can also build the tracer and
replayer natively; see the `Dockerfile` for the commands.

## Phases: what "long-lived" means

The check judges lifetimes against **phase markers**: an object is long-lived
if it is still alive at the next marker after it was allocated. The check reads
the phase **between the first and second markers** and treats everything before
the first marker as start-up, so that phase should be representative busy work.

- **Default, `--interval SECONDS` (1 s):** a marker every interval. Choose an
  interval much longer than one unit of work (a request, a batch, a document),
  or the temporaries of a unit that straddles a marker are counted as
  long-lived.
- **`--self-marked`:** the program marks its own phase boundaries, which is
  more accurate. Send signal `SIGRTMIN+3` to the process **when each phase
  begins**, so that the first marker starts the busy work you want checked:
  - C: `raise(SIGRTMIN + 3);`
  - Python: `os.kill(os.getpid(), signal.SIGRTMIN + 3)`
  - from outside, for a server between load phases: `kill -s RTMIN+3 <pid>`

## Reading the result

The report gives each check with its numbers, then one of these results:

| Footprint | Predictability | Result |
|---|---|---|
| fail | either | Routing is unlikely to help: the allocator already keeps long-lived objects fairly packed. |
| pass | fail | Long-lived objects can pin many slabs, but call sites do not predict them; routing by call site would not work. Allocating long-lived objects first in each unit of work might. |
| pass | pass | Routing could help. The report lists the call sites with the most long-lived allocations. |

It also lists the call sites with the most long-lived allocations. Function
names appear when the binary has symbols (build with `-g`, or install the
distribution's debug symbols); otherwise each frame is shown as module+offset.
For interpreted programs (Python, Perl), frames are inside the interpreter.

Example, the paper's constructed batch job (`experiments/trace-replay/parse_keep.py`):

```
Long-lived objects (allocated in the first phase, still alive in the next): 1,896
1. Footprint: short-lived objects in the same size classes peaked at 749 slabs;
   routing can pay only if that is at least 300 (10 x what the long-lived objects need).  PASS
2. Predictability: routing by call site would catch 83.6% of long-lived allocations
   (need >= 80%) and misroute 0.03% of short-lived ones (need <= 5%).  PASS

Result: Lifetime routing could reduce retained memory. ...
```

## Limits

- **Linux and glibc only.** The tracer is an `LD_PRELOAD` library that wraps
  `malloc` and friends. Statically linked programs, and programs with their own
  allocator (Go, Java, Redis built with jemalloc), are not seen; build them
  against libc `malloc` where possible.
- **Slow, and bounded by memory.** Every allocation is recorded with a stack
  hash, so the program runs several times slower and the trace takes 32 bytes
  per allocation and free. Replaying the trace needs memory in proportion to
  it: with Docker's default 2 GB, a trace of about 20 million events works and
  one of 70 million did not. Use a shorter workload than production, or give
  Docker more memory; routecheck says so if the replay runs out.
- **One run, one workload, one process.** The report covers the largest process
  traced (forked children get their own traces, kept with `--keep DIR`).
  Lifetimes depend on the load and on where the phase markers fall.
- **Working thresholds.** The 10x footprint and 80% / 5% predictability
  thresholds are the working values from the paper's experiments, not tuned
  constants. A near miss deserves a closer look rather than a firm answer.
- **Replayed on jemalloc with 4 KiB pages.** Slab counts are from replaying the
  trace through jemalloc 5.3.0; other allocators have different size classes.

## Files

`routecheck` (the command) and `report.py` (the report) are in this directory;
the tracer, replayer and gate are the research code in
[`experiments/trace-replay`](../experiments/trace-replay).
