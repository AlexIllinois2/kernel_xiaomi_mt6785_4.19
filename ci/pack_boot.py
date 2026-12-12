#!/usr/bin/env python3
"""Pack a kernel Image.gz-dtb + stock ramdisk + stock dtb segment into an MTK boot.img.

Replicates the proven boot.img layout exactly (see 2026-12-11 notes):
  - copies the original 2048-byte header (ci/stock_header.bin), patches
    kernel_size @0x08 / ramdisk_size @0x10 (the v2 dtb segment fields
    @1648/@1652 are kept verbatim from stock)
  - kernel at page 2048, ramdisk page-aligned right after
  - CRITICAL: the stock 163025-byte board dtb segment (declared by the v2
    header) MUST be written page-aligned after the ramdisk. Bootloader
    fetches it via dtb_addr; leaving that region zeroed = bootloop.
  - recomputes the 8 SHA1 id words @0x240 (informational only)
  - zero padded to 64MB

Usage: pack_boot.py <Image.gz-dtb> <ramdisk.gz> <out.img>
"""
import hashlib
import os
import struct
import sys

PAGE = 2048
TOTAL = 67108864  # stock boot.img is exactly 64MB
DTB_MAGIC = b'\xd0\x0d\xfe\xed'


def main():
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    kernel_path, ramdisk_path, out_path = sys.argv[1:4]

    kernel = open(kernel_path, 'rb').read()
    ramdisk = open(ramdisk_path, 'rb').read()
    cidir = os.path.dirname(os.path.abspath(__file__))
    header = bytearray(open(os.path.join(cidir, 'stock_header.bin'), 'rb').read())
    dtb = open(os.path.join(cidir, 'stock_dtb.bin'), 'rb').read()

    dtb_size, = struct.unpack_from('<I', header, 1648)
    if dtb_size != len(dtb) or dtb[:4] != DTB_MAGIC:
        raise SystemExit(f'stock_dtb.bin invalid: size {len(dtb)} != header dtb_size {dtb_size}')

    struct.pack_into('<I', header, 8, len(kernel))
    struct.pack_into('<I', header, 16, len(ramdisk))

    # AOSP mkbootimg cumulative sha1 ids (informational, bootloader does not verify)
    h = hashlib.sha1()
    ids = []
    for part in (kernel, ramdisk, dtb):
        h.update(part)
        ids.append(struct.unpack('<I', h.digest()[:4])[0])
    ids += [0] * (8 - len(ids))
    struct.pack_into('<8I', header, 576, *ids)

    def align(n):
        return (n + PAGE - 1) // PAGE * PAGE

    out = bytearray()
    out += header
    out += kernel
    out += b'\0' * (align(len(kernel)) - len(kernel))
    out += ramdisk
    out += b'\0' * (align(len(ramdisk)) - len(ramdisk))
    out += dtb
    assert len(out) <= TOTAL, f'image too large: {len(out)} > {TOTAL}'
    out += b'\0' * (TOTAL - len(out))

    with open(out_path, 'wb') as f:
        f.write(out)

    # self-check: gzip stream must decompress cleanly and dtb segment must be in place
    import zlib
    dec = zlib.decompressobj(16 + zlib.MAX_WBITS).decompress(bytes(out[PAGE:PAGE + align(len(kernel))]))
    rd_off = align(PAGE + len(kernel))
    dtb_off = align(rd_off + len(ramdisk))
    got = out[dtb_off:dtb_off + dtb_size]
    if got != dtb:
        raise SystemExit('self-check FAILED: dtb segment not written at expected offset')
    print(f'boot image written: {out_path} ({len(out)} bytes)')
    print(f'  kernel: {len(kernel)} bytes (gz-dtb, decompressed {len(dec)})')
    print(f'  ramdisk: {len(ramdisk)} bytes @ {rd_off}')
    print(f'  dtb segment: {dtb_size} bytes @ {dtb_off} (magic ok: {got[:4] == DTB_MAGIC})')


if __name__ == '__main__':
    main()
