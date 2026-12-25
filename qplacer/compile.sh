#!/bin/bash

set -euo pipefail

DEST_DIR=$(pwd)
BUILD_DIR="../build"
INSTALL_BACKUP="ON"
CLEAN_BUILD=0
EXTRA_CMAKE_ARGS=()

# Auto-detect available CPU cores on Linux and macOS, and cap by available RAM
# (~1.5 GB per parallel PyTorch C++ compilation job to avoid OOM in Docker VMs)
if command -v nproc >/dev/null 2>&1; then
    NUM_CORES=$(nproc)
elif command -v sysctl >/dev/null 2>&1; then
    NUM_CORES=$(sysctl -n hw.ncpu)
else
    NUM_CORES=4
fi

if [ -r /proc/meminfo ]; then
    MEM_KB=$(awk '/MemTotal:/ {print $2}' /proc/meminfo)
    if [ -n "$MEM_KB" ] && [ "$MEM_KB" -gt 0 ]; then
        MAX_BY_MEM=$(( MEM_KB / 1572864 ))
        if [ "$MAX_BY_MEM" -lt 1 ]; then
            MAX_BY_MEM=1
        fi
        if [ "$NUM_CORES" -gt "$MAX_BY_MEM" ]; then
            NUM_CORES="$MAX_BY_MEM"
        fi
    fi
fi

while [ $# -gt 0 ]; do
    case "$1" in
        ON|OFF)
            INSTALL_BACKUP="$1"
            ;;
        --clean)
            CLEAN_BUILD=1
            ;;
        --cpu)
            EXTRA_CMAKE_ARGS+=("-DENABLE_CUDA=OFF")
            ;;
        --cuda)
            EXTRA_CMAKE_ARGS+=("-DENABLE_CUDA=ON")
            ;;
        -j)
            shift
            NUM_CORES="$1"
            ;;
        -j*)
            NUM_CORES="${1#-j}"
            ;;
        *)
            EXTRA_CMAKE_ARGS+=("$1")
            ;;
    esac
    shift
done

if [ "$CLEAN_BUILD" -eq 1 ] && [ -d "$BUILD_DIR" ]; then
    echo "Cleaning existing build directory: $BUILD_DIR"
    rm -rf "$BUILD_DIR"
fi

mkdir -p "$BUILD_DIR"
cd "$BUILD_DIR"

PYTHON_BIN=$(command -v python || command -v python3)
echo "Using Python: ${PYTHON_BIN}"
echo "INSTALL_BACKUP=${INSTALL_BACKUP}"

cmake .. \
    -DCMAKE_INSTALL_PREFIX="${DEST_DIR}/operators" \
    -DINSTALL_BACKUP="${INSTALL_BACKUP}" \
    -DPython_EXECUTABLE="${PYTHON_BIN}" \
    "${EXTRA_CMAKE_ARGS[@]}"

echo "Compiling with ${NUM_CORES} cores..."
make -j"${NUM_CORES}"
make install

cd "${DEST_DIR}"
