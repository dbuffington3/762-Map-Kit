"""Attach to the running game, note every sector object loaded from a save, and log who frees one.
usage: sectrace.py <pid> <log> [seconds]   (then load a save in the game)"""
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


saved, stepping, sectors, frees = {}, {}, [], 0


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


threads, watch, hits = set(), 0, 0
WATCHED = 50                               # the load whose ini name is watched for later writes


def set_watch(at):
    for t in threads:
        context(t, lambda c: (struct.pack_into('<I', c, 4, at), struct.pack_into('<I', c, 24, 0xD0001 if at else 0)))


if not k.DebugActiveProcess(pid):
    sys.exit('cannot attach: %d' % ctypes.GetLastError())
k.DebugSetProcessKillOnExit(False)
event = ctypes.create_string_buffer(200)
ntdll = next(int(m.split(':')[0], 16) for m in modules().split() if m.lower().endswith(':ntdll.dll') and int(m.split(':')[0], 16) < 2**32)
heapfree = ntdll + HEAPFREE_RVA
arm(LOAD)
log.write('attached\n')
end = time.time() + limit
try:
    while time.time() < end:
        if not k.WaitForDebugEvent(event, 500):
            continue
        code, owner, tid = struct.unpack_from('<III', event, 0)
        status = 0x00010002
        if code in (2, 3):
            threads.add(tid)
        if code == 4:
            threads.discard(tid)
        if code == 1:                                   # exception; the union starts at offset 16 on 64-bit
            what = struct.unpack_from('<I', event, 16)[0]
            where = struct.unpack_from('<Q', event, 32)[0]
            if what == 0x4000001F and where in saved:
                ctx = context(tid)
                ecx, esp = struct.unpack_from('<I', ctx, 172)[0], struct.unpack_from('<I', ctx, 196)[0]
                if where == LOAD:
                    sectors.append(ecx)
                    log.write('load #%d at %08x\n' % (len(sectors), ecx))
                    if len(sectors) == 1:
                        arm(DELETE)
                        arm(heapfree)
                    if len(sectors) == WATCHED + 1:
                        watch = sectors[WATCHED - 1] + 0x14
                        log.write('watching %08x, now %r\n' % (watch, read(watch, 40)))
                        set_watch(watch)
                elif where == heapfree:
                    ret, _, _, ptr = struct.unpack('<IIII', read(esp, 16))
                    for n, obj in enumerate(sectors, 1):
                        if obj - 0x40 <= ptr <= obj:
                            frees += 1
                            log.write('HEAPFREE of sector load #%d (%08x) ptr %08x from %x stack %s\n' % (n, obj, ptr, ret, stack(esp)))
                else:
                    ret, ptr, size = struct.unpack('<III', read(esp, 12))
                    if ptr in sectors:
                        frees += 1
                        log.write('FREE of sector load #%d (%08x) size %x from %x stack %s\n' % (
                            sectors.index(ptr) + 1, ptr, size, ret, stack(esp)))
                write(where, saved[where])

                def rewind(c, at=where):
                    struct.pack_into('<I', c, 184, at)
                    struct.pack_into('<I', c, 192, struct.unpack_from('<I', c, 192)[0] | 0x100)
                context(tid, rewind)
                stepping[tid] = where
            elif what == 0x4000001E:
                ctx = context(tid)
                if struct.unpack_from('<I', ctx, 20)[0] & 1 and watch:
                    hits += 1
                    if hits == 1:
                        sp = struct.unpack_from('<I', ctx, 196)[0]
                        log.write('raw eip=%x ebp=%x words %s\n' % (struct.unpack_from('<I', ctx, 184)[0],
                            struct.unpack_from('<I', ctx, 180)[0], ' '.join('%x' % w for w in struct.unpack('<96I', read(sp, 384)))))
                        log.write('modules ' + modules() + '\n')
                    eip, esp = struct.unpack_from('<I', ctx, 184)[0], struct.unpack_from('<I', ctx, 196)[0]
                    regs = struct.unpack_from('<6I', ctx, 156)
                    log.write('WRITE after eip %x now %r edi,esi,ebx,edx,ecx,eax=%s stack %s\n' % (
                        eip, read(watch, 16), ' '.join('%x' % r for r in regs), stack(esp)))
                    context(tid, lambda c: struct.pack_into('<I', c, 20, 0))
                    if hits >= 6:
                        set_watch(0)
                        watch = 0
                if tid in stepping:
                    arm(stepping.pop(tid))
            elif what not in (0x80000003, 0x4000001F):
                status = 0x80010001                     # not ours: let the game handle it
        elif code == 5:
            log.write('game exited\n')
            break
        k.ContinueDebugEvent(owner, tid, status)
finally:
    set_watch(0)
    for at, byte in saved.items():
        write(at, byte)
    k.DebugActiveProcessStop(pid)
    log.write('detached; %d loads, %d sector frees\n' % (len(sectors), frees))
