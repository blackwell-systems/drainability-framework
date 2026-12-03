# mimalloc 2.1.2 (Ubuntu 24.04 package).
FROM ubuntu:24.04
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
      build-essential libmimalloc-dev python3 python3-matplotlib python3-numpy \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /work
