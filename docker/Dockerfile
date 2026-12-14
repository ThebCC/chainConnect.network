# syntax=docker/dockerfile:1
# chainConnect.network - Multi-Architecture Build (linux/amd64 & Raspberry Pi linux/arm64)
# Uses native gcc-aarch64-linux-gnu cross-compilation for arm64 (10x faster, zero QEMU segfaults)
# Zero consensus changes. Zero hard forks.

FROM debian:bookworm-slim AS builder

ENV DEBIAN_FRONTEND=noninteractive
ARG BUILD_ARCH=amd64
ARG OPENSSL_VER=1.0.2u
ARG BDB_VER=4.8.30.NC

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential ca-certificates curl wget perl pkg-config \
    libboost-system-dev libboost-filesystem-dev libboost-program-options-dev \
    libboost-thread-dev libboost-chrono-dev zlib1g-dev \
    qtbase5-dev qttools5-dev-tools libqrencode-dev \
    && if [ "$BUILD_ARCH" = "arm64" ]; then \
         dpkg --add-architecture arm64 && apt-get update && \
         apt-get install -y --no-install-recommends \
           crossbuild-essential-arm64 \
           libboost-system-dev:arm64 libboost-filesystem-dev:arm64 \
           libboost-program-options-dev:arm64 libboost-thread-dev:arm64 \
           libboost-chrono-dev:arm64 zlib1g-dev:arm64 \
           qtbase5-dev:arm64 libqrencode-dev:arm64; \
       fi \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /deps

# 1. Compile OpenSSL 1.0.2u (-j1 avoids OpenSSL 1.0.2 parallel Makefile race)
RUN curl -fsSL "https://www.openssl.org/source/old/1.0.2/openssl-${OPENSSL_VER}.tar.gz" -o openssl.tar.gz \
    && tar -xzf openssl.tar.gz \
    && cd "openssl-${OPENSSL_VER}" && unset TARGETARCH \
    && if [ "$BUILD_ARCH" = "arm64" ]; then \
         ./Configure linux-aarch64 --cross-compile-prefix=aarch64-linux-gnu- \
           --prefix=/deps/openssl --openssldir=/deps/openssl no-shared no-ssl2 no-ssl3 -fPIC; \
       else \
         ./config --prefix=/deps/openssl --openssldir=/deps/openssl no-shared no-ssl2 no-ssl3 -fPIC; \
       fi \
    && make -j1 \
    && make install_sw \
    && cd /deps && rm -rf openssl.tar.gz "openssl-${OPENSSL_VER}"

# 2. Compile Berkeley DB 4.8.30.NC
RUN curl -fsSL "https://download.oracle.com/berkeley-db/db-${BDB_VER}.tar.gz" -o db.tar.gz \
    && tar -xzf db.tar.gz \
    && cd "db-${BDB_VER}/build_unix" \
    && sed -i 's/__atomic_compare_exchange/__atomic_compare_exchange_db/g' ../dbinc/atomic.h \
    && if [ "$BUILD_ARCH" = "arm64" ]; then \
         curl -fsSL "https://git.savannah.gnu.org/cgit/config.git/plain/config.guess" -o ../dist/config.guess && curl -fsSL "https://git.savannah.gnu.org/cgit/config.git/plain/config.sub" -o ../dist/config.sub && ../dist/configure --build=x86_64-linux-gnu --host=aarch64-linux-gnu --enable-cxx --disable-shared --with-pic --prefix=/deps/bdb48; \
       else \
         ../dist/configure --enable-cxx --disable-shared --with-pic --prefix=/deps/bdb48; \
       fi \
    && make -j"$(nproc)" \
    && make install \
    && cd /deps && rm -rf db.tar.gz "db-${BDB_VER}"

# 3. Build Original BitconnectCoin (BCC: bitconnectd + bitconnect-qt)
COPY src/bitconnectcoin-master /src/bcc
WORKDIR /src/bcc/src
RUN mkdir -p obj obj/zerocoin && chmod +x leveldb/build_detect_platform || true \
    && if [ "$BUILD_ARCH" = "arm64" ]; then \
         export CC=aarch64-linux-gnu-gcc CXX=aarch64-linux-gnu-g++ AR=aarch64-linux-gnu-ar RANLIB=aarch64-linux-gnu-ranlib STRIP=aarch64-linux-gnu-strip; \
         INC_EXTRA="-I/usr/include/aarch64-linux-gnu"; \
         LIB_EXTRA="-L/usr/lib/aarch64-linux-gnu"; \
       else \
         export STRIP=strip; INC_EXTRA=""; LIB_EXTRA=""; \
       fi \
    && make -f makefile.unix -j"$(nproc)" \
       USE_UPNP=- \
       BDB_INCLUDE_PATH=/deps/bdb48/include \
       BDB_LIB_PATH=/deps/bdb48/lib \
       OPENSSL_INCLUDE_PATH=/deps/openssl/include \
       OPENSSL_LIB_PATH=/deps/openssl/lib \
       CXXFLAGS="-O2 -std=gnu++11 -fpermissive -fPIC ${INC_EXTRA}" \
       LDFLAGS="${LIB_EXTRA}" \
    && ${STRIP} bitconnectd

