"""Read-only AZP lister/extractor, reduced from sbobovyc/GameTools 762_HighCalibre/azp.py (GPL v3, (C) 2017 Stanislav Bobovych).
usage: python -I azp_read.py <file.azp> list|extract <outdir>
"""
import struct, zlib, os, sys

KEY = 0xF69DA025

def cipher(data, key):
    out = bytearray(len(data)); eax = 0; edx = key & 0xFFFF; eax = (key >> 16) & 0xFFFF
    for i in range(len(data)):
        t = eax * edx; eax = t & 0xFFFF; edx = (t >> 16) & 0xFFFF
        eax -= 1; eax ^= edx
        edx = 0xFF & eax
        eax = (eax & 0xFF00) | data[i]
        edx ^= eax
        out[i] = edx & 0xFF
    eax = (eax << 16) | edx
    return out, eax

def toc(f):
    sig, ver = struct.unpack('3sb', f.read(4))
    assert sig == b'AZP', sig
    f.read(8)
    n, = struct.unpack('I', f.read(4))
    key, ents = KEY, []
    def rd(k, size):
        d, k2 = cipher(f.read(size), k); return d, k2
    for _ in range(n):
        d, key = rd(key, 4); ln, = struct.unpack('I', d)
        d, key = rd(key, ln); name = d.decode('latin-1')
        d, key = rd(key, 4); off, = struct.unpack('I', d)
        d, key = rd(key, 4); csz, = struct.unpack('I', d)
        d, key = rd(key, 4); usz, = struct.unpack('I', d)
        ents.append((name, off, csz, usz))
    return ents

if __name__ == '__main__':
    path, mode = sys.argv[1], sys.argv[2]
    with open(path, 'rb') as f:
        ents = toc(f)
        if mode == 'list':
            for name, off, csz, usz in ents: print('%10d %10d  %s' % (usz, csz, name))
            print(len(ents), 'files')
        else:
            out = sys.argv[3]
            for name, off, csz, usz in ents:
                f.seek(off); data = zlib.decompress(f.read(csz))
                dest = os.path.join(out, name)
                os.makedirs(os.path.dirname(dest), exist_ok=True)
                open(dest, 'wb').write(data)
            print('extracted', len(ents), 'files to', out)
