"""Alt-click in the game: order a fast turn.

usage: altclick.py <hla pid> <x> <y> [hover seconds]     (x, y in the 1456x819 screenshot frame)

With hover seconds it only holds Alt over the spot that long, without clicking.

Does nothing unless the game is the window in front. Alt is held as a real keyboard scan code,
which the game sees, and is always released again.
"""
import ctypes, sys, time
from ctypes import wintypes

user32 = ctypes.windll.user32
user32.SetProcessDPIAware()

class MOUSEINPUT(ctypes.Structure):
    _fields_ = [('dx', wintypes.LONG), ('dy', wintypes.LONG), ('mouseData', wintypes.DWORD),
                ('dwFlags', wintypes.DWORD), ('time', wintypes.DWORD), ('dwExtraInfo', ctypes.c_size_t)]

class KEYBDINPUT(ctypes.Structure):
    _fields_ = [('wVk', wintypes.WORD), ('wScan', wintypes.WORD), ('dwFlags', wintypes.DWORD),
                ('time', wintypes.DWORD), ('dwExtraInfo', ctypes.c_size_t)]

class _U(ctypes.Union):
    _fields_ = [('mi', MOUSEINPUT), ('ki', KEYBDINPUT)]

class INPUT(ctypes.Structure):
    _fields_ = [('type', wintypes.DWORD), ('u', _U)]

def send(**kw):
    i = INPUT(type=1 if 'ki' in kw else 0, u=_U(**kw))
    user32.SendInput(1, ctypes.byref(i), ctypes.sizeof(i))

def alt(down):
    send(ki=KEYBDINPUT(0, 0x38, 0x8 if down else 0x8 | 0x2, 0, 0))     # left Alt by scan code

def mouse(flags, dx=0, dy=0):
    send(mi=MOUSEINPUT(dx, dy, 0, flags, 0, 0))

pid, x, y = int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3])
front = wintypes.DWORD()
user32.GetWindowThreadProcessId(user32.GetForegroundWindow(), ctypes.byref(front))
if front.value != pid:
    sys.exit('the game is not the window in front, nothing sent')
px, py = round(x * user32.GetSystemMetrics(0) / 1456), round(y * user32.GetSystemMetrics(1) / 819)
try:
    alt(True)
    time.sleep(0.4)
    user32.SetCursorPos(px - 3, py)
    time.sleep(0.1)
    mouse(0x0001, 3, 0)                                                # a real move, so the game redraws its preview
    time.sleep(1.0)
    if len(sys.argv) > 4:
        time.sleep(min(float(sys.argv[4]), 20))
    else:
        mouse(0x0002)
        time.sleep(0.12)
        mouse(0x0004)
        time.sleep(0.5)
finally:
    alt(False)
print('alt-hovered' if len(sys.argv) > 4 else 'alt-clicked', px, py)
