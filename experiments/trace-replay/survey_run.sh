#!/bin/sh
# Survey (see SURVEY_PLAN.md): trace each workload, then gate its largest trace.
set -u
./build.sh >/dev/null
mkdir -p traces/survey results/survey
rm -f traces/survey/* results/survey/*
T=/work/traces/survey
batch() {  # name interval cmd...
  n=$1; iv=$2; shift 2
  TRACE_OUT=$T/$n LD_PRELOAD=/work/trace_shim.so python3 /work/ticker.py $iv "$@" >/dev/null 2>&1 \
    || echo "$n: command failed (exit $?)" >> results/survey/RUNLOG.txt
}
# --- batch workloads ---
batch py-compileall 1 env PYTHONMALLOC=malloc python3 -m compileall -f -q /usr/lib/python3.12
batch py-zipfile 1 env PYTHONMALLOC=malloc python3 -m zipfile -c /tmp/stdlib.zip /usr/lib/python3.12
batch sqlite-orm 0.5 speedtest1 --testset orm --size 50 /tmp/s-orm.db
batch sqlite-json 0.5 speedtest1 --testset json --size 50 /tmp/s-json.db
rm -rf /tmp/repo && cp -r /src/redis-7.2.5 /tmp/repo && (cd /tmp/repo && git init -q && git add -A && git -c user.email=s@x -c user.name=s commit -qm init)
(cd /tmp/repo && batch git-gc 1 git gc --aggressive -q)
python3 -c "
import json, random
r = random.Random(1)
json.dump([{'sku': f'sku-{r.randrange(10**6)}', 'qty': r.randrange(1, 9), 'price': round(r.random()*100, 2),
            'tags': [f't{r.randrange(100)}' for _ in range(4)]} for _ in range(200000)], open('/tmp/big.json', 'w'))"
batch jq 0.5 sh -c "jq '[.[] | select(.qty > 3) | {sku, qty}]' /tmp/big.json > /dev/null"
# --- servers with load phases ---
TRACE_OUT=$T/redis-lists LD_PRELOAD=/work/trace_shim.so redis-server --save "" --appendonly no --port 6379 --daemonize no --loglevel warning >/dev/null 2>&1 &
RP=$!; sleep 1
for c in 1 2; do
  python3 /work/mark.py $RP
  redis-benchmark -q -c 20 -n 300000 -r 50000 -t lpush,lrange_100 >/dev/null 2>&1
  python3 /work/mark.py $RP
  redis-benchmark -q -c 1 -n 5000 -t get >/dev/null 2>&1
  python3 /work/mark.py $RP
done
redis-cli shutdown nosave >/dev/null 2>&1; sleep 1
head -c 1048576 /dev/urandom > /var/www/html/big.bin
cat > /tmp/nginx-survey.conf <<'CONF'
daemon off; master_process on; worker_processes 1; error_log /tmp/ns-error.log warn; pid /tmp/ns.pid;
events { worker_connections 20000; }
http { access_log off; keepalive_timeout 600s; server { listen 8081; location / { root /var/www/html; } } }
CONF
TRACE_OUT=$T/nginx-large LD_PRELOAD=/work/trace_shim.so nginx -c /tmp/nginx-survey.conf >/dev/null 2>&1 &
sleep 1; W=$(pgrep -f "nginx: worker" | head -1)
for c in 1 2; do
  python3 /work/mark.py $W
  wrk -t 2 -c 200 -d 6s http://127.0.0.1:8081/big.bin >/dev/null 2>&1
  python3 /work/mark.py $W
  wrk -t 1 -c 2 -d 2s http://127.0.0.1:8081/big.bin >/dev/null 2>&1
  python3 /work/mark.py $W
done
kill -QUIT $(cat /tmp/ns.pid) 2>/dev/null; sleep 2
# --- gate every workload's largest trace ---
export MALLOC_CONF=dirty_decay_ms:0,muzzy_decay_ms:0
for n in py-compileall py-zipfile sqlite-orm sqlite-json git-gc jq redis-lists nginx-large; do
  f=$(ls -S traces/survey/$n.*.bin 2>/dev/null | head -1)
  { echo "=== $n"; if [ -z "$f" ]; then echo "no trace"; continue; fi
    echo "trace $(basename $f) events=$(( $(stat -c %s $f) / 32 )) markers=$(python3 -c "
import numpy as np; dt=np.dtype([('op','u1'),('pad','u1',3),('tid','<u4'),('ptr','<u8'),('size','<u8'),('site','<u8')])
e=np.memmap('$f',dtype=dt,mode='r'); print(int((e['op']==ord('M')).sum()))")"
    ./replay_p12 trace=$f mode=profile class=phase > results/survey/$n.profile.txt 2>&1
    ./replay_p12 trace=$f mode=site class=phase sample=0 out=results/survey/${n}_site 2>/dev/null
    python3 gate.py results/survey/${n}_site results/survey/$n.profile.txt 2>&1
  } >> results/survey/GATES.txt
done
echo done
