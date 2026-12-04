#!/usr/bin/env python3
"""Open long-lived client connections gradually, hold them, then close them.

Usage: idle_clients.py PROTO PORT N OPEN_SECONDS HOLD_SECONDS
  PROTO: redis (sends PING) or http (sends one keepalive GET)
Connections are opened at evenly spaced times over OPEN_SECONDS, each sends one
request and reads the reply, and all are held open until HOLD_SECONDS after the
start, then closed.
"""
import socket, sys, time
proto, port, n, open_s, hold_s = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), float(sys.argv[4]), float(sys.argv[5])
req = b"PING\r\n" if proto == "redis" else b"GET / HTTP/1.1\r\nHost: localhost\r\nConnection: keep-alive\r\n\r\n"
t0 = time.time()
socks = []
for i in range(n):
    target = t0 + open_s * i / n
    d = target - time.time()
    if d > 0:
        time.sleep(d)
    s = socket.create_connection(("127.0.0.1", port))
    s.sendall(req)
    s.recv(65536)
    socks.append(s)
rest = t0 + hold_s - time.time()
if rest > 0:
    time.sleep(rest)
for s in socks:
    s.close()
print(f"idle_clients: opened and closed {len(socks)} connections", file=sys.stderr)
