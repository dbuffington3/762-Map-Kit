"""DDS writer for the strategic map pictures (the game's files are DXT compressed DDS named .tga)."""
import struct

import numpy as np
from PIL import Image


def _blocks(a):
    h, w, c = a.shape
    return a.reshape(h // 4, 4, w // 4, 4, c).swapaxes(1, 2).reshape(-1, 16, c)


def _to565(c):
    c = np.clip(c, 0, 255)
    return ((np.round(c[:, 0] * 31 / 255).astype(np.uint16) << 11)
            | (np.round(c[:, 1] * 63 / 255).astype(np.uint16) << 5)
            | np.round(c[:, 2] * 31 / 255).astype(np.uint16))


def _from565(v):
    v = v.astype(np.uint32)
    r, g, b = v >> 11 & 31, v >> 5 & 63, v & 31
    return np.stack(((r << 3) | (r >> 2), (g << 2) | (g >> 4), (b << 3) | (b >> 2)), 1).astype(np.float32)


def _colour(px):
    """px: (n, 16, 3) float.  Returns (n, 8) bytes of four-colour DXT blocks."""
    mean = px.mean(1, keepdims=True)
    d = px - mean
    cov = np.einsum('nij,nik->njk', d, d)
    axis = np.tile(np.array([0.57, 0.58, 0.57], np.float32), (len(px), 1))
    for _ in range(6):
        axis = np.einsum('njk,nk->nj', cov, axis)
        axis /= np.maximum(np.linalg.norm(axis, axis=1, keepdims=True), 1e-6)
    t = np.einsum('nij,nj->ni', d, axis)
    lo = mean[:, 0] + axis * t.min(1)[:, None]
    hi = mean[:, 0] + axis * t.max(1)[:, None]
    a, b = _to565(hi), _to565(lo)
    c0, c1 = np.maximum(a, b), np.minimum(a, b)
    p0, p1 = _from565(c0), _from565(c1)
    pal = np.stack((p0, p1, (2 * p0 + p1) / 3, (p0 + 2 * p1) / 3), 1)          # n,4,3
    err = ((px[:, :, None, :] - pal[:, None, :, :]) ** 2).sum(3)
    idx = err.argmin(2).astype(np.uint32)
    idx[c0 == c1] = 0
    bits = (idx << (2 * np.arange(16, dtype=np.uint32))[None, :]).sum(1).astype(np.uint32)
    out = np.empty(len(px), dtype=[('c0', '<u2'), ('c1', '<u2'), ('bits', '<u4')])
    out['c0'], out['c1'], out['bits'] = c0, c1, bits
    return np.frombuffer(out.tobytes(), np.uint8).reshape(-1, 8)


def _alpha(a):
    """a: (n, 16) float.  DXT5 alpha blocks."""
    a0, a1 = a.max(1), a.min(1)
    w = np.array([0, 7, 1, 2, 3, 4, 5, 6], np.float32)          # palette position of each code, 0 = a0, 7 = a1
    pos = np.array([0, 7, 1, 2, 3, 4, 5, 6])
    pal = a0[:, None] + (a1 - a0)[:, None] * (pos[None, :] / 7.0)
    del w
    idx = np.abs(a[:, :, None] - pal[:, None, :]).argmin(2).astype(np.uint64)
    idx[a0 == a1] = 0
    bits = (idx << (3 * np.arange(16, dtype=np.uint64))[None, :]).sum(1)
    out = np.zeros((len(a), 8), np.uint8)
    out[:, 0], out[:, 1] = a0.astype(np.uint8), a1.astype(np.uint8)
    out[:, 2:] = np.frombuffer(bits.astype('<u8').tobytes(), np.uint8).reshape(-1, 8)[:, :6]
    return out


def dds(image, alpha=False, mips=4):
    """A PIL image (power-of-two or multiple of 4 sides) as DXT1, or DXT5 with alpha=True."""
    image = image.convert('RGBA')
    w, h = image.size
    chunks, sizes = [], []
    for level in range(mips):
        size = (max(4, w >> level), max(4, h >> level))
        small = image if level == 0 else image.resize(size, Image.BOX)
        arr = np.asarray(small, np.float32)
        pw, ph = -size[0] % 4, -size[1] % 4
        if pw or ph:
            arr = np.pad(arr, ((0, ph), (0, pw), (0, 0)), mode='edge')
        blocks = _blocks(arr)
        colour = _colour(blocks[:, :, :3])
        data = np.concatenate((_alpha(blocks[:, :, 3]), colour), 1) if alpha else colour
        chunks.append(data.tobytes())
        sizes.append(len(chunks[-1]))
    head = bytearray(128)
    struct.pack_into('<4sIIIIIII', head, 0, b'DDS ', 124, 0x000A1007, h, w, sizes[0], 0, mips)
    struct.pack_into('<II4s', head, 76, 32, 4, b'DXT5' if alpha else b'DXT1')
    struct.pack_into('<I', head, 108, 0x401008)
    return bytes(head) + b''.join(chunks)
