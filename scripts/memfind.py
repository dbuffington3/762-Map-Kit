"""Read-only: find text in the running game's memory.   usage: memfind.py <pid> <text>..."""
import ctypes, re, sys
from ctypes import wintypes
k = ctypes.windll.kernel32
k.OpenProcess.restype = wintypes.HANDLE
class MBI(ctypes.Structure):
    _fields_ = [('Base', ctypes.c_ulonglong), ('AllocBase', ctypes.c_ulonglong), ('AllocProtect', wintypes.DWORD), ('pad', wintypes.DWORD),
                ('Size', ctypes.c_ulonglong), ('State', wintypes.DWORD), ('Protect', wintypes.DWORD), ('Type', wintypes.DWORD), ('pad2', wintypes.DWORD)]
h = wintypes.HANDLE(k.OpenProcess(0x0410, False, int(sys.argv[1])))
at, hits, info = 0, {t: [] for t in sys.argv[2:]}, MBI()
while at < 0x100000000 and k.VirtualQueryEx(h, ctypes.c_void_p(at), ctypes.byref(info), ctypes.sizeof(info)):
    if info.State == 0x1000 and not info.Protect & 0x101:
        buf, got = ctypes.create_string_buffer(info.Size), ctypes.c_size_t()
        if k.ReadProcessMemory(h, ctypes.c_void_p(info.Base), buf, info.Size, ctypes.byref(got)):
            data = buf.raw[:got.value]
            for t in hits:
                for m in re.finditer(re.escape(t.encode()), data):
                    hits[t].append((hex(info.Base + m.start()), data[max(0, m.start() - 30):m.start() + 60]))
    at = info.Base + info.Size
for t, found in hits.items():
    print(t, len(found))
    for a, c in found[:8]:
        print('   ', a, c)
