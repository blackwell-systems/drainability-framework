# jemalloc 5.3.0 built three times with different page sizes (the allocator's
# granule for small-object slabs and purging): 4 KiB, 16 KiB, 64 KiB.
FROM ubuntu:24.04
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
      build-essential ca-certificates curl bzip2 autoconf python3 python3-matplotlib python3-numpy \
    && rm -rf /var/lib/apt/lists/*
RUN curl -fsSL -o /tmp/je.tar.bz2 \
      https://github.com/jemalloc/jemalloc/releases/download/5.3.0/jemalloc-5.3.0.tar.bz2 \
    && mkdir -p /src && tar -xjf /tmp/je.tar.bz2 -C /src
RUN for lg in 12 14 16; do \
      cp -r /src/jemalloc-5.3.0 /src/je$lg && cd /src/je$lg && \
      ./configure --prefix=/opt/je$lg --with-lg-page=$lg --disable-cxx >/dev/null && \
      make -j2 >/dev/null && make install_lib install_include >/dev/null || exit 1; \
    done
WORKDIR /work
