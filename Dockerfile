# Build environment: MIPS-I cross GCC, host C++ compiler, CMake, Python.
FROM debian:trixie-slim
RUN apt-get update && apt-get install -y --no-install-recommends \
        gcc-mipsel-linux-gnu binutils-mipsel-linux-gnu gcc g++ make cmake python3 \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /work/ps1-mmce-boot
CMD ["sh", "-c", "cmake -S . -B build && cmake --build build && ctest --test-dir build --output-on-failure"]
