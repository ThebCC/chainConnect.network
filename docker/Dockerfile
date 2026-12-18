# syntax=docker/dockerfile:1
# chainConnect.network - Multi-Architecture Build (linux/amd64 & Raspberry Pi linux/arm64)
# Native gcc-aarch64-linux-gnu cross-compilation for arm64 (fast, zero QEMU segfaults)
# Zero consensus changes. Zero hard forks. Zero RPC required.

FROM debian:bookworm-slim AS builder

ENV DEBIAN_FRONTEND=noninteractive
ARG BUILD_ARCH=amd64
ARG OPENSSL_VER=1.0.2u
ARG BDB_VER=4.8.30.NC

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential ca-certificates python3 autotools-dev curl wget perl pkg-config \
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
         curl -fsSL "https://git.savannah.gnu.org/cgit/config.git/plain/config.guess" -o ../dist/config.guess \
         && curl -fsSL "https://git.savannah.gnu.org/cgit/config.git/plain/config.sub" -o ../dist/config.sub \
         && ../dist/configure --build=x86_64-linux-gnu --host=aarch64-linux-gnu --enable-cxx --disable-shared --with-pic --prefix=/deps/bdb48; \
       else \
         ../dist/configure --enable-cxx --disable-shared --with-pic --prefix=/deps/bdb48; \
       fi \
    && make -j"$(nproc)" \
    && make install \
    && cd /deps && rm -rf db.tar.gz "db-${BDB_VER}"

