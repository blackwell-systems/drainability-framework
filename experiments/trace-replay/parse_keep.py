#!/usr/bin/env python3
""""Parse big, keep small": a batch-processing workload with long-lived summary records.

Run with PYTHONMALLOC=malloc so every Python object is allocated with malloc
(and so seen by the tracer). Usage: parse_keep.py BATCHES_PER_PEAK BATCH_SIZE

Phase 0 builds 50 JSON document texts (about 1,500 values each). Then two
cycles of:
  peak   (marker 1/4): BATCHES_PER_PEAK batches; each parses BATCH_SIZE documents,
                       keeps them all alive while the batch is processed, and
                       right after parsing each document creates a small
                       summary record (a tuple of two new strings and an int)
                       that is kept in a long-lived index; the batch is then
                       dropped
  trough (marker 2/5): light work (small batches of 5 documents); the index
                       survives
  after  (marker 3/6): this cycle's index is dropped, light work continues
Markers are sent to this process with SIGRTMIN+3 (see trace_shim.c).
"""
import json
import os
import random
import signal
import sys

def mark():
    os.kill(os.getpid(), signal.SIGRTMIN + 3)

def make_doc(rng, i):
    return {
        "id": i,
        "owner": {"name": f"user{rng.randrange(100000)}", "team": rng.choice(["a", "b", "c", "d"]),
                  "tags": [f"t{rng.randrange(1000)}" for _ in range(8)]},
        "items": [{"sku": f"sku-{rng.randrange(10**6)}", "qty": rng.randrange(1, 9),
                   "price": round(rng.random() * 100, 2), "note": "x" * rng.randrange(4, 40)}
                  for _ in range(rng.randrange(150, 250))],
    }

def process_batch(texts, start, n, index):
    batch = []
    for j in range(n):
        d = json.loads(texts[(start + j) % len(texts)])
        batch.append(d)
        if index is not None:
            index.append((f"{d['id']}:{start + j}", d["owner"]["name"] + "!", len(d["items"])))
    total = sum(len(d["items"]) for d in batch)
    del batch
    return total

def main():
    batches = int(sys.argv[1]) if len(sys.argv) > 1 else 10
    bsize = int(sys.argv[2]) if len(sys.argv) > 2 else 100
    rng = random.Random(1)
    texts = [json.dumps(make_doc(rng, i)) for i in range(50)]
    counter = 0
    for cycle in range(2):
        index = []
        mark()                                    # peak
        for b in range(batches):
            process_batch(texts, counter, bsize, index)
            counter += bsize
        mark()                                    # trough
        for b in range(40):
            process_batch(texts, counter, 5, None)
            counter += 5
        del index
        mark()                                    # after
        for b in range(40):
            process_batch(texts, counter, 5, None)
            counter += 5
    print("parse_keep: done", file=sys.stderr)

if __name__ == "__main__":
    main()