WORKDIR /src/bcc
RUN if [ "$BUILD_ARCH" = "arm64" ]; then \
      QMAKE_BIN=/usr/lib/aarch64-linux-gnu/qt5/bin/qmake; \
      STRIP_BIN=aarch64-linux-gnu-strip; \
      LIB_DIR=/usr/lib/aarch64-linux-gnu; \
    else \
      QMAKE_BIN=qmake; STRIP_BIN=strip; LIB_DIR=/usr/lib; \
    fi \
    && ${QMAKE_BIN} bitconnect-qt.pro \
       "USE_UPNP=-" "BOOST_LIB_SUFFIX=" "BDB_LIB_SUFFIX=" \
       "BOOST_INCLUDE_PATH=/usr/include" "BOOST_LIB_PATH=${LIB_DIR}" \
       "BDB_INCLUDE_PATH=/deps/bdb48/include" "BDB_LIB_PATH=/deps/bdb48/lib" \
       "OPENSSL_INCLUDE_PATH=/deps/openssl/include" "OPENSSL_LIB_PATH=/deps/openssl/lib" \
       "QMAKE_CXXFLAGS+=-std=gnu++11 -fpermissive" \
    && make -j"$(nproc)" \
    && ${STRIP_BIN} bitconnect-qt

# 4. Build BitconnectX (BCCX: bitconnectxd + bitconnectx-qt)
COPY src/bitconnectx-master /src/bccx
WORKDIR /src/bccx/src
RUN mkdir -p obj obj/zerocoin && chmod +x leveldb/build_detect_platform || true \
    && if [ "$BUILD_ARCH" = "arm64" ]; then \
         export CC=aarch64-linux-gnu-gcc CXX=aarch64-linux-gnu-g++ AR=aarch64-linux-gnu-ar RANLIB=aarch64-linux-gnu-ranlib STRIP=aarch64-linux-gnu-strip; \
         INC_EXTRA="-I/usr/include/aarch64-linux-gnu"; \
         LIB_EXTRA="-L/usr/lib/aarch64-linux-gnu"; \
       else \
         export STRIP=strip; INC_EXTRA=""; LIB_EXTRA=""; \
       fi \
    && make -f makefile.unix -j"$(nproc)" \
       USE_UPNP=- \
       BDB_INCLUDE_PATH=/deps/bdb48/include \
       BDB_LIB_PATH=/deps/bdb48/lib \
       OPENSSL_INCLUDE_PATH=/deps/openssl/include \
       OPENSSL_LIB_PATH=/deps/openssl/lib \
       CXXFLAGS="-O2 -std=gnu++11 -fpermissive -fPIC ${INC_EXTRA}" \
       LDFLAGS="${LIB_EXTRA}" \
    && ${STRIP} bitconnectxd

WORKDIR /src/bccx
RUN if [ "$BUILD_ARCH" = "arm64" ]; then \
      QMAKE_BIN=/usr/lib/aarch64-linux-gnu/qt5/bin/qmake; \
      STRIP_BIN=aarch64-linux-gnu-strip; \
      LIB_DIR=/usr/lib/aarch64-linux-gnu; \
    else \
      QMAKE_BIN=qmake; STRIP_BIN=strip; LIB_DIR=/usr/lib; \
    fi \
    && ${QMAKE_BIN} bitconnectx-qt.pro \
       "USE_UPNP=-" "BOOST_LIB_SUFFIX=" "BDB_LIB_SUFFIX=" \
       "BOOST_INCLUDE_PATH=/usr/include" "BOOST_LIB_PATH=${LIB_DIR}" \
       "BDB_INCLUDE_PATH=/deps/bdb48/include" "BDB_LIB_PATH=/deps/bdb48/lib" \
       "OPENSSL_INCLUDE_PATH=/deps/openssl/include" "OPENSSL_LIB_PATH=/deps/openssl/lib" \
       "QMAKE_CXXFLAGS+=-std=gnu++11 -fpermissive" \
    && make -j"$(nproc)" \
    && ${STRIP_BIN} bitconnectx-qt

FROM scratch AS export-binaries
COPY --from=builder /src/bcc/src/bitconnectd /bitconnectd
COPY --from=builder /src/bcc/bitconnect-qt /bitconnect-qt
COPY --from=builder /src/bccx/src/bitconnectxd /bitconnectxd
COPY --from=builder /src/bccx/bitconnectx-qt /bitconnectx-qt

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