"""Make a test save with the squad standing on a chosen corner of the shanty town. The source save is not touched.

usage: testsave.py <source save> <new save> <world x> <world y> <world z> [<camera x> <y> <z> <pitch> <yaw>]
"""
import os, re, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import azp_read, azp_write, zlib

SQUAD = ('player', 'servulourbano', 'marselotron', 'taniatormens', 'fernandosuares', 'marcosanches', 'ramonfranco')
src, dst = sys.argv[1], sys.argv[2]
spot = [float(v) for v in sys.argv[3:6]]
with open(src, 'rb') as f:
    entries = {}
    for name, off, csz, usz in azp_read.toc(f):
        keep = f.tell()
        f.seek(off)
        entries[name] = zlib.decompress(f.read(csz))
        f.seek(keep)
text = entries['MAIN.SAV']

starts = [m.start() for m in re.finditer(rb'GUMID  \d+ "', text)]
moved = []
for n, start in enumerate(starts):
    end = starts[n + 1] if n + 1 < len(starts) else len(text)
    ini = re.search(rb'ININame  "ActorsINI\\([^"]+)\.ini"', text[start:end], re.I)
    if not ini or ini.group(1).decode().lower() not in SQUAD:
        continue
    line_end = text.index(b'\n', start)
    first, model, tail = text[start:line_end].split(b'"', 2)     # GUMID n "model"0 0 x y z ... "none"
    head = first + b'"' + model
    words = tail.split(b' ')
    nums = []
    for w in words:
        try:
            nums.append(float(w))
        except ValueError:
            nums.append(None)
    old = nums[2:5]
    if None in old:
        continue
    new = [spot[0] + 1.3 * len(moved), spot[1], spot[2]]
    i = 0
    while i + 2 < len(words):
        t = nums[i:i + 3]
        if None not in t and all(abs(t[k] - old[k]) < 3 for k in range(3)):     # body points travel with the man
            for k in range(3):
                words[i + k] = b'%.6g' % (t[k] - old[k] + new[k])
            i += 3
        else:
            i += 1
    moved.append((ini.group(1).decode(), start, line_end, head + b'"' + b' '.join(words), old, new))

for name, start, line_end, line, old, new in reversed(moved):
    text = text[:start] + line + text[line_end:]
for name, _, _, _, old, new in moved:
    print('%-16s %8.1f %6.1f %8.1f  ->  %8.1f %6.1f %8.1f' % (name, *old, *new))

if len(sys.argv) > 6:                                  # a save also keeps where the camera was
    cam = [float(v) for v in sys.argv[6:11]]
    text = re.sub(rb'(\nCamera  \r?\nPos  )[^\r\n]*(\r?\nAngles  )[^\r\n]*',
                  lambda m: m[1] + b'%g %g %g ' % tuple(cam[:3]) + m[2] + b'%g %g 0 ' % tuple(cam[3:]), text, count=1)

with tempfile.TemporaryDirectory() as tmp:
    main = os.path.join(tmp, 'main')
    descr = os.path.join(tmp, 'descr')
    open(main, 'wb').write(text)
    open(descr, 'wb').write(re.sub(rb'Save  "[^"]*"', b'Save  "MAPKIT TEST shanty"', entries['DESCR.TXT']))
    print('entries', azp_write.build(src, dst, {'MAIN.SAV': main, 'DESCR.TXT': descr}))
