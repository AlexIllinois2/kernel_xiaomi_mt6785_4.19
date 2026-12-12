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
# Deterministic kernel release string ("4.19.325-cip137-st21-PoWeR").
# When LOCALVERSION is unset, scripts/setlocalversion appends "+" unless HEAD
# sits on a clean *annotated* tag. That "+" changes UTS_RELEASE / vermagic,
# so vendor modules built for "...PoWeR" fail to load and the device
# bootloops. Setting LOCALVERSION (even empty) skips the git check entirely.
LOCALVERSION=""
export LOCALVERSION

cd "$REPO_ROOT"

echo "==> Toolchain"
aarch64-linux-gnu-gcc --version | head -1

echo "==> Config: ci/begonia_ksu_base.config (proven on-device build config) + olddefconfig"
mkdir -p "$OUT"
cp ci/begonia_ksu_base.config "$OUT/.config"
make O="$OUT" ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- olddefconfig

echo "==> Sanity: platform / KSU config"
if ! grep -q '^CONFIG_MTK_PLATFORM="mt6785"' "$OUT/.config" || \
   ! grep -q '^CONFIG_MACH_MT6785=y' "$OUT/.config" || \
   ! grep -q '^CONFIG_KSU=y' "$OUT/.config" || \
   ! grep -q '^CONFIG_KSU_MANUAL_HOOK=y' "$OUT/.config"; then
    echo "ERROR: platform/KSU config not applied correctly:" >&2
    grep -E "CONFIG_MTK_PLATFORM|CONFIG_MACH_MT67|CONFIG_KSU" "$OUT/.config" >&2
    exit 1
fi

grep -E "^CONFIG_KSU" "$OUT/.config" || true

echo "==> Sanity: kernel release string must match the proven on-device build"
REL="$(make O="$OUT" ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- -s kernelrelease)"
echo "kernel release: $REL"
EXPECTED_REL="4.19.325-cip137-st21-PoWeR"
if [ "$REL" != "$EXPECTED_REL" ]; then
    echo "ERROR: kernel release '$REL' != expected '$EXPECTED_REL'" >&2
    echo "       (a mismatched vermagic makes vendor modules fail to load -> bootloop)" >&2
    exit 1
fi

echo "==> Building Image.gz-dtb"
make O="$OUT" ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- -j"$(nproc)" Image.gz-dtb

echo "==> Packing boot image"
python3 ci/pack_boot.py \
    "$OUT/arch/arm64/boot/Image.gz-dtb" \
    "$REPO_ROOT/ci/stock_ramdisk.gz" \
    "$REPO_ROOT/boot-ksu-next.img"

echo "==> Done: $REPO_ROOT/boot-ksu-next.img"
