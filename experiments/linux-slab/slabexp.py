#!/usr/bin/env python3
"""Structural retention in the Linux kernel's SLUB allocator.

Runs inside a privileged Linux container. Each file created on tmpfs allocates
one dentry (dentry cache) and one inode (shmem_inode_cache). We create N test
files, delete all but V of them in a chosen pattern, let the kernel free the
deleted objects, ask SLUB to discard empty slabs, and count the slabs that
remain pinned by the V survivors.

Usage: slabexp.py PATTERN V [N] [SEED]
  PATTERN: random (V survivors chosen uniformly at random),
           packed (the first V files created survive),
           stride (every 21st file survives, so at most one per slab).
Prints one JSON object.
"""
import json, os, random, shutil, subprocess, sys, time

CACHES = ("dentry", "shmem_inode_cache")
MNT = "/mnt/slabexp"
PAD = 30000          # padding files: fill partially used slabs before the test
STRIDE = 21          # >= objects per slab of both caches


def sysfs(cache, name):
    with open(f"/sys/kernel/slab/{cache}/{name}") as f:
        return int(f.read().split()[0])


def snapshot():
    return {c: {"slabs": sysfs(c, "slabs"), "objects": sysfs(c, "objects")} for c in CACHES}


def drop_and_shrink(rounds=2):
    for _ in range(rounds):
        with open("/proc/sys/vm/drop_caches", "w") as f:
            f.write("2\n")
        time.sleep(1.0)  # dentries and inodes are freed after an RCU grace period
        for c in CACHES:
            with open(f"/sys/kernel/slab/{c}/shrink", "w") as f:
                f.write("1\n")
        time.sleep(0.5)


def create(d, count):
    os.makedirs(d)
    for i in range(count):
        os.mknod(f"{d}/{i:x}")


def main():
    pattern, V = sys.argv[1], int(sys.argv[2])
    N = int(sys.argv[3]) if len(sys.argv) > 3 else 105000
    seed = int(sys.argv[4]) if len(sys.argv) > 4 else 1
    os.sched_setaffinity(0, {0})  # type: ignore[attr-defined]  # allocate from one CPU's slabs

    os.makedirs(MNT, exist_ok=True)
    subprocess.run(["mount", "-t", "tmpfs", "-o", "size=64m,nr_inodes=2000000", "tmpfs", MNT], check=True)
    try:
        drop_and_shrink()
        create(f"{MNT}/pad", PAD)
        drop_and_shrink()
        s0 = snapshot()

        create(f"{MNT}/t", N)
        s1 = snapshot()

        if pattern == "random":
            keep = set(random.Random(seed).sample(range(N), V))
        elif pattern == "packed":
            keep = set(range(V))
        elif pattern == "stride":
            keep = set(range(0, STRIDE * V, STRIDE))
            assert max(keep) < N
        else:
            raise SystemExit("unknown pattern " + pattern)
        for i in range(N):
            if i not in keep:
                os.unlink(f"{MNT}/t/{i:x}")

        time.sleep(3.0)          # RCU grace periods; no drop or shrink yet
        s2 = snapshot()          # includes empty slabs SLUB keeps cached
        drop_and_shrink()
        s3 = snapshot()          # empty slabs discarded
        print(json.dumps({"pattern": pattern, "V": V, "N": N, "seed": seed,
                          "base": s0, "created": s1, "freed": s2, "shrunk": s3,
                          "params": {c: {k: sysfs(c, k) for k in ("objs_per_slab", "order", "min_partial", "cpu_partial")} for c in CACHES},
                          "cpus_online": open("/sys/devices/system/cpu/online").read().strip()}))
    finally:
        shutil.rmtree(f"{MNT}/t", ignore_errors=True)
        shutil.rmtree(f"{MNT}/pad", ignore_errors=True)
        subprocess.run(["umount", MNT])


if __name__ == "__main__":
    main()
