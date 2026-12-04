# Trace-replay environment: allocation tracer, jemalloc 5.3.0 at three page
# sizes, and the traced programs (Redis 7.2.5 built with libc malloc so the
# tracer can see its allocations; SQLite 3.46.1 speedtest1; Python 3.12;
# nginx and the wrk load generator from Ubuntu packages).
FROM ubuntu:24.04
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
      build-essential ca-certificates curl bzip2 unzip binutils pkg-config \
      python3 python3-matplotlib python3-numpy \
    && rm -rf /var/lib/apt/lists/*
RUN curl -fsSL -o /tmp/je.tar.bz2 https://github.com/jemalloc/jemalloc/releases/download/5.3.0/jemalloc-5.3.0.tar.bz2 \
    && mkdir -p /src && tar -xjf /tmp/je.tar.bz2 -C /src \
    && for lg in 12 14 16; do \
         cp -r /src/jemalloc-5.3.0 /src/je$lg && cd /src/je$lg && \
         ./configure --prefix=/opt/je$lg --with-lg-page=$lg --disable-cxx >/dev/null && \
         make -j2 >/dev/null && make install_lib install_include >/dev/null || exit 1; \
       done
RUN curl -fsSL -o /tmp/redis.tar.gz https://download.redis.io/releases/redis-7.2.5.tar.gz \
    && tar -xzf /tmp/redis.tar.gz -C /src && cd /src/redis-7.2.5 \
    && make -j2 MALLOC=libc BUILD_TLS=no >/dev/null \
    && cp src/redis-server src/redis-benchmark src/redis-cli /usr/local/bin/
RUN mkdir -p /src/sqlite && cd /src/sqlite \
    && curl -fsSL -o amal.zip https://www.sqlite.org/2024/sqlite-amalgamation-3460100.zip \
    && unzip -q amal.zip \
    && curl -fsSL -o speedtest1.c https://raw.githubusercontent.com/sqlite/sqlite/version-3.46.1/test/speedtest1.c \
    && gcc -O2 -I sqlite-amalgamation-3460100 -o /usr/local/bin/speedtest1 speedtest1.c \
         sqlite-amalgamation-3460100/sqlite3.c -lpthread -ldl -lm
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends nginx wrk git jq \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /work
