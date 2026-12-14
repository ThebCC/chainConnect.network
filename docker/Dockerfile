# syntax=docker/dockerfile:1
# chainConnect.network - Multi-Architecture Build (linux/amd64 & Raspberry Pi linux/arm64)
# Compiles Original BitconnectCoin (BCC) & BitconnectX (BCCX) daemons + Qt5 GUI wallets
# Zero consensus changes. Zero hard forks.

FROM debian:bookworm-slim AS builder

ENV DEBIAN_FRONTEND=noninteractive
ARG OPENSSL_VER=1.0.2u
ARG BDB_VER=4.8.30.NC

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential ca-certificates curl wget perl pkg-config \
    libboost-system-dev libboost-filesystem-dev libboost-program-options-dev \
    libboost-thread-dev libboost-chrono-dev zlib1g-dev \
    qtbase5-dev qttools5-dev-tools libqrencode-dev \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /deps

# 1. Compile OpenSSL 1.0.2u (matches legacy EC_KEY / BIGNUM ABI on both amd64 & Pi arm64)
RUN curl -fsSL "https://www.openssl.org/source/old/1.0.2/openssl-${OPENSSL_VER}.tar.gz" -o openssl.tar.gz \
    && tar -xzf openssl.tar.gz \
    && cd "openssl-${OPENSSL_VER}" \
    && ./config --prefix=/deps/openssl --openssldir=/deps/openssl no-shared no-ssl2 no-ssl3 -fPIC \
    && make -j"$(nproc)" \
    && make install_sw \
    && cd /deps && rm -rf openssl.tar.gz "openssl-${OPENSSL_VER}"

# 2. Compile Berkeley DB 4.8.30.NC (ensures portable wallet.dat compatibility across OSes)
RUN curl -fsSL "https://download.oracle.com/berkeley-db/db-${BDB_VER}.tar.gz" -o db.tar.gz \
    && tar -xzf db.tar.gz \
    && cd "db-${BDB_VER}/build_unix" \
    && sed -i 's/__atomic_compare_exchange/__atomic_compare_exchange_db/g' ../dbinc/atomic.h \
    && ../dist/configure --enable-cxx --disable-shared --with-pic --prefix=/deps/bdb48 \
    && make -j"$(nproc)" \
    && make install \
    && cd /deps && rm -rf db.tar.gz "db-${BDB_VER}"

# 3. Build Original BitconnectCoin (BCC: bitconnectd + bitconnect-qt)
COPY src/bitconnectcoin-master /src/bcc
WORKDIR /src/bcc/src
RUN chmod +x leveldb/build_detect_platform || true \
    && make -f makefile.unix -j"$(nproc)" \
       USE_UPNP=- \
       BDB_INCLUDE_PATH=/deps/bdb48/include \
       BDB_LIB_PATH=/deps/bdb48/lib \
       OPENSSL_INCLUDE_PATH=/deps/openssl/include \
       OPENSSL_LIB_PATH=/deps/openssl/lib \
       CXXFLAGS="-O2 -std=gnu++11 -fpermissive -fPIC" \
    && strip bitconnectd

WORKDIR /src/bcc
RUN qmake bitconnect-qt.pro \
       "USE_UPNP=-" \
       "BOOST_LIB_SUFFIX=" \
       "BDB_LIB_SUFFIX=" \
       "BOOST_INCLUDE_PATH=/usr/include" \
       "BOOST_LIB_PATH=/usr/lib" \
       "BDB_INCLUDE_PATH=/deps/bdb48/include" \
       "BDB_LIB_PATH=/deps/bdb48/lib" \
       "OPENSSL_INCLUDE_PATH=/deps/openssl/include" \
       "OPENSSL_LIB_PATH=/deps/openssl/lib" \
       "QMAKE_CXXFLAGS+=-std=gnu++11 -fpermissive" \
    && make -j"$(nproc)" \
    && strip bitconnect-qt

# 4. Build BitconnectX (BCCX: bitconnectxd + bitconnectx-qt)
COPY src/bitconnectx-master /src/bccx
WORKDIR /src/bccx/src
RUN chmod +x leveldb/build_detect_platform || true \
    && make -f makefile.unix -j"$(nproc)" \
       USE_UPNP=- \
       BDB_INCLUDE_PATH=/deps/bdb48/include \
       BDB_LIB_PATH=/deps/bdb48/lib \
       OPENSSL_INCLUDE_PATH=/deps/openssl/include \
       OPENSSL_LIB_PATH=/deps/openssl/lib \
       CXXFLAGS="-O2 -std=gnu++11 -fpermissive -fPIC" \
    && strip bitconnectxd

WORKDIR /src/bccx
RUN qmake bitconnectx-qt.pro \
       "USE_UPNP=-" \
       "BOOST_LIB_SUFFIX=" \
       "BDB_LIB_SUFFIX=" \
       "BOOST_INCLUDE_PATH=/usr/include" \
       "BOOST_LIB_PATH=/usr/lib" \
       "BDB_INCLUDE_PATH=/deps/bdb48/include" \
       "BDB_LIB_PATH=/deps/bdb48/lib" \
       "OPENSSL_INCLUDE_PATH=/deps/openssl/include" \
       "OPENSSL_LIB_PATH=/deps/openssl/lib" \
       "QMAKE_CXXFLAGS+=-std=gnu++11 -fpermissive" \
    && make -j"$(nproc)" \
    && strip bitconnectx-qt

# 5. Lean Runtime Image (Headless Daemons + Qt5 GUI + Xvfb/noVNC for Raspberry Pi & Desktop)
FROM debian:bookworm-slim AS runtime

ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates curl unzip tor gosu \
    libboost-system1.74.0 libboost-filesystem1.74.0 libboost-program-options1.74.0 \
    libboost-thread1.74.0 libboost-chrono1.74.0 libqrencode4 \
    libqt5widgets5 libqt5gui5 libqt5core5a libqt5network5 libqt5dbus5 \
    xvfb x11vnc novnc websockify openbox xterm dbus-x11 fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*

COPY --from=builder /src/bcc/src/bitconnectd /usr/local/bin/bitconnectd
COPY --from=builder /src/bcc/bitconnect-qt /usr/local/bin/bitconnect-qt
COPY --from=builder /src/bccx/src/bitconnectxd /usr/local/bin/bitconnectxd
COPY --from=builder /src/bccx/bitconnectx-qt /usr/local/bin/bitconnectx-qt
COPY entrypoint.sh /usr/local/bin/entrypoint.sh
RUN chmod +x /usr/local/bin/entrypoint.sh

EXPOSE 9239 33089 6080

ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]

FROM scratch AS export-binaries
COPY --from=builder /src/bcc/src/bitconnectd /bitconnectd
COPY --from=builder /src/bcc/bitconnect-qt /bitconnect-qt
COPY --from=builder /src/bccx/src/bitconnectxd /bitconnectxd
COPY --from=builder /src/bccx/bitconnectx-qt /bitconnectx-qt