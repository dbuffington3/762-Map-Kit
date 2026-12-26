"""Attach to the running game and record why it dies.  usage: crashcatch.py <pid> <log> [seconds]"""
import collections, ctypes, struct, sys, time
from ctypes import wintypes

k = ctypes.windll.kernel32
k.OpenProcess.restype = k.OpenThread.restype = wintypes.HANDLE
psapi = ctypes.windll.psapi
pid, log = int(sys.argv[1]), open(sys.argv[2], 'w', buffering=1)
limit = float(sys.argv[3]) if len(sys.argv) > 3 else 600
proc = wintypes.HANDLE(k.OpenProcess(0x1F0FFF, False, pid))


def read(at, n):
    buf, got = ctypes.create_string_buffer(n), ctypes.c_size_t()
    k.ReadProcessMemory(proc, ctypes.c_void_p(at), buf, n, ctypes.byref(got))
    return buf.raw[:got.value]


def modules():
    mods, need = (ctypes.c_void_p * 1024)(), wintypes.DWORD()
    psapi.EnumProcessModulesEx(proc, mods, ctypes.sizeof(mods), ctypes.byref(need), 3)
    out = []
    for m in mods[:need.value // ctypes.sizeof(ctypes.c_void_p)]:
        info, name = (ctypes.c_void_p * 3)(), ctypes.create_unicode_buffer(260)
        psapi.GetModuleInformation(proc, ctypes.c_void_p(m), info, ctypes.sizeof(info))
        psapi.GetModuleBaseNameW(proc, ctypes.c_void_p(m), name, 260)
        out.append((m, info[1] or 0, name.value))
    return out


def where(address, mods):
    for base, size, name in mods:
        if base <= address < base + size:
            return '%s+%x (%08x)' % (name, address - base, address)
    return '%08x' % address


def describe(tid):
    mods = modules()
    thread = wintypes.HANDLE(k.OpenThread(0x1F03FF, False, tid))
    ctx = ctypes.create_string_buffer(716)
    struct.pack_into('<I', ctx, 0, 0x10007)
    k.Wow64GetThreadContext(thread, ctx)
    k.CloseHandle(thread)
    edi, esi, ebx, edx, ecx, eax, ebp, eip = struct.unpack_from('<8I', ctx, 156)
    esp = struct.unpack_from('<I', ctx, 196)[0]
    lines = ['  thread %d eip %s' % (tid, where(eip, mods)),
             '  eax=%08x ebx=%08x ecx=%08x edx=%08x esi=%08x edi=%08x ebp=%08x esp=%08x'
             % (eax, ebx, ecx, edx, esi, edi, ebp, esp)]
    raw = read(esp, 8192)
    found = []
    for i in range(0, len(raw) - 3, 4):
        word = struct.unpack_from('<I', raw, i)[0]
        if not any(b <= word < b + s for b, s, _ in mods):
            continue
        before = read(word - 6, 6)
        if len(before) == 6 and (before[1] == 0xE8 or before[4] == 0xFF or before[3] == 0xFF or before[0] == 0xFF):
            found.append(where(word, mods))
        if len(found) >= 40:
            break
    return '\n'.join(lines + ['    ' + f for f in found])


if not k.DebugActiveProcess(pid):
    sys.exit('cannot attach: %d' % ctypes.GetLastError())
k.DebugSetProcessKillOnExit(False)
event = ctypes.create_string_buffer(200)
log.write('attached to %d\n' % pid)
recent, seen, last_tid = collections.deque(maxlen=8), collections.Counter(), 0
end = time.time() + limit
try:
    while time.time() < end:
        if not k.WaitForDebugEvent(event, 500):
            continue
        code, owner, tid = struct.unpack_from('<III', event, 0)
        status = 0x00010002                                     # DBG_CONTINUE
        if code == 1:
            what = struct.unpack_from('<I', event, 16)[0]
            at = struct.unpack_from('<Q', event, 32)[0]
            first = struct.unpack_from('<I', event, 16 + 152)[0]
            if what not in (0x80000003, 0x4000001F, 0x4000001E):
                status = 0x80010001                             # not handled: let the game's own code see it
                seen[(what, at)] += 1
                last_tid = tid
                if what == 0xE06D7363 or what == 0x406D1388:
                    recent.append('exception %08x at %x thread %d' % (what, at, tid))
                elif seen[(what, at)] <= 3:
                    params = struct.unpack_from('<2Q', event, 16 + 32)
                    log.write('exception %08x first=%d address %x params %x %x\n%s\n'
                              % (what, first, at, params[0], params[1], describe(tid)))
        elif code == 4:                                         # a thread ended
            last_tid = tid
        elif code == 5:
            log.write('game exited, code %08x\n' % struct.unpack_from('<I', event, 16)[0])
            log.write(describe(tid) + '\n')
            log.write('recent: %s\n' % list(recent))
            k.ContinueDebugEvent(owner, tid, status)
            break
        k.ContinueDebugEvent(owner, tid, status)
finally:
    k.DebugActiveProcessStop(pid)
    log.write('totals: %s\n' % ', '.join('%08x@%x x%d' % (w, a, n) for (w, a), n in seen.most_common(10)))
