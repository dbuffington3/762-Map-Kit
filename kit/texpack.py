"""The kit's own textures, packed the way the game's are: DXT blocks with every smaller size ready made.

python kit/texpack.py <folder of .tga> [<folder to write to>]       pack by hand, and say what it saves
python kit/texpack.py --installed [--game <game>]                   pack the textures of every installed map in place
python kit/texpack.py --undo [--game <game>]                        take those packed files out again

Why: the painters write plain 32-bit pictures, 1 MB for 512 x 512 and 33 MB for the sign sheet, with no smaller sizes.
The engine (WorldTexturesOptimizerData::BuildOptimizerLists) looks for <name>.dds first and takes that as it is.  Only
without one does it read <name>.tga, and then it makes the smaller sizes and packs the picture into DXT1 or DXT3 on the
processor, each time: about 2 seconds for a sign sheet.  A DDS inside a file named .tga is packed again too, so the
name matters: ours are written as .dds.  Nothing that refers to "<name>.tga" has to change, compiled levels included.

When: every sector load throws all textures out, and those an earlier map already used are only read again when they
come into view.  That is the stall while the camera turns; HLA_preload.exe moves it into the load.

make_map.py packs the textures of every map (none with MAPKIT_PACK_TEXTURES=0 in the environment).
"""
import argparse
import concurrent.futures
import glob
import hashlib
import io
import json
import os
import struct
import tempfile

import numpy as np
from PIL import Image

import worldmap_dds as dxt

VERSION = 1                                     # raise it when the packing changes, so that no old result is reused
CHUNK = 65536                                   # blocks at a time, to keep memory down
MEDIA = 'data/media'


def wanted(layout=None):
    return os.environ.get('MAPKIT_PACK_TEXTURES') != '0'


def _blocks(px, clear):
    px = np.pad(px, ((0, -px.shape[0] % 4), (0, -px.shape[1] % 4), (0, 0)), mode='edge')
    blocks, out = dxt._blocks(px), []
    for at in range(0, len(blocks), CHUNK):
        part = blocks[at:at + CHUNK]
        colour = dxt._colour(part[:, :, :3])
        out.append((np.concatenate((dxt._alpha(part[:, :, 3]), colour), 1) if clear else colour).tobytes())
    return b''.join(out)


def _half(px):
    if px.shape[0] > 1:
        px = (px[0::2] + px[1::2]) / 2
    if px.shape[1] > 1:
        px = (px[:, 0::2] + px[:, 1::2]) / 2
    return px


def is_picture(data):
    """An ordinary .tga, not a DDS under that name."""
    return data[:4] != b'DDS ' and len(data) >= 18 and data[2] in (1, 2, 3, 9, 10, 11)


def _pack(data):
    image = Image.open(io.BytesIO(data), formats=['TGA']).convert('RGBA')
    size = tuple(1 << (side - 1).bit_length() for side in image.size)
    if size != image.size:                      # the engine leaves black edges on a .dds of any other size
        image = image.resize(size, Image.BICUBIC)
    px = np.asarray(image).astype(np.float32)
    clear = bool(px[..., 3].min() < 250)
    levels = [_blocks(px, clear)]
    while max(px.shape[:2]) > 1:
        px = _half(px)
        levels.append(_blocks(px, clear))
    head = bytearray(128)
    struct.pack_into('<4sIIIIIII', head, 0, b'DDS ', 124, 0x000A1007, size[1], size[0], len(levels[0]), 0, len(levels))
    struct.pack_into('<II4s', head, 76, 32, 4, b'DXT5' if clear else b'DXT1')
    struct.pack_into('<I', head, 108, 0x401008)
    return bytes(head) + b''.join(levels)


def packed(data):
    """The bytes of a .tga as DXT1, or DXT5 where any of it is see-through; anything else comes back as it was.
    Results are kept in the temporary folder: maps share most of their textures."""
    if not is_picture(data):
        return data
    folder = os.path.join(tempfile.gettempdir(), 'mapkit-dds')
    path = os.path.join(folder, '%s_%d.dds' % (hashlib.md5(data).hexdigest(), VERSION))
    if os.path.exists(path):
        with open(path, 'rb') as f:
            return f.read()
    out = _pack(data)
    os.makedirs(folder, exist_ok=True)
    part = '%s.%d' % (path, os.getpid())
    with open(part, 'wb') as f:
        f.write(out)
    try:
        os.replace(part, path)
    except OSError:                             # another build is just reading the same result
        os.remove(part)
    return out


def twin(rel):
    return os.path.splitext(rel)[0] + '.dds'


def installed(game):
    """Every file (lower case) that the record of some map of the kit holds."""
    return {k.lower() for record in _records(game).values() for k in record}


