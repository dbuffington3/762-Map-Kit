"""Find where things stand inside our building in the running game: every (x, height, z) triple in the game's
memory that lies in the building.  Run it with Earp in one place, move him, run it again: the triples that
follow him are his position.  Only reads.

usage: readpos.py <pid> <name>          saves <name>.txt
       readpos.py diff <before> <after>
"""
import collections, ctypes, ctypes.wintypes as w, re, struct, sys

CX, CZ, GROUND = -100.0, -76.0, -8.2


class MBI(ctypes.Structure):
    _fields_ = [('BaseAddress', ctypes.c_void_p), ('AllocationBase', ctypes.c_void_p), ('AllocationProtect', w.DWORD),
                ('PartitionId', w.WORD), ('RegionSize', ctypes.c_size_t), ('State', w.DWORD), ('Protect', w.DWORD),
                ('Type', w.DWORD)]


def scan(pid):
    k = ctypes.WinDLL('kernel32', use_last_error=True)
    k.OpenProcess.restype = w.HANDLE
    k.VirtualQueryEx.argtypes = [w.HANDLE, ctypes.c_void_p, ctypes.POINTER(MBI), ctypes.c_size_t]
    k.VirtualQueryEx.restype = ctypes.c_size_t
    k.ReadProcessMemory.argtypes = [w.HANDLE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t,
                                    ctypes.POINTER(ctypes.c_size_t)]
    h = k.OpenProcess(0x0410, False, pid)                       # query and read only
    if not h:
        raise OSError('cannot open process %d' % pid)
    at, info, found = 0, MBI(), {}
    pattern = re.compile(rb'[\x00-\xff]{2}[\x02\x03]\xc1')      # a float close to the floor height
    while k.VirtualQueryEx(h, at, ctypes.byref(info), ctypes.sizeof(info)):
        base, size = info.BaseAddress or 0, info.RegionSize
        if info.State == 0x1000 and info.Type == 0x20000 and info.Protect in (0x04, 0x40):   # private, writable
            buf, got = ctypes.create_string_buffer(size), ctypes.c_size_t()
            if k.ReadProcessMemory(h, base, buf, size, ctypes.byref(got)):
                data = buf.raw[:got.value]
                for m in re.finditer(rb'(?=[\x02\x03]\xc1)', data):
                    i = m.start() - 2
                    if i < 4 or i % 4 or i + 8 > len(data):
                        continue
                    x, y, z = struct.unpack_from('<3f', data, i - 4)
                    if abs(y - GROUND) < 0.06 and CX - 6 < x < CX + 6 and CZ - 5 < z < CZ + 5:
                        found[base + i - 4] = (x - CX, z - CZ)
        at = base + size
        if at >= 0x100000000:
            break
    return found


def load(path):
    return {int(a): (float(x), float(z)) for a, x, z in (line.split() for line in open(path))}


if sys.argv[1] == 'diff':
    before, after = load(sys.argv[2]), load(sys.argv[3])
    moved = [(before[a], after[a]) for a in before.keys() & after.keys()
             if abs(before[a][0] - after[a][0]) + abs(before[a][1] - after[a][1]) > 0.02]
    groups = collections.Counter((tuple(round(v, 2) for v in b), tuple(round(v, 2) for v in a)) for b, a in moved)
    print('addresses that moved:', len(moved))
    for (b, a), n in groups.most_common(12):
        print('  %3d x  from %s to %s' % (n, b, a))
else:
    found = scan(int(sys.argv[1]))
    with open(sys.argv[2] + '.txt', 'w') as f:
        for a, (x, z) in found.items():
            f.write('%d %.4f %.4f\n' % (a, x, z))
    print('triples inside the building:', len(found))
