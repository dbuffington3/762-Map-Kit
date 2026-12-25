"""Read-only: list the running game's world map sectors.   usage: sectors.py <pid> [name filter]"""
import ctypes, struct, sys
from ctypes import wintypes
k = ctypes.windll.kernel32
k.OpenProcess.restype = wintypes.HANDLE
h = wintypes.HANDLE(k.OpenProcess(0x0410, False, int(sys.argv[1])))

def read(at, n):
    buf, got = ctypes.create_string_buffer(n), ctypes.c_size_t()
    if not k.ReadProcessMemory(h, ctypes.c_void_p(at), buf, n, ctypes.byref(got)):
        raise OSError('cannot read %x' % at)
    return buf.raw

u32 = lambda at: struct.unpack('<I', read(at, 4))[0]
world = u32(0x00de1668)
node, total = u32(world + 0x9102c), u32(world + 0x91030)
active = u32(world + 0x91028)
print('sectors in the game:', total, ' next id:', u32(world + 0x91034))
while node:
    s, node = u32(node), u32(node + 4)
    number = u32(s)
    x, y, radius = struct.unpack('<fff', read(s + 8, 12))
    name = read(s + 0x14, 64).split(b'\0')[0].decode('cp1251', 'replace')
    if len(sys.argv) < 3 or sys.argv[2].lower() in name.lower() or s == active:
        flags = read(s + 4, 2) + read(s + 0xc0, 2) + read(s + 0x108, 1)
        print('%08x ' % s + '%3d (%.0f, %.0f) r=%.0f %s random=%d underground=%d hidden=%d visited=%d visible=%d%s' % (
            number, x, y, radius, name, *flags, '  <- active' if s == active else ''))
