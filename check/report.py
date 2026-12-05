#!/usr/bin/env python3
"""Turn routecheck's replay and gate output into a plain-language report.

Usage: report.py TRACE_BASE WORKDIR "COMMAND"
TRACE_BASE is the trace path without .bin; the tracer also wrote
TRACE_BASE.sites (site hash -> return addresses) and TRACE_BASE.maps.
"""
import bisect, os, re, subprocess, sys

base, work, cmd = sys.argv[1], sys.argv[2], sys.argv[3]


def count_events(path):
    events = markers = 0
    with open(path, "rb") as f:
        while True:
            chunk = f.read(32 << 20)          # multiple of the 32-byte record
            if not chunk:
                break
            events += len(chunk) // 32
            markers += chunk[0::32].count(b"M")
    return events - markers, markers


def load_maps(path):
    maps = []
    for line in open(path):
        parts = line.split()
        if len(parts) < 6 or not parts[5].startswith("/"):
            continue
        lo, hi = (int(x, 16) for x in parts[0].split("-"))
        maps.append((lo, hi, int(parts[2], 16), parts[5]))
    maps.sort()
    return maps


_symbols = {}


def has_symbols(mod):
    """True if the module has a full symbol table or debug info. Stripped binaries keep only
    exported symbols, and addr2line then reports the nearest export, which is usually wrong."""
    if mod not in _symbols:
        try:
            secs = subprocess.run(["readelf", "-S", "-W", mod], capture_output=True, text=True, timeout=10).stdout
            _symbols[mod] = ".symtab" in secs or ".debug_info" in secs
        except (OSError, subprocess.TimeoutExpired):
            _symbols[mod] = False
    return _symbols[mod]


def resolve(addr, maps):
    i = bisect.bisect_right([m[0] for m in maps], addr) - 1
    if i < 0 or addr >= maps[i][1]:
        return f"0x{addr:x}", ""
    lo, _, off, mod = maps[i]
    rel = addr - lo + off - 1                 # return address -> call instruction
    name = "??"
    if not has_symbols(mod):
        return f"{os.path.basename(mod)}+0x{rel:x}", os.path.basename(mod)
    try:
        out = subprocess.run(["addr2line", "-f", "-C", "-e", mod, hex(rel)],
                             capture_output=True, text=True, timeout=10).stdout.split("\n")
        name = out[0] if out and out[0] else "??"
    except (OSError, subprocess.TimeoutExpired):
        pass
    return (name if name != "??" else f"{os.path.basename(mod)}+0x{rel:x}"), os.path.basename(mod)


SKIP = ("trace_shim.so",)


def describe_site(h, frames, maps):
    out = []
    for a in frames:
        name, mod = resolve(a, maps)
        if mod in SKIP:
            continue
        out.append(f"{name} ({mod})" if mod and not name.startswith(mod) else name)
        if len(out) == 3:
            break
    return " <- ".join(out) or h


events, markers = count_events(base + ".bin")
gate = open(os.path.join(work, "gate.txt")).read()
profile = open(os.path.join(work, "profile.txt")).read()

print()
print(f"routecheck: {cmd}")
print(f"Trace: {events:,} allocations and frees, {markers} phase markers")
print()
if markers < 2:
    print("Not enough phases to check. The check compares the first phase with the next, so it needs")
    print("at least two phase markers. Use a shorter --interval, a longer-running workload, or (with")
    print("--self-marked) make sure the program sends its markers.")
    sys.exit(0)

g1 = re.search(r"G1 footprint: short-lived peak (\d+) slabs vs 10 x packed (\d+): (PASS|FAIL)", gate)
g2 = re.search(r"G2 predictability \(class=phase\): catches ([\d.]+)%, misroutes ([\d.]+)%: (PASS|FAIL)", gate)
nlong = re.search(r"long-lived objects allocated in peak 1 and alive at trough 1: (\d+)", gate)
if not (g1 and g2 and nlong):
    print("The check could not be completed. Gate output:")
    print(gate)
    sys.exit(1)

foot, ten_packed, g1ok = int(g1.group(1)), int(g1.group(2)), g1.group(3) == "PASS"
catch, mis, g2ok = float(g2.group(1)), float(g2.group(2)), g2.group(3) == "PASS"
print(f"Long-lived objects (allocated in the first phase, still alive in the next): {int(nlong.group(1)):,}")
print(f"1. Footprint: short-lived objects in the same size classes peaked at {foot:,} slabs;")
print(f"   routing can pay only if that is at least {ten_packed:,} (10 x what the long-lived objects need).  {'PASS' if g1ok else 'FAIL'}")
print(f"2. Predictability: routing by call site would catch {catch:.1f}% of long-lived allocations")
print(f"   (need >= 80%) and misroute {mis:.2f}% of short-lived ones (need <= 5%).  {'PASS' if g2ok else 'FAIL'}")
print()
if int(nlong.group(1)) == 0:
    result = ("No objects allocated in the first phase outlived it, so there is nothing for lifetime\n"
               "routing to separate in this run. Try a longer --interval or mark phases yourself.")
elif not g1ok:
    result = ("Lifetime routing is unlikely to reduce this program's retained memory. Its long-lived\n"
               "objects are not surrounded by enough short-lived objects of the same sizes to scatter\n"
               "them across many slabs, so an allocator already keeps them fairly packed.")
elif not g2ok:
    result = ("The footprint condition holds, so long-lived objects can pin many slabs, but call sites do\n"
               "not predict which allocations will be long-lived. Routing by call site would not work;\n"
               "allocating the long-lived objects first in each unit of work, or another lifetime signal\n"
               "the program knows, might.")
else:
    result = ("Lifetime routing could reduce retained memory. Give the long-lived call sites below their\n"
               "own arena or heap (jemalloc: arenas.create with MALLOCX_ARENA; mimalloc: mi_heap_new),\n"
               "or allocate those objects at the start of each unit of work.")
print("Result: " + result)

sites = {}
if os.path.exists(base + ".sites"):
    for line in open(base + ".sites"):
        p = line.split()
        if p:
            sites[p[0]] = [int(x, 16) for x in p[1:]]
maps = load_maps(base + ".maps") if os.path.exists(base + ".maps") else []
top = re.findall(r"longsite ([0-9a-f]{16}) long (\d+) of (\d+)", profile)
if top:
    print()
    print("Call sites with the most long-lived allocations (innermost frame first; module+offset")
    print("where the binary has no symbols, which addr2line can resolve against its debug symbols):")
    for h, nl, n in top[:5]:
        frames = sites.get(h, [])
        print(f"  {int(nl):>9,} of {int(n):>9,} long-lived  {describe_site(h, frames, maps) if frames else h}")
print()
print("Limits: one run of one workload; lifetimes are judged against the phase markers. See")
print("https://github.com/blackwell-systems/drainability-framework/tree/main/check")
