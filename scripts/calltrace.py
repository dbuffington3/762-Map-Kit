"""Attach to the running game and log every call to the sector-entry functions.
usage: calltrace.py <pid> <log> [seconds]"""
import ctypes, struct, sys, time
from ctypes import wintypes

LOAD, DELETE = 0x6a4fe0, 0x803a94
HEAPFREE_RVA = 0x3d220                        # ntdll (32-bit) RtlFreeHeap(heap, flags, ptr)          # SectorData::Load(this=ecx) and sized operator delete(ptr, size)
k = ctypes.windll.kernel32
k.OpenProcess.restype = k.OpenThread.restype = wintypes.HANDLE
pid, log = int(sys.argv[1]), open(sys.argv[2], 'w', buffering=1)
limit = float(sys.argv[3]) if len(sys.argv) > 3 else 120
proc = wintypes.HANDLE(k.OpenProcess(0x1F0FFF, False, pid))


def read(at, n):
    buf, got = ctypes.create_string_buffer(n), ctypes.c_size_t()
    k.ReadProcessMemory(proc, ctypes.c_void_p(at), buf, n, ctypes.byref(got))
    return buf.raw


def write(at, data):
    old = wintypes.DWORD()
    k.VirtualProtectEx(proc, ctypes.c_void_p(at), len(data), 0x40, ctypes.byref(old))
    k.WriteProcessMemory(proc, ctypes.c_void_p(at), data, len(data), None)
    k.VirtualProtectEx(proc, ctypes.c_void_p(at), len(data), old, ctypes.byref(old))
    k.FlushInstructionCache(proc, ctypes.c_void_p(at), len(data))


CALLS = {0x6f0c10: 'ChangeActiveSector', 0x6a2830: 'PlayerSquad::EnterSector', 0x6a3b60: 'Sector activate',
         0x56f4c0: 'ZMonster::EnterSector', 0x570970: 'ZMonster::Activate', 0x51d2b0: 'entry screen set-up'}
saved, stepping, counts = {}, {}, {}


def arm(at):
    saved.setdefault(at, read(at, 1))
    write(at, b'\xcc')


def context(tid, edit=None):
    thread = wintypes.HANDLE(k.OpenThread(0x1F03FF, False, tid))
    ctx = ctypes.create_string_buffer(716)
    struct.pack_into('<I', ctx, 0, 0x10017)
    k.Wow64GetThreadContext(thread, ctx)
    if edit:
        edit(ctx)
        k.Wow64SetThreadContext(thread, ctx)
    k.CloseHandle(thread)
    return ctx


def modules():
    psapi = ctypes.windll.psapi
    mods, need = (ctypes.c_void_p * 512)(), wintypes.DWORD()
    psapi.EnumProcessModulesEx(proc, mods, ctypes.sizeof(mods), ctypes.byref(need), 3)
    out = []
    for m in mods[:need.value // ctypes.sizeof(ctypes.c_void_p)]:
        info, name = (ctypes.c_void_p * 3)(), ctypes.create_unicode_buffer(260)
        psapi.GetModuleInformation(proc, ctypes.c_void_p(m), info, ctypes.sizeof(info))
        psapi.GetModuleBaseNameW(proc, ctypes.c_void_p(m), name, 260)
        out.append('%x:%x:%s' % (m, info[1] or 0, name.value))
    return ' '.join(out)


def stack(esp):
    words = struct.unpack('<256I', read(esp, 1024))
    return [hex(w) for w in words if 0x401000 <= w < 0x865000 and
            (read(w - 5, 1) == b'\xe8' or read(w - 2, 1) == b'\xff' or read(w - 3, 1) == b'\xff' or read(w - 6, 1) == b'\xff')][:14]


if not k.DebugActiveProcess(pid):
    sys.exit('cannot attach: %d' % ctypes.GetLastError())
k.DebugSetProcessKillOnExit(False)
event = ctypes.create_string_buffer(200)
for at in CALLS:
    arm(at)
log.write('attached\n')
end = time.time() + limit
try:
    while time.time() < end:
        if not k.WaitForDebugEvent(event, 500):
            continue
        code, owner, tid = struct.unpack_from('<III', event, 0)
        status = 0x00010002
        if code == 1:
            what = struct.unpack_from('<I', event, 16)[0]
            where = struct.unpack_from('<Q', event, 32)[0]
            if what == 0x4000001F and where in saved:
                ctx = context(tid)
                ecx, esp = struct.unpack_from('<I', ctx, 172)[0], struct.unpack_from('<I', ctx, 196)[0]
                counts[where] = counts.get(where, 0) + 1
                if counts[where] <= (60 if where == 0x56f4c0 else 6):
                    words = struct.unpack('<3I', read(esp, 12))
                    if where == 0x56f4c0:
                        log.write('name %r ' % read(struct.unpack('<I', read(ecx + 0x410, 4))[0], 30).split(b'\0')[0])
                    log.write('%s this=%08x args=%x,%x from %x stack %s\n' % (CALLS[where], ecx, words[1], words[2], words[0], stack(esp)[:8]))
                write(where, saved[where])

                def rewind(c, at=where):
                    struct.pack_into('<I', c, 184, at)
                    struct.pack_into('<I', c, 192, struct.unpack_from('<I', c, 192)[0] | 0x100)
                context(tid, rewind)
                stepping[tid] = where
            elif what == 0x4000001E and tid in stepping:
                arm(stepping.pop(tid))
            elif what not in (0x80000003, 0x4000001F):
                status = 0x80010001
        elif code == 5:
            log.write('game exited\n')
            break
        k.ContinueDebugEvent(owner, tid, status)
finally:
    for at, byte in saved.items():
        write(at, byte)
    k.DebugActiveProcessStop(pid)
    log.write('totals: %s\n' % ', '.join('%s x%d' % (CALLS[a], n) for a, n in counts.items()))
