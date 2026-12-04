#!/usr/bin/env python3
"""Send a phase marker (SIGRTMIN+3) to a traced process: mark.py PID"""
import os, signal, sys
os.kill(int(sys.argv[1]), signal.SIGRTMIN + 3)
