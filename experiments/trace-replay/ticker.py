#!/usr/bin/env python3
"""Run a command and send a phase marker (SIGRTMIN+3) to it and all its
descendants every INTERVAL seconds until it exits. Usage: ticker.py INTERVAL CMD..."""
import os, signal, subprocess, sys, time

def descendants(pid):
    out, todo = [], [pid]
    while todo:
        p = todo.pop()
        try:
            kids = open(f"/proc/{p}/task/{p}/children").read().split()
        except OSError:
            kids = []
        for k in kids:
            out.append(int(k)); todo.append(int(k))
    return out

interval = float(sys.argv[1])
proc = subprocess.Popen(sys.argv[2:])
while proc.poll() is None:
    time.sleep(interval)
    for pid in [proc.pid] + descendants(proc.pid):
        try:
            os.kill(pid, signal.SIGRTMIN + 3)
        except ProcessLookupError:
            pass
sys.exit(proc.returncode)