def for_game(rel, data, game, pack, ours):
    """(path, bytes) to install for a texture.  A packed copy of ours already in the game would win over a plain
    .tga, so then it is replaced even if packing is off.  A .dds the kit did not put there is never touched.
    ours: installed(game), read once for all textures."""
    if not is_picture(data):
        return rel, data
    if os.path.exists(os.path.join(game, twin(rel))):
        if twin(rel).lower() not in ours:
            print('warning: the game shows its own %s instead of ours' % twin(rel))
            return rel, data
    elif not pack:
        return rel, data
    return twin(rel), packed(data)


def _read(path):
    with open(path, 'rb') as f:
        return f.read()


def _pack_file(path):
    return packed(_read(path))


def _records(game):
    found = {}
    for path in sorted(glob.glob(os.path.join(glob.escape(game), 'mapkit_*.json'))):
        with open(path, encoding='utf-8') as f:
            record = json.load(f)
        if isinstance(record, dict) and any('/' in k for k in record):
            found[path] = record
    return found


def _save(records):
    for path, record in records.items():
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(record, f, indent=1)


def pack_installed(game, jobs):
    """Puts a .dds beside each .tga the kit installed and notes it in the record of every map that has the .tga.
    The .tga stay, so --undo brings the old state back."""
    records, known = _records(game), {}
    for record in records.values():
        for rel, md5 in record.items():
            if rel.lower().endswith('.tga') and os.path.dirname(rel).lower() == MEDIA:
                known.setdefault(rel.lower(), (rel, set()))[1].add(md5)
    todo = []
    ours = installed(game)
    for rel, md5s in known.values():
        path = os.path.join(game, rel)
        if not os.path.exists(path):
            continue
        data = _read(path)
        if hashlib.md5(data).hexdigest() not in md5s:
            print('left alone, changed since it was installed:', rel)
        elif os.path.exists(os.path.join(game, twin(rel))) and twin(rel).lower() not in ours:
            print('left alone, a .dds that is not ours is there:', rel)
        elif is_picture(data):
            todo.append(rel)
    old = new = 0
    files = {}
    with concurrent.futures.ProcessPoolExecutor(jobs) as pool:
        for rel, data in zip(todo, pool.map(_pack_file, [os.path.join(game, r) for r in todo])):
            md5 = hashlib.md5(data).hexdigest()
            for record in records.values():
                if any(k.lower() == rel.lower() for k in record):
                    record[twin(rel)] = md5
            old, new = old + os.path.getsize(os.path.join(game, rel)), new + len(data)
            files[twin(rel)] = data
    _save(records)                              # first, so that a run cut short is still known and can be undone
    for rel, data in files.items():
        with open(os.path.join(game, rel), 'wb') as f:
            f.write(data)
    print('%d textures: %.1f MB, packed %.1f MB' % (len(todo), old / 1e6, new / 1e6))


def undo(game):
    """Removes each packed file whose .tga is still there."""
    records, n = _records(game), 0
    for rel in {k for r in records.values() for k in r if k.lower().endswith('.dds') and os.path.dirname(k).lower() == MEDIA}:
        path, plain = os.path.join(game, rel), os.path.join(game, os.path.splitext(rel)[0] + '.tga')
        if not os.path.exists(plain):
            continue
        if os.path.exists(path):
            if hashlib.md5(_read(path)).hexdigest() not in {r.get(rel) for r in records.values()}:
                print('left alone, changed since:', rel)
                continue
            os.remove(path)
            n += 1
        for record in records.values():
            record.pop(rel, None)
    _save(records)
    print('removed %d packed textures' % n)


def main():
    ap = argparse.ArgumentParser(description='pack the kit\'s textures')
    ap.add_argument('source', nargs='?')
    ap.add_argument('target', nargs='?')
    ap.add_argument('--installed', action='store_true')
    ap.add_argument('--undo', action='store_true')
    ap.add_argument('--game')
    ap.add_argument('--jobs', type=int, default=6)
    args = ap.parse_args()
    if args.installed or args.undo:
        import make_map
        import settings
        game = settings.need(args.game, 'game')
        with make_map.game_lock(game):
            undo(game) if args.undo else pack_installed(game, args.jobs)
        return
    if not args.source:
        ap.error('a folder, --installed or --undo')
    old = new = n = 0
    for name in sorted(os.listdir(args.source)):
        if not name.lower().endswith('.tga'):
            continue
        data = _read(os.path.join(args.source, name))
        small = packed(data)
        old, new, n = old + len(data), new + len(small), n + 1
        if args.target:
            os.makedirs(args.target, exist_ok=True)
            with open(os.path.join(args.target, twin(name) if is_picture(data) else name), 'wb') as f:
                f.write(small)
    print('%d textures: %.1f MB, packed %.1f MB' % (n, old / 1e6, new / 1e6))


if __name__ == '__main__':
    main()
