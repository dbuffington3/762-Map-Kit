"""List every character in the running game with its world position. Only reads the game's memory.
usage: whoiswhere.py <path to HLA.exe> <pid>"""
import ctypes, ctypes.wintypes as w, struct, sys
sys.path.insert(0, __file__.rsplit('\\', 1)[0])
import rtti                                     # reads sys.argv[1] as the exe on import

VF = list(rtti.vftables('ZMonster'))


class MBI(ctypes.Structure):
    _fields_ = [('BaseAddress', ctypes.c_void_p), ('AllocationBase', ctypes.c_void_p), ('AllocationProtect', w.DWORD),
                ('PartitionId', w.WORD), ('RegionSize', ctypes.c_size_t), ('State', w.DWORD), ('Protect', w.DWORD),
                ('Type', w.DWORD)]


def main(pid):
    k = ctypes.WinDLL('kernel32', use_last_error=True)
    k.OpenProcess.restype = w.HANDLE
    k.VirtualQueryEx.argtypes = [w.HANDLE, ctypes.c_void_p, ctypes.POINTER(MBI), ctypes.c_size_t]
    k.VirtualQueryEx.restype = ctypes.c_size_t
    k.ReadProcessMemory.argtypes = [w.HANDLE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t,
                                    ctypes.POINTER(ctypes.c_size_t)]
    h = k.OpenProcess(0x0410, False, pid)

    def read(at, n):
        buf, got = ctypes.create_string_buffer(n), ctypes.c_size_t()
        return buf.raw[:got.value] if k.ReadProcessMemory(h, at, buf, n, ctypes.byref(got)) else b''

    at, info, needles = 0, MBI(), [struct.pack('<I', v) for v in VF]
    while k.VirtualQueryEx(h, at, ctypes.byref(info), ctypes.sizeof(info)):
        base, size = info.BaseAddress or 0, info.RegionSize
        if info.State == 0x1000 and info.Type == 0x20000 and info.Protect in (0x04, 0x40):
            data = read(base, size)
            for needle in needles:
                i = data.find(needle)
                while i >= 0:
                    obj = read(base + i, 0x500)
                    if i % 4 == 0 and len(obj) == 0x500:
                        pos = struct.unpack_from('<3f', obj, 0x48)
                        name = read(struct.unpack_from('<I', obj, 0x410)[0], 64).split(b'\0')[0]
                        if all(abs(c) < 2000 for c in pos) and any(pos) and name:
                            print('%08x  %8.1f %6.1f %8.1f  active=%d  %s' % (base + i, *pos,
                                  bool(struct.unpack_from('<I', obj, 0x40)[0]), name.decode('cp1251', 'replace')))
                    i = data.find(needle, i + 4)
        at = base + size
        if at >= 0xFFFF0000:
            break


main(int(sys.argv[2]))
