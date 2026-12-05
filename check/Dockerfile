# routecheck: would routing allocations by lifetime reduce a program's retained
# memory? Build from the repository root:
#   docker build -t routecheck -f check/Dockerfile .
FROM ubuntu:24.04
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
      build-essential ca-certificates curl bzip2 binutils python3 \
    && rm -rf /var/lib/apt/lists/*
# jemalloc 5.3.0 with 4 KiB pages, as in the paper's replays.
RUN curl -fsSL -o /tmp/je.tar.bz2 https://github.com/jemalloc/jemalloc/releases/download/5.3.0/jemalloc-5.3.0.tar.bz2 \
    && mkdir -p /src && tar -xjf /tmp/je.tar.bz2 -C /src && cd /src/jemalloc-5.3.0 \
    && ./configure --prefix=/opt/je12 --with-lg-page=12 --disable-cxx >/dev/null \
    && make -j2 >/dev/null && make install_lib install_include >/dev/null \
    && rm -rf /src /tmp/je.tar.bz2
COPY experiments/trace-replay/trace_shim.c experiments/trace-replay/replay.c \
     experiments/trace-replay/ticker.py experiments/trace-replay/mark.py \
     experiments/trace-replay/gate.py check/report.py /opt/routecheck/
COPY check/routecheck /usr/local/bin/routecheck
RUN cd /opt/routecheck \
    && gcc -O2 -fPIC -shared -o trace_shim.so trace_shim.c -ldl -lpthread \
    && gcc -O2 -o replay replay.c -I/opt/je12/include -L/opt/je12/lib -Wl,-rpath,/opt/je12/lib -ljemalloc \
    && chmod +x /usr/local/bin/routecheck
WORKDIR /work
ENTRYPOINT ["routecheck"]
