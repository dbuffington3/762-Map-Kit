"""Which maps the game may choose when a patrol catches the squad.

The list is WorldINI\\RandPatterns.ini inside the game's HardLife.zip.  A loose copy under Data\\ takes its
place, so the list is changed without touching the archive: the game's own maps can be switched off and the
kit's added.  What was asked for is kept in <game>\\mapkit_battle.json.
"""
import json
import os
import re
import zipfile

LOOSE = 'Data/WorldINI/RandPatterns.ini'
STATE = 'mapkit_battle.json'
_ENTRY = 'WORLDINI/RANDPATTERNS.INI'
_LINE = re.compile(r'(Sectors Count\s+)(\d+)([^\r\n]*)')


def shipped(game):
    with zipfile.ZipFile(os.path.join(game, 'Data', 'HardLife.zip')) as z:
        names = {n.upper(): n for n in z.namelist()}
        return z.read(names[_ENTRY]).decode('cp1251')


def names(game):
    """Every map name in the game's own list, once each, in order."""
    out = []
    for match in _LINE.finditer(shipped(game)):
        out += [n for n in re.findall(r'"([^"]+)"', match[3]) if n not in out]
    return out


def state(game):
    path = os.path.join(game, STATE)
    if os.path.exists(path):
        with open(path, encoding='utf-8') as f:
            return json.load(f)
    return {'added': [], 'off': []}


# The game upper-cases a sector's pack name and looks for the list's name in it with a case-sensitive search.  A
# name that finds nothing gets the first random sector instead (Random_01, "Jungle Road"), so names go in upper case.
def text(game, added, off):
    def line(match):
        kept = [n for n in re.findall(r'"([^"]+)"', match[3]) if n not in off] + [n.upper() for n in added if n not in off]
        if not kept:
            raise ValueError('every battle map would be switched off: leave at least one on')
        gap = re.match(r'\s*', match[3])[0] or ' '
        return '%s%d%s%s ' % (match[1], len(kept), gap, ' '.join('"%s"' % n for n in kept))
    out, done = _LINE.subn(line, shipped(game))
    if not done:
        raise ValueError('RandPatterns.ini is not in the expected form')
    return out


def apply(game, added=None, off=None):
    """Write (or, with nothing added and nothing off, remove) the loose list.  None keeps what was there."""
    now = state(game)
    added = list(now['added'] if added is None else added)
    off = list(now['off'] if off is None else off)
    known = set(names(game)) | set(added)
    off = [n for n in off if n in known]      # forget maps that have been removed
    loose, record = os.path.join(game, LOOSE), os.path.join(game, STATE)
    if os.path.exists(loose) and not os.path.exists(record):
        raise ValueError('%s exists and was not made by the kit; nothing changed' % LOOSE)
    if not added and not off:
        for path in (loose, record):
            if os.path.exists(path):
                os.remove(path)
        return
    data = text(game, added, off).encode('cp1251')
    os.makedirs(os.path.dirname(loose), exist_ok=True)
    with open(record, 'w', encoding='utf-8') as f:
        json.dump({'added': added, 'off': off}, f, indent=1)
    with open(loose, 'wb') as f:
        f.write(data)
