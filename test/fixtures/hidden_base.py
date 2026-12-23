#!/usr/bin/env python3
# Copyright 2026 factory authors
# SPDX-License-Identifier: Apache-2.0
"""Writes a pack in which a small file is a change to a huge one that its index leaves out.

usage: hidden_base.py <objects directory> <bytes of the huge one>

Prints the id of the small file, 1000 zero bytes. A few hundred kilobytes stand for the
huge one, which git builds in memory to read the small one.
"""

import hashlib
import struct
import sys
import zlib


def size_of(n):
    """A number as the header of a delta has it."""
    out = b""
    while n > 127:
        out += bytes([n & 127 | 128])
        n >>= 7
    return out + bytes([n])


def header(kind, n):
    first, n = kind << 4 | n & 15, n >> 4
    return bytes([first | 128]) + size_of(n) if n else bytes([first])


def distance(n):
    out = [n & 127]
    while n > 127:
        n = (n >> 7) - 1
        out.insert(0, n & 127 | 128)
    return bytes(out)


objects, huge = sys.argv[1], int(sys.argv[2])
packer = zlib.compressobj(1)
base = [header(3, huge)] + [packer.compress(bytes(min(1 << 20, huge - at))) for at in range(0, huge, 1 << 20)]
base = b"".join(base) + packer.flush()
# Copies the first 1000 bytes.
delta = size_of(huge) + size_of(1000) + bytes([0x80 | 0x10 | 0x20]) + struct.pack("<H", 1000)
small = header(6, len(delta)) + distance(len(base)) + zlib.compress(delta)
# Git compares the two counts.
body = b"PACK" + struct.pack(">II", 2, 1) + base + small
end = hashlib.sha1(body).digest()
name = hashlib.sha1(b"blob 1000\0" + bytes(1000)).digest()
index = b"\377tOc" + struct.pack(">I", 2)
index += b"".join(struct.pack(">I", 1 if n >= name[0] else 0) for n in range(256))
index += name + struct.pack(">I", zlib.crc32(small)) + struct.pack(">I", 12 + len(base)) + end
index += hashlib.sha1(index).digest()
path = f"{objects}/pack/pack-{end.hex()}"
for suffix, content in [(".pack", body + end), (".idx", index)]:
    with open(path + suffix, "wb") as f:
        f.write(content)
print(name.hex())
