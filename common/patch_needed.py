#!/usr/bin/env python3
"""Repoint DT_NEEDED entries of the donor Mali libraries without changing the file layout.

The name string of each dropped DT_NEEDED entry is overwritten in place in .dynstr with
"libmali_vendor.so" (shorter, NUL-padded). A library listed twice is loaded once, so two
dropped entries both becoming libmali_vendor.so is harmless. Refuses when another .dynstr
reference (symbol, version, dynamic entry) points into a string it would overwrite.

  patch_needed.py IN OUT OLD[,OLD...]
"""
import struct, sys

NEW = b'libmali_vendor.so'


def parse(d):
    assert d[:4] == b'\x7fELF' and d[5] == 1, 'not a little-endian ELF'
    b64 = d[4] == 2
    if b64:
        shoff, = struct.unpack_from('<Q', d, 0x28)
        shentsize, shnum, shstrndx = struct.unpack_from('<HHH', d, 0x3a)
        sh = [struct.unpack_from('<IIQQQQIIQQ', d, shoff + i * shentsize) for i in range(shnum)]
        secs = [dict(name=s[0], type=s[1], off=s[4], size=s[5], link=s[6], entsize=s[9]) for s in sh]
    else:
        shoff, = struct.unpack_from('<I', d, 0x20)
        shentsize, shnum, shstrndx = struct.unpack_from('<HHH', d, 0x2e)
        sh = [struct.unpack_from('<IIIIIIIIII', d, shoff + i * shentsize) for i in range(shnum)]
        secs = [dict(name=s[0], type=s[1], off=s[4], size=s[5], link=s[6], entsize=s[9]) for s in sh]
    shstr = secs[shstrndx]
    for s in secs:
        o = shstr['off'] + s['name']
        s['sname'] = d[o:d.index(b'\0', o)].decode()
    return b64, {s['sname']: s for s in secs}


def dynstr_refs(d, b64, S):
    """Every .dynstr offset referenced by .dynamic, .dynsym, .gnu.version_r/_d."""
    refs = []
    dyn = S['.dynamic']
    fmt, n = ('<qQ', 16) if b64 else ('<iI', 8)
    needed = []
    for i in range(dyn['size'] // n):
        tag, val = struct.unpack_from(fmt, d, dyn['off'] + i * n)
        if tag == 0:
            break
        if tag in (1, 14, 15, 29):          # NEEDED, SONAME, RPATH, RUNPATH
            refs.append(val)
            if tag == 1:
                needed.append(val)
    sym = S['.dynsym']
    es = 24 if b64 else 16
    for i in range(sym['size'] // es):
        refs.append(struct.unpack_from('<I', d, sym['off'] + i * es)[0])
    if '.gnu.version_r' in S:
        o = S['.gnu.version_r']['off']
        while True:
            _, cnt, file_, aux, nxt = struct.unpack_from('<HHIII', d, o)
            refs.append(file_)
            a = o + aux
            for _ in range(cnt):
                _, _, _, name, anext = struct.unpack_from('<IHHII', d, a)
                refs.append(name)
                a += anext
            if not nxt:
                break
            o += nxt
    if '.gnu.version_d' in S:
        o = S['.gnu.version_d']['off']
        while True:
            _, _, _, cnt, _, aux, nxt = struct.unpack_from('<HHHHIII', d, o)
            a = o + aux
            for _ in range(cnt):
                name, anext = struct.unpack_from('<II', d, a)
                refs.append(name)
                a += anext
            if not nxt:
                break
            o += nxt
    return refs, needed


def main():
    src, dst, olds = sys.argv[1], sys.argv[2], sys.argv[3].split(',')
    d = bytearray(open(src, 'rb').read())
    b64, S = parse(d)
    ds = S['.dynstr']
    refs, needed = dynstr_refs(d, b64, S)

    def at(off):
        o = ds['off'] + off
        return bytes(d[o:d.index(b'\0', o)])

    names = {at(v).decode(): v for v in needed}
    for old in olds:
        assert old in names, f'{old} is not a DT_NEEDED of {src}: {sorted(names)}'
        off = names[old]
        ln = len(old)
        assert len(NEW) <= ln
        inside = [r for r in refs if off < r <= off + ln]
        assert not inside, f'{old}: other .dynstr references point into it: {inside}'
        o = ds['off'] + off
        d[o:o + ln] = NEW.ljust(ln, b'\0')
    open(dst, 'wb').write(d)
    _, S2 = parse(d)
    _, needed2 = dynstr_refs(d, b64, S2)
    print(f'{dst}: NEEDED', [at(v).decode() for v in needed2])


if __name__ == '__main__':
    main()
