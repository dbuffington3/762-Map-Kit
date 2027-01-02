"""The in-game map picture: the level seen from straight above, each triangle in its texture's average colour."""
import os
import zipfile

import numpy as np

import images

GRASS = (78, 88, 56)
_NAMES = {}


def average(data):
    """The average colour of a picture's solid pixels, or None if it cannot be read."""
    try:
        w, h, rgba = images.load(data)
    except (ValueError, IndexError):
        return None
    p = np.frombuffer(bytes(rgba), np.uint8).reshape(-1, 4)[::7]
    solid = p[p[:, 3] > 128]
    return tuple(int(c) for c in (solid if len(solid) else p)[:, :3].mean(0))


def texture_bytes(stem, folder, game):
    """A texture's bytes: from the work folder if it was put there, else from the game."""
    for ext in ('.TGA', '.DDS'):
        path = os.path.join(folder, stem + ext)
        if os.path.isfile(path):
            with open(path, 'rb') as f:
                return f.read()
    for path in (os.path.join(game, 'Data', 'Media', stem + ext) for ext in ('.TGA', '.DDS')):
        if os.path.isfile(path):
            with open(path, 'rb') as f:
                return f.read()
    archive = os.path.join(game, 'Data', 'HardLife.zip')
    if archive not in _NAMES:
        with zipfile.ZipFile(archive) as z:
            _NAMES[archive] = {n.upper(): n for n in z.namelist() if n.upper().startswith('MEDIA/')}
    for ext in ('.TGA', '.DDS'):
        name = _NAMES[archive].get('MEDIA/%s%s' % (stem, ext))
        if name:
            with zipfile.ZipFile(archive) as z:
                return z.read(name)
    return b''


def draw(triangles, edge, folder, game, centre=(0.0, 0.0)):
    """The map picture from (3x3 positions, texture name) triangles."""
    colours = {}
    out = []
    for tri, texture in triangles:
        key = texture.split(chr(92))[-1].rsplit('.', 1)[0].upper()
        if key not in colours:
            colours[key] = average(texture_bytes(key, folder, game)) or (120, 110, 90)
        out.append(([(p[0] - centre[0], p[1], p[2] - centre[1]) for p in tri], colours[key]))
    return picture(out, edge)


def picture(triangles, edge, size=512):
    """triangles: (3x3 positions, colour).  The picture covers -edge..edge, north (+z) at the top."""
    rgb = np.empty((size, size, 3), np.uint8)
    rgb[:] = GRASS
    top = np.full((size, size), -1e9)
    scale = size / (2 * edge)
    every = np.array([tri for tri, _ in triangles], float).reshape(-1, 3, 3)
    xs, ys = (every[..., 0] + edge) * scale, (edge - every[..., 2]) * scale
    flat = np.abs((xs[:, 1] - xs[:, 0]) * (ys[:, 2] - ys[:, 0]) - (xs[:, 2] - xs[:, 0]) * (ys[:, 1] - ys[:, 0])) >= 0.05
    for t in np.nonzero(flat)[0]:
        p, colour = every[t], triangles[t][1]
        x, y = (p[:, 0] + edge) * scale, (edge - p[:, 2]) * scale
        area = (x[1] - x[0]) * (y[2] - y[0]) - (x[2] - x[0]) * (y[1] - y[0])
        i0, i1 = max(0, int(x.min())), min(size, int(x.max()) + 2)
        j0, j1 = max(0, int(y.min())), min(size, int(y.max()) + 2)
        if abs(area) < 0.05 or i0 >= i1 or j0 >= j1:
            continue                                            # a wall seen edge on: outlined below
        gx, gy = np.meshgrid(np.arange(i0, i1) + 0.5, np.arange(j0, j1) + 0.5)
        b1 = ((gx - x[0]) * (y[2] - y[0]) - (x[2] - x[0]) * (gy - y[0])) / area
        b2 = ((x[1] - x[0]) * (gy - y[0]) - (gx - x[0]) * (y[1] - y[0])) / area
        b0 = 1 - b1 - b2
        height = b0 * p[0, 1] + b1 * p[1, 1] + b2 * p[2, 1]
        hit = (b0 >= -0.02) & (b1 >= -0.02) & (b2 >= -0.02) & (height > top[j0:j1, i0:i1])
        if not hit.any():
            continue
        n = np.cross(p[1] - p[0], p[2] - p[0])
        n = n / (np.linalg.norm(n) or 1.0)
        n = n if n[1] >= 0 else -n
        light = 0.55 + 0.6 * max(0.0, float(n @ (-0.45, 0.8, 0.4)))     # lit from the north west
        top[j0:j1, i0:i1][hit] = height[hit]
        rgb[j0:j1, i0:i1][hit] = np.clip(np.array(colour) * light, 0, 255).astype(np.uint8)
    # dark lines where the height jumps, so walls, roofs and crates stand out; a soft shadow beside them
    h = np.where(top < -1e8, 0.0, top)
    step = np.zeros_like(h)
    for axis in (0, 1):
        for way in (1, -1):
            step = np.maximum(step, h - np.roll(h, way, axis))
    rgb = rgb.astype(float)
    shade = np.zeros_like(h, bool)
    for k in range(1, 5):
        shade |= np.roll(h, (k, k), (0, 1)) - h > 1.2 * k / scale + 0.8
    rgb[shade] *= 0.7
    rgb[step > 0.9] *= 0.45
    rgba = np.full((size, size, 4), 255, np.uint8)
    rgba[:, :, :3] = np.clip(rgb, 0, 255).astype(np.uint8)
    return images.tga_write((size, size, rgba.tobytes()))
