"""Hover a grid of spots with Alt held and save one picture of what the cursor showed at each.

usage: altsweep.py <hla pid> <out.png> <x0> <y0> <x1> <y1> <columns> <rows>
(coordinates in the 1456x819 screenshot frame; only hovers, never clicks; game must be in front)
"""
import ctypes, struct, sys, time, zlib
from ctypes import wintypes

user32, gdi32 = ctypes.windll.user32, ctypes.windll.gdi32
user32.SetProcessDPIAware()
for f in (user32.GetDC, gdi32.CreateCompatibleDC, gdi32.CreateCompatibleBitmap, gdi32.SelectObject):
    f.restype = ctypes.c_void_p

class KEYBDINPUT(ctypes.Structure):
    _fields_ = [('wVk', wintypes.WORD), ('wScan', wintypes.WORD), ('dwFlags', wintypes.DWORD),
                ('time', wintypes.DWORD), ('dwExtraInfo', ctypes.c_size_t)]

class INPUT(ctypes.Structure):
    _fields_ = [('type', wintypes.DWORD), ('ki', KEYBDINPUT), ('pad', ctypes.c_ulonglong)]

def alt(down):
    i = INPUT(1, KEYBDINPUT(0, 0x38, 0x8 if down else 0xA, 0, 0), 0)
    user32.SendInput(1, ctypes.byref(i), ctypes.sizeof(i))

def in_front(pid):
    front = wintypes.DWORD()
    user32.GetWindowThreadProcessId(user32.GetForegroundWindow(), ctypes.byref(front))
    return front.value == pid

W, H = 200, 160                                             # size of one tile, in real pixels

def grab(x, y):
    screen = ctypes.c_void_p(user32.GetDC(None))
    mem = ctypes.c_void_p(gdi32.CreateCompatibleDC(screen))
    bmp = ctypes.c_void_p(gdi32.CreateCompatibleBitmap(screen, W, H))
    gdi32.SelectObject(mem, bmp)
    gdi32.BitBlt(mem, 0, 0, W, H, screen, x - W // 2, y - H * 2 // 3, 0x00CC0020)
    head = ctypes.create_string_buffer(struct.pack('<IiiHHIIiiII', 40, W, -H, 1, 32, 0, 0, 0, 0, 0, 0))
    data = ctypes.create_string_buffer(W * H * 4)
    gdi32.GetDIBits(mem, bmp, 0, H, data, head, 0)
    gdi32.DeleteObject(bmp); gdi32.DeleteDC(mem); user32.ReleaseDC(None, screen)
    return data.raw

def png(path, width, height, rows):
    def chunk(tag, body):
        return struct.pack('>I', len(body)) + tag + body + struct.pack('>I', zlib.crc32(tag + body))
    raw = b''.join(b'\0' + bytes(r) for r in rows)
    open(path, 'wb').write(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', width, height, 8, 2, 0, 0, 0))
                           + chunk(b'IDAT', zlib.compress(raw)) + chunk(b'IEND', b''))

pid, out = int(sys.argv[1]), sys.argv[2]
x0, y0, x1, y1, cols, rows = map(int, sys.argv[3:9])
if not in_front(pid):
    sys.exit('the game is not the window in front, nothing sent')
sx, sy = user32.GetSystemMetrics(0) / 1456, user32.GetSystemMetrics(1) / 819
xs = [round(x0 + (x1 - x0) * i / max(cols - 1, 1)) for i in range(cols)]
ys = [round(y0 + (y1 - y0) * j / max(rows - 1, 1)) for j in range(rows)]
sheet = [bytearray(cols * (W + 4) * 3) for _ in range(rows * (H + 4))]
try:
    alt(True)
    time.sleep(0.4)
    for j, y in enumerate(ys):
        for i, x in enumerate(xs):
            if not in_front(pid):
                sys.exit('the game lost focus, stopping')
            px, py = round(x * sx), round(y * sy)
            user32.SetCursorPos(px - 3, py)
            time.sleep(0.05)
            user32.mouse_event(0x0001, 3, 0, 0, 0)
            time.sleep(0.6)
            data = grab(px, py)
            for r in range(H):
                line = data[r * W * 4:(r + 1) * W * 4]
                rgb = bytearray(W * 3)
                rgb[0::3], rgb[1::3], rgb[2::3] = line[2::4], line[1::4], line[0::4]
                at = i * (W + 4) * 3
                sheet[j * (H + 4) + r][at:at + W * 3] = rgb
finally:
    alt(False)
png(out, cols * (W + 4), rows * (H + 4), sheet)
print('columns x =', xs, '  rows y =', ys)
