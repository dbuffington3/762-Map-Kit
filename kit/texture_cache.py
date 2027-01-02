"""Painted textures kept between builds.  The same picture is otherwise painted again for every map that uses it.

paint(name) gives textures.MAKERS[name]() from the cache folder (MAPKIT_CACHE, else mapkit_textures in the system's
temporary folder; MAPKIT_CACHE=off paints everything afresh).  A picture is filed under everything that can change
it: its name, its maker and the maker's arguments, the settings urban_build.py makes, and the contents of the kit's own
source, fonts and models.  Any edit to those starts a fresh set, so nothing stale can be used.  Never filed: pictures
made from the game's own files, the blanks a check puts in the makers' place, and anything painted while the kit is
being edited (the code in memory may not be the code on the disk).
"""
import functools
import hashlib
import os
import tempfile
import time

import numpy as np

import textures

HERE = os.path.dirname(os.path.abspath(__file__))
BORN = time.time()
FROM_FILES = ('vehicles', 'corpse', 'urban_props_scene', 'urban_props_cars', 'urban_props_aircraft')    # only read, or the game's


@functools.lru_cache(maxsize=None)
def _source():
    """A mark of everything the pictures are painted with, or None if it was edited as this build began, or since."""
    import PIL
    mark = hashlib.sha256(('%s %s' % (np.__version__, PIL.__version__)).encode())
    for top in (HERE, os.path.join(HERE, '..', 'scripts'), os.path.join(HERE, '..', 'models')):
        for folder, inner, files in os.walk(top):
            inner[:] = sorted(d for d in inner if d != '__pycache__')
            for name in sorted(files):
                path = os.path.join(folder, name)
                if os.path.getmtime(path) > BORN - 60:
                    return None
                mark.update(os.path.relpath(path, HERE).encode())
                with open(path, 'rb') as f:
                    mark.update(hashlib.sha256(f.read()).digest())
    return mark.hexdigest()


@functools.lru_cache(maxsize=32)
def _painted(name, maker, dirt, vary):
    return maker()


def paint(name):
    import urban_textures_art as art
    maker = textures.MAKERS[name]
    folder = os.environ.get('MAPKIT_CACHE') or os.path.join(tempfile.gettempdir(), 'mapkit_textures')
    partial = isinstance(maker, functools.partial)
    base = maker.func if partial else maker
    module = getattr(base, '__module__', None)
    if module in (None, 'builtins'):                        # a check's blank
        return maker()
    if folder == 'off' or module in FROM_FILES or not _source():
        return _painted(name, maker, art.DIRT, art.VARY)
    args = repr((maker.args, maker.keywords)) if partial else ''
    key = hashlib.sha256('\0'.join((_source(), name, module, base.__qualname__, args, str(art.DIRT),
                                    str(art.VARY))).encode()).hexdigest()
    path = os.path.join(folder, key[:40] + '.tga')
    try:
        with open(path, 'rb') as f:
            return f.read()
    except FileNotFoundError:
        pass
    data = _painted(name, maker, art.DIRT, art.VARY)
    os.makedirs(folder, exist_ok=True)
    part = '%s.%d' % (path, os.getpid())                     # several maps build at once: whole files only
    with open(part, 'wb') as f:
        f.write(data)
    try:
        os.replace(part, path)
    except OSError:                                         # another build has just put the same picture there
        os.remove(part)
    return data