# 3. Build Original BitconnectCoin (BCC: bitconnectd + bitconnect-qt)
COPY src/bitconnectcoin-master /src/bcc
WORKDIR /src/bcc/src
RUN rm -rf obj obj/zerocoin leveldb/*.a leveldb/db/*.o leveldb/util/*.o leveldb/table/*.o leveldb/helpers/memenv/*.o \
    && mkdir -p obj obj/zerocoin \
    && sed -i 's/\r$//' ../share/genbuild.sh leveldb/build_detect_platform || true \
    && chmod +x ../share/genbuild.sh leveldb/build_detect_platform || true \
    && if [ "$BUILD_ARCH" = "arm64" ]; then \
         CC_BIN=aarch64-linux-gnu-gcc; CXX_BIN=aarch64-linux-gnu-g++; AR_BIN=aarch64-linux-gnu-ar; RANLIB_BIN=aarch64-linux-gnu-ranlib; STRIP_BIN=aarch64-linux-gnu-strip; \
         INC_EXTRA="-I/usr/include/aarch64-linux-gnu"; \
         LIB_EXTRA="-L/usr/lib/aarch64-linux-gnu"; \
       else \
         CC_BIN=gcc; CXX_BIN=g++; AR_BIN=ar; RANLIB_BIN=ranlib; STRIP_BIN=strip; \
         INC_EXTRA=""; LIB_EXTRA=""; \
       fi \
        && sed -i 's|#elif defined(ARCH_CPU_PPC_FAMILY)|#elif defined(__aarch64__) \&\& defined(__GNUC__)\ninline void MemoryBarrier() { __sync_synchronize(); }\n#define LEVELDB_HAVE_MEMORY_BARRIER\n#elif defined(ARCH_CPU_PPC_FAMILY)|' leveldb/port/atomic_pointer.h \
    && make -C leveldb libleveldb.a libmemenv.a -j"$(nproc)" \
       TARGET_OS=Linux CC="${CC_BIN}" CXX="${CXX_BIN}" AR="${AR_BIN}" RANLIB="${RANLIB_BIN}" \
       OPT="-O2 -fPIC -DLEVELDB_PLATFORM_POSIX" \
        && python3 -c 'import pathlib; p=pathlib.Path("bitcoinrpc.cpp"); s=p.read_text(errors="ignore"); s=s.replace("ssl::context context(io_service, ssl::context::sslv23);", "ssl::context context(ssl::context::sslv23);").replace("context.impl()", "context.native_handle()").replace("acceptor->get_io_service()", "static_cast<boost::asio::io_context&>(acceptor->get_executor().context())").replace("stream.get_io_service()", "static_cast<boost::asio::io_context&>(stream.get_executor().context())"); p.write_text(s)' \
    && make -f makefile.unix -j"$(nproc)" \
       CC="${CC_BIN}" CXX="${CXX_BIN}" LINK="${CXX_BIN}" AR="${AR_BIN}" RANLIB="${RANLIB_BIN}" \
       USE_UPNP=- \
       BDB_INCLUDE_PATH=/deps/bdb48/include \
       BDB_LIB_PATH=/deps/bdb48/lib \
       OPENSSL_INCLUDE_PATH=/deps/openssl/include \
       OPENSSL_LIB_PATH=/deps/openssl/lib \
       CXXFLAGS="-O2 -std=gnu++11 -fpermissive -fPIC ${INC_EXTRA}" \
       LDFLAGS="${LIB_EXTRA} -lboost_chrono" \
    && ${STRIP_BIN} bitconnectd

WORKDIR /src/bcc
RUN if [ "$BUILD_ARCH" = "arm64" ]; then \
      QMAKE_BIN=/usr/lib/aarch64-linux-gnu/qt5/bin/qmake; \
      CC_BIN=aarch64-linux-gnu-gcc; CXX_BIN=aarch64-linux-gnu-g++; AR_BIN=aarch64-linux-gnu-ar; RANLIB_BIN=aarch64-linux-gnu-ranlib; STRIP_BIN=aarch64-linux-gnu-strip; \
      LIB_DIR=/usr/lib/aarch64-linux-gnu; \
    else \
      QMAKE_BIN=qmake; CC_BIN=gcc; CXX_BIN=g++; AR_BIN=ar; RANLIB_BIN=ranlib; STRIP_BIN=strip; LIB_DIR=/usr/lib; \
    fi \
    && sed -i "s/genleveldb\.depends = FORCE/genleveldb.depends =/" bitconnect-qt.pro && ${QMAKE_BIN} bitconnect-qt.pro \
       "QMAKE_CC=${CC_BIN}" "QMAKE_CXX=${CXX_BIN}" "QMAKE_LINK=${CXX_BIN}" \
       "QMAKE_AR=${AR_BIN} cqs" "QMAKE_RANLIB=${RANLIB_BIN}" \
       "USE_UPNP=-" "BOOST_LIB_SUFFIX=" "BDB_LIB_SUFFIX=" \
       "BOOST_INCLUDE_PATH=/usr/include" "BOOST_LIB_PATH=${LIB_DIR}" \
       "BDB_INCLUDE_PATH=/deps/bdb48/include" "BDB_LIB_PATH=/deps/bdb48/lib" \
       "OPENSSL_INCLUDE_PATH=/deps/openssl/include" "OPENSSL_LIB_PATH=/deps/openssl/lib" \
       "INCLUDEPATH+=/deps/openssl/include /deps/bdb48/include /usr/include/aarch64-linux-gnu" "QMAKE_CXXFLAGS+=-std=gnu++11 -fpermissive -DBOOST_BIND_GLOBAL_PLACEHOLDERS" "LIBS+=-L/deps/openssl/lib -L/deps/bdb48/lib -lboost_chrono" \
    && make -j"$(nproc)" \
    && ${STRIP_BIN} bitconnect-qt

# 4. Build BitconnectX (BCCX: bitconnectxd + bitconnectx-qt)
COPY src/bitconnectx-master /src/bccx
WORKDIR /src/bccx/src
RUN rm -rf obj obj/zerocoin leveldb/*.a leveldb/db/*.o leveldb/util/*.o leveldb/table/*.o leveldb/helpers/memenv/*.o \
    && mkdir -p obj obj/zerocoin \
    && sed -i 's/\r$//' ../share/genbuild.sh leveldb/build_detect_platform || true \
    && chmod +x ../share/genbuild.sh leveldb/build_detect_platform || true \
    && if [ "$BUILD_ARCH" = "arm64" ]; then \
         CC_BIN=aarch64-linux-gnu-gcc; CXX_BIN=aarch64-linux-gnu-g++; AR_BIN=aarch64-linux-gnu-ar; RANLIB_BIN=aarch64-linux-gnu-ranlib; STRIP_BIN=aarch64-linux-gnu-strip; \
         INC_EXTRA="-I/usr/include/aarch64-linux-gnu"; \
         LIB_EXTRA="-L/usr/lib/aarch64-linux-gnu"; \
       else \
         CC_BIN=gcc; CXX_BIN=g++; AR_BIN=ar; RANLIB_BIN=ranlib; STRIP_BIN=strip; \
         INC_EXTRA=""; LIB_EXTRA=""; \
       fi \
        && sed -i 's|#elif defined(ARCH_CPU_PPC_FAMILY)|#elif defined(__aarch64__) \&\& defined(__GNUC__)\ninline void MemoryBarrier() { __sync_synchronize(); }\n#define LEVELDB_HAVE_MEMORY_BARRIER\n#elif defined(ARCH_CPU_PPC_FAMILY)|' leveldb/port/atomic_pointer.h \
    && make -C leveldb libleveldb.a libmemenv.a -j"$(nproc)" \
       TARGET_OS=Linux CC="${CC_BIN}" CXX="${CXX_BIN}" AR="${AR_BIN}" RANLIB="${RANLIB_BIN}" \
       OPT="-O2 -fPIC -DLEVELDB_PLATFORM_POSIX" \
        && python3 -c 'import pathlib; p=pathlib.Path("bitcoinrpc.cpp"); s=p.read_text(errors="ignore"); s=s.replace("ssl::context context(io_service, ssl::context::sslv23);", "ssl::context context(ssl::context::sslv23);").replace("context.impl()", "context.native_handle()").replace("acceptor->get_io_service()", "static_cast<boost::asio::io_context&>(acceptor->get_executor().context())").replace("stream.get_io_service()", "static_cast<boost::asio::io_context&>(stream.get_executor().context())"); p.write_text(s)' \
    && make -f makefile.unix -j"$(nproc)" \
       CC="${CC_BIN}" CXX="${CXX_BIN}" LINK="${CXX_BIN}" AR="${AR_BIN}" RANLIB="${RANLIB_BIN}" \
       USE_UPNP=- \
       BDB_INCLUDE_PATH=/deps/bdb48/include \
       BDB_LIB_PATH=/deps/bdb48/lib \
       OPENSSL_INCLUDE_PATH=/deps/openssl/include \
       OPENSSL_LIB_PATH=/deps/openssl/lib \
       CXXFLAGS="-O2 -std=gnu++11 -fpermissive -fPIC ${INC_EXTRA}" \
       LDFLAGS="${LIB_EXTRA} -lboost_chrono" \
    && ${STRIP_BIN} bitconnectxd

WORKDIR /src/bccx
RUN if [ "$BUILD_ARCH" = "arm64" ]; then \
      QMAKE_BIN=/usr/lib/aarch64-linux-gnu/qt5/bin/qmake; \
      CC_BIN=aarch64-linux-gnu-gcc; CXX_BIN=aarch64-linux-gnu-g++; AR_BIN=aarch64-linux-gnu-ar; RANLIB_BIN=aarch64-linux-gnu-ranlib; STRIP_BIN=aarch64-linux-gnu-strip; \
      LIB_DIR=/usr/lib/aarch64-linux-gnu; \
    else \
      QMAKE_BIN=qmake; CC_BIN=gcc; CXX_BIN=g++; AR_BIN=ar; RANLIB_BIN=ranlib; STRIP_BIN=strip; LIB_DIR=/usr/lib; \
    fi \
    && sed -i "s/genleveldb\.depends = FORCE/genleveldb.depends =/" bitconnectx-qt.pro && ${QMAKE_BIN} bitconnectx-qt.pro \
       "QMAKE_CC=${CC_BIN}" "QMAKE_CXX=${CXX_BIN}" "QMAKE_LINK=${CXX_BIN}" \
       "QMAKE_AR=${AR_BIN} cqs" "QMAKE_RANLIB=${RANLIB_BIN}" \
       "USE_UPNP=-" "BOOST_LIB_SUFFIX=" "BDB_LIB_SUFFIX=" \
       "BOOST_INCLUDE_PATH=/usr/include" "BOOST_LIB_PATH=${LIB_DIR}" \
       "BDB_INCLUDE_PATH=/deps/bdb48/include" "BDB_LIB_PATH=/deps/bdb48/lib" \
       "OPENSSL_INCLUDE_PATH=/deps/openssl/include" "OPENSSL_LIB_PATH=/deps/openssl/lib" \
       "INCLUDEPATH+=/deps/openssl/include /deps/bdb48/include /usr/include/aarch64-linux-gnu" "QMAKE_CXXFLAGS+=-std=gnu++11 -fpermissive -DBOOST_BIND_GLOBAL_PLACEHOLDERS" "LIBS+=-L/deps/openssl/lib -L/deps/bdb48/lib -lboost_chrono" \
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
RUN sed -i 's/\r$//' /usr/local/bin/entrypoint.sh && chmod +x /usr/local/bin/entrypoint.sh

EXPOSE 9239 33089 6080
ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]