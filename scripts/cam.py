exec(open(__file__.replace('cam.py', 'peek.py')).read().split("print('level size'")[0])
import math
f = struct.unpack('<8f', rd(cam + 0x1f0 + 0x60, 32)) if False else None
verts = [fl(cam + 0x1f0 + 12 * i) for i in range(8)]
print('frustum near corner', verts[0], 'far corners', verts[4], verts[6])
print('visibility', collections.Counter(struct.unpack('<1024i', rd(sg + 135212, 4096))))
print('objects per cell (sum)', sum(u(sg + 139392 + 8 * i + 4) for i in range(1024)), 'level', fl(sg + 32))
apex = verts[0]                      # pyramid: apex (the camera) then four far corners
far = [sum(v[i] for v in verts[1:5]) / 4 for i in range(3)]
t = (-8.2 - apex[1]) / (far[1] - apex[1])
print('camera', apex, 'looks at floor x %.1f z %.1f' % (apex[0] + t * (far[0] - apex[0]), apex[2] + t * (far[2] - apex[2])))
