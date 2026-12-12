#!/usr/bin/env python3
"""Pack a kernel Image.gz-dtb + stock ramdisk into an MTK boot.img.

Replicates the stock begonia boot.img layout exactly:
  - copies the original 2048-byte header (ci/stock_header.bin)
  - patches kernel_size @0x08 / ramdisk_size @0x10
  - recomputes the 8 SHA1 id words @0x240 (AOSP mkbootimg algorithm)
  - kernel at page 2048, ramdisk right after (page aligned), zero padded to 64MB

Usage: pack_boot.py <Image.gz-dtb> <ramdisk.gz> <out.img>
"""
import hashlib
import os
import struct
import sys

PAGE = 2048
TOTAL = 67108864  # stock boot.img is exactly 64MB

def main():
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    kernel_path, ramdisk_path, out_path = sys.argv[1:4]

    kernel = open(kernel_path, 'rb').read()
    ramdisk = open(ramdisk_path, 'rb').read()
    header_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'stock_header.bin')
    header = bytearray(open(header_path, 'rb').read())

    struct.pack_into('<I', header, 8, len(kernel))
    struct.pack_into('<I', header, 16, len(ramdisk))

    # AOSP mkbootimg id words: sha1s of kernel / kernel+ramdisk / +second / +dtb
    h1 = hashlib.sha1(kernel).digest()[:4]
    h2 = hashlib.sha1(kernel + ramdisk).digest()[:4]
    ids = [h1, h2, h2, h2] + [b'\0' * 4] * 4
    struct.pack_into('<8I', header, 576, *(struct.unpack('<I', i)[0] for i in ids))

    def align(n):
        return (n + PAGE - 1) // PAGE * PAGE

    out = bytearray()
    out += header
    out += kernel
    out += b'\0' * (align(len(kernel)) - len(kernel))
    out += ramdisk
    out += b'\0' * (align(len(ramdisk)) - len(ramdisk))
    assert len(out) <= TOTAL, f'image too large: {len(out)} > {TOTAL}'
    out += b'\0' * (TOTAL - len(out))

    with open(out_path, 'wb') as f:
        f.write(out)

    # self-check: gzip stream must decompress cleanly
    import zlib
    dec = zlib.decompressobj(16 + zlib.MAX_WBITS).decompress(bytes(out[PAGE:PAGE + align(len(kernel))]))
    print(f'boot image written: {out_path} ({len(out)} bytes)')
    print(f'  kernel: {len(kernel)} bytes (gz-dtb, decompressed {len(dec)})')
    print(f'  ramdisk: {len(ramdisk)} bytes')

if __name__ == '__main__':
    main()
