#!/bin/sh
# nginx serving a static page, with long-lived keepalive connections opened
# during peak traffic. Usage: workload_nginx.sh TRACE_PREFIX
# Phase markers (sent to the worker): 1 peak 1, 2 trough 1, 3 after 1, 4 peak 2,
# 5 trough 2, 6 after 2.
set -e
PRE=$1
cat > /tmp/nginx.conf <<'CONF'
daemon off;
master_process on;
worker_processes 1;
error_log /tmp/nginx-error.log warn;
pid /tmp/nginx.pid;
events { worker_connections 20000; }
http {
  access_log off;
  keepalive_timeout 600s;
  keepalive_requests 10000000;
  server { listen 8080; location / { root /var/www/html; index index.nginx-debian.html; } }
}
CONF
TRACE_OUT=$PRE LD_PRELOAD=/work/trace_shim.so nginx -c /tmp/nginx.conf &
sleep 1
W=$(pgrep -f "nginx: worker")
for cycle in 1 2; do
  python3 /work/mark.py $W
  wrk -t 2 -c 50 -d 6s http://127.0.0.1:8080/ >/dev/null &
  BP=$!
  python3 /work/idle_clients.py http 8080 2000 4 14 &
  IP=$!
  wait $BP
  python3 /work/mark.py $W
  wrk -t 1 -c 2 -d 2s http://127.0.0.1:8080/ >/dev/null
  wait $IP
  python3 /work/mark.py $W
  wrk -t 1 -c 2 -d 2s http://127.0.0.1:8080/ >/dev/null
done
kill -QUIT $(cat /tmp/nginx.pid) 2>/dev/null || true
sleep 2
