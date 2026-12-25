"""Read the visibility grid of a running HLA.exe (read-only). usage: peek.py <pid>"""
import ctypes as C, ctypes.wintypes as W, struct, sys, collections

k = C.WinDLL('kernel32', use_last_error=True)
k.OpenProcess.restype = W.HANDLE
k.ReadProcessMemory.argtypes = [W.HANDLE, C.c_void_p, C.c_void_p, C.c_size_t, C.c_void_p]
h = k.OpenProcess(0x10 | 0x400, False, int(sys.argv[1]))


def rd(addr, n):
    buf = C.create_string_buffer(n)
    if not k.ReadProcessMemory(h, addr, buf, n, None):
        raise OSError('read %08x: %d' % (addr, C.get_last_error()))
    return buf.raw


def u(a): return struct.unpack('<I', rd(a, 4))[0]
def fl(a, n=3): return tuple(round(x, 2) for x in struct.unpack('<%df' % n, rd(a, 4 * n)))


class MBI(C.Structure):
    _fields_ = [('BaseAddress', C.c_void_p), ('AllocationBase', C.c_void_p), ('AllocationProtect', W.DWORD),
                ('PartitionId', W.WORD), ('RegionSize', C.c_size_t), ('State', W.DWORD), ('Protect', W.DWORD), ('Type', W.DWORD)]


k.VirtualQueryEx.argtypes = [W.HANDLE, C.c_void_p, C.c_void_p, C.c_size_t]
k.VirtualQueryEx.restype = C.c_size_t


def objects(vftable):
    needle, addr, m = struct.pack('<I', vftable), 0x10000, MBI()
    while k.VirtualQueryEx(h, addr, C.byref(m), C.sizeof(m)):
        base = m.BaseAddress or 0
        if m.State == 0x1000 and not m.Protect & 0x101:
            try:
                data = rd(base, m.RegionSize)
            except OSError:
                data = b""
            i = data.find(needle)
            while i >= 0:
                if i % 4 == 0:
                    yield base + i
                i = data.find(needle, i + 1)
        addr = base + m.RegionSize


cam = u(0x00deb1dc)
found = [a - 0x2e48c for a in objects(cam + 0x1f0)]
grids = [g for g in found if u(g) == 0x00896e40]
print('camera %08x grids' % cam, ['%08x' % a for a in grids], 'pointer hits', len(found))
sg = grids[0]
print('level size', fl(sg + 32), 'extent', fl(sg + 139344))
print('cell0 min', fl(sg + 44), 'max', fl(sg + 12332), 'last min', fl(sg + 44 + 12 * 1023), 'max', fl(sg + 12332 + 12 * 1023))
print('visibility', collections.Counter(struct.unpack('<1024i', rd(sg + 135212, 4096))))
print('objects per cell (sum)', sum(u(sg + 139392 + 8 * i + 4) for i in range(1024)))
