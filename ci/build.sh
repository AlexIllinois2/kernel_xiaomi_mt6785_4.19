#!/usr/bin/env bash
# Build begonia kernel with KernelSU-Next (legacy manual hooks) and pack boot.img
#
# Local usage:  bash ci/build.sh [out-dir]
# CI usage:     same; toolchain expected as aarch64-linux-gnu-gcc (13.x)
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUT="${1:-$REPO_ROOT/out}"
KSU_VERSION_OVERRIDE=33355
export KSU_VERSION_OVERRIDE

cd "$REPO_ROOT"

echo "==> Toolchain"
aarch64-linux-gnu-gcc --version | head -1

echo "==> defconfig: k68v1_64_k419 + vendor/begonia.config + KSU fragment"
make O="$OUT" ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- k68v1_64_k419_defconfig
cat arch/arm64/configs/vendor/begonia.config >> "$OUT/.config"
cat >> "$OUT/.config" <<'EOF'
# KernelSU-Next (legacy, manual hooks)
CONFIG_KSU=y
CONFIG_KSU_MANUAL_HOOK=y
# CONFIG_KSU_DEBUG is not set
# CONFIG_KSU_KPROBES_HOOK is not set
EOF
make O="$OUT" ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- olddefconfig

grep -E "^CONFIG_KSU" "$OUT/.config" || true

echo "==> Building Image.gz-dtb"
make O="$OUT" ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- -j"$(nproc)" Image.gz-dtb

echo "==> Packing boot image"
python3 ci/pack_boot.py \
    "$OUT/arch/arm64/boot/Image.gz-dtb" \
    "$REPO_ROOT/ci/stock_ramdisk.gz" \
    "$REPO_ROOT/boot-ksu-next.img"

echo "==> Done: $REPO_ROOT/boot-ksu-next.img"
