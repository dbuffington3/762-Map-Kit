"""Your own strategic world map: picture, travel graph and the map squares, from one table.  docs/WORLDMAP.md.

    python kit/worldmap.py preview <table.json> --out <folder> [--size 4096]
    python kit/worldmap.py install <table.json> --game <game folder> [--size auto|2048|4096] [--keep-squares]
    python kit/worldmap.py status  --game <game folder>
    python kit/worldmap.py remove  --game <game folder>

The game has ONE strategic map, so installing replaces the original country until you remove it.  Only loose
files under Data\\ are written; whatever was there is copied to <game>\\mapkit_world first and put back by
remove.  The game's executables, archives and interface pictures are never touched.
"""
import argparse
import glob
import hashlib
import io
import json
import os
import re
import struct
import subprocess
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from PIL import Image, ImageDraw

import settings
import worldmap_draw as draw
import worldmap_graph as graph
from worldmap_dds import dds

STORE = 'mapkit_world'                      # not mapkit_*.json: the map installer reads those as its own records
PICTURES = 'Data/BMP/HUD/E6_STRATMAP/'
SECTORS = 'Data/WorldINI/Sectors/'
ALLOWED = re.compile(r'(?i)^Data/(BMP/HUD/E6_STRATMAP/(MAP_DIFF|MAP_NORMALS|MAP_RANDS|FOW_INITIAL)\.TGA|BMP/HUD/E6_STRATMAP/NSECTOR[0-7]\.E6B'
                     r'|BMP/LOADSECTOR/STRATMAP/GLOBALMAP\.JPG|WorldINI/TerrainPaths\.grf'
                     r'|WorldINI/Sectors/[^/\\]+\.ini(\.places)?)$')
_POS = re.compile(rb'(?m)^Pos[ \t]+([^\r\n]*?)[ \t]*(?=\r?$)')
_VISIBLE = re.compile(rb'(?m)^Visible[ \t]+\d')


def md5(data):
    return hashlib.md5(data).hexdigest()


def read(path):
    with open(path, 'rb') as f:
        return f.read()


def write(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'wb') as f:
        f.write(data)


def load_table(path):
    with open(path, encoding='utf-8') as f:
        table = json.load(f)
    seen = {}
    for p in table.get('places', []):
        if not (0 < p['at'][0] < 500 and 0 < p['at'][1] < 500):
            raise SystemExit('%s: %s is outside the 0..500 map' % (path, p['id']))
        for q in seen.values():
            if max(abs(p['at'][0] - q['at'][0]), abs(p['at'][1] - q['at'][1])) < 9:
                raise SystemExit('%s: the squares of %s and %s overlap' % (path, p['id'], q['id']))
        if p['id'] in seen:
            raise SystemExit('%s: two places are called %s' % (path, p['id']))
        seen[p['id']] = p
    return table


def game_running():
    if os.name != 'nt':
        return False
    out = subprocess.run(['tasklist'], capture_output=True, text=True, errors='replace').stdout.lower()
    return 'hla.exe' in out


# ------------------------------------------------------------ installing and removing
class Store:
    """What the tool has put into the game, and what was there before."""

    def __init__(self, game):
        self.game = game
        self.folder = os.path.join(game, STORE)
        self.path = os.path.join(self.folder, 'record.json')
        self.record = {'files': {}, 'records': {}}
        if os.path.exists(self.path):
            self.record = json.loads(read(self.path))

    def full(self, rel):
        return os.path.join(self.game, rel)

    def save(self):
        write(self.path, json.dumps(self.record, indent=1).encode())

    def install(self, files):
        for rel in files:
            if not ALLOWED.match(rel):
                raise SystemExit('refusing to write %s' % rel)
        for rel, data in files.items():
            had = os.path.exists(self.full(rel))
            if had:
                write(os.path.join(self.folder, 'backup', rel), read(self.full(rel)))
            self.record['files'][rel] = {'md5': md5(data), 'had': had}
        self.save()                                             # first, so a partial copy can be undone
        for rel, data in files.items():
            old = read(self.full(rel)) if os.path.exists(self.full(rel)) else None
            write(self.full(rel), data)
            if old is not None:                                 # tell the map's own record about the new contents
                self._tell(rel, md5(old), md5(data))
        self.save()

    def _swap(self, name, rel, old, new):
        """Change one "file": "checksum" entry of a map's own record, leaving every other byte as it was."""
        path = os.path.join(self.game, name)
        if not os.path.exists(path):
            return False
        data = read(path)
        entry = json.dumps(rel).encode() + b': "'
        if entry + old.encode() not in data:
            return False
        write(path, data.replace(entry + old.encode(), entry + new.encode()))
        return True

    def _tell(self, rel, old, new):
        for path in glob.glob(os.path.join(glob.escape(self.game), 'mapkit_*.json')):
            name = os.path.basename(path)
            if self._swap(name, rel, old, new):
                self.record['records'].setdefault(name, {})[rel] = [old, new]

    def remove(self):
        kept = {}
        for rel, info in self.record['files'].items():
            path, backup = self.full(rel), os.path.join(self.folder, 'backup', rel)
            current = md5(read(path)) if os.path.exists(path) else None
            original = md5(read(backup)) if info['had'] and os.path.exists(backup) else None
            if current is not None and current not in (info['md5'], original):
                kept[rel] = info                                # changed by someone else since: leave it
                continue
            if info['had']:
                write(path, read(backup))
                os.remove(backup)
            elif current is not None:
                os.remove(path)
        for name, changes in self.record['records'].items():
            for rel, (old, new) in changes.items():
                if rel not in kept:
                    self._swap(name, rel, new, old)
        if kept:
            self.record = {'files': kept, 'records': {}}
            self.save()
            print('left in place (changed since installing; their old contents are in %s\\backup):' % self.folder,
                  *kept, sep='\n  ')
            return
        if os.path.exists(self.path):
            os.remove(self.path)
        for folder, _, _ in sorted(os.walk(self.folder), key=lambda x: -len(x[0])):
            if not os.listdir(folder):
                os.rmdir(folder)
        self.record = {'files': {}, 'records': {}}


# ------------------------------------------------------------ the squares
def _with(ini, pos=None, hidden=False, park=None):
    if park is not None:
        # a hidden square still catches a squad that crosses it, so it is put where no squad can walk
        ini = _POS.sub(b'Pos %g %g' % tuple(park), ini, count=1)
    if pos is not None:
        ini = _POS.sub(b'Pos %g %g' % tuple(pos), ini, count=1)
        ini = _VISIBLE.sub(b'Visible 1', ini, count=1)
    if hidden:
        ini = _VISIBLE.sub(b'Visible 0\r\nForceHidden' if b'ForceHidden' not in ini else b'Visible 0', ini, count=1)
    return ini


def _numeric_pos(ini):
    m = _POS.search(ini)
    return bool(m) and m[1].strip().lower() != b'random'


def square_signs(game, scale):
    """The eight pictures of a place's square, resized.  Each is a few lines naming a piece of STRATMAP0.TGA and
    the size to draw it at.  The name under a square is drawn a whole square height below its middle, so a big
    square also pushes its name onto the square underneath."""
    with zipfile.ZipFile(os.path.join(game, 'Data', 'HardLife.zip')) as z:
        out = {}
        for k in range(8):
            text = z.read('BMP/HUD/E6_STRATMAP/NSECTOR%d.E6B' % k)
            out[PICTURES + 'NSECTOR%d.E6B' % k] = re.sub(rb'(?m)^Scale[ \t]+[\d.]+', b'Scale %g' % scale, text)
        return out


def sector_changes(game, table, hide):
    """({file: bytes}, squares placed, table places whose map is not installed, squares hidden)."""
    sectors = {}                                                # stem in lower case -> (stem, ini)
    for archive in ('HardLife.zip', 'HardLife_En.zip'):         # the later (translated) archive wins
        path = os.path.join(game, 'Data', archive)
        if not os.path.exists(path):
            continue
        with zipfile.ZipFile(path) as z:
            for n in z.namelist():
                m = re.match(r'(?i)worldini/sectors/([^/]+)\.ini$', n)
                if m:
                    sectors[m[1].lower()] = (m[1], z.read(n))
    for path in glob.glob(os.path.join(glob.escape(game), SECTORS, '*.ini')):
        stem = os.path.basename(path)[:-4]
        sectors[stem.lower()] = (stem, read(path))

    files, placed, missing, used = {}, [], [], set()
    for place in table.get('places', []):
        name = place.get('map')
        if not name:
            continue
        low, spot = name.lower(), place['at']
        visit = sectors.get('visit_' + low)
        own = sectors.get(low)
        random = sectors.get('random_' + low)
        if visit:
            stem, ini = visit
            files[SECTORS + stem + '.ini'] = _with(ini, spot)
        elif own and _numeric_pos(own[1]):
            stem, ini = own
            files[SECTORS + stem + '.ini'] = _with(ini, spot)
        elif (random or own) and os.path.exists(os.path.join(game, SECTORS, (random or own)[0] + '.ini.places')):
            source, ini = random or own
            stem = 'Visit_' + name
            ini = re.sub(rb'(?m)^Pos[ \t]+Random', b'Pos 1 1', ini)
            files[SECTORS + stem + '.ini'] = _with(ini, spot)
            files[SECTORS + stem + '.ini.places'] = read(os.path.join(game, SECTORS, source + '.ini.places'))
        else:
            missing.append('%s (%s)' % (place['id'], name))
            continue
        used.add(stem.lower())
        placed.append(place['id'])
    hidden = 0
    if hide:
        for low, (stem, ini) in sectors.items():
            if low not in used and _numeric_pos(ini) and not re.search(rb'(?m)^UnderGround', ini):
                files[SECTORS + stem + '.ini'] = _with(ini, hidden=True, park=table.get('park', [495, 5]))
                hidden += 1
    return files, placed, missing, hidden


# ------------------------------------------------------------ the pictures
def installed_size(game):
    path = os.path.join(game, PICTURES, 'MAP_DIFF.TGA')
    if not os.path.exists(path):
        return 2048
    head = read(path)[:32]
    return struct.unpack_from('<I', head, 16)[0] if head[:4] == b'DDS ' else struct.unpack_from('<H', head, 12)[0]


def pictures(table, t, size):
    paper = io.BytesIO()
    loading = draw.paper(table, t)
    paper.write(dds(loading.resize((792, 688)).crop((0, 0, 790, 687)), mips=1))     # the game's is DDS too
    return {PICTURES + 'MAP_DIFF.TGA': dds(draw.diffuse(table, t, size)),
            PICTURES + 'MAP_NORMALS.TGA': dds(draw.normals(t)),
            PICTURES + 'MAP_RANDS.TGA': dds(Image.new('RGB', (256, 256), (255, 255, 255))),
            PICTURES + 'FOW_INITIAL.TGA': dds(draw.fog(table, t), alpha=True),
            'Data/BMP/LOADSECTOR/STRATMAP/GLOBALMAP.JPG': paper.getvalue()}


def overlay(picture, table, points=None):
    """The picture with every square and its id, for checking a table by eye."""
    im = picture.convert('RGB')
    d = ImageDraw.Draw(im)
    s = im.width / 500
    for p in points or []:
        d.ellipse([p[0] * s - 2 * s / 4, p[1] * s - 2 * s / 4, p[0] * s + 2 * s / 4, p[1] * s + 2 * s / 4],
                  fill=(255, 220, 0))
    font = draw._font(max(10, int(2.6 * s)))
    for p in table.get('places', []):
        x, y = p['at'][0] * s, p['at'][1] * s
        r = 3.7 * s
        d.rectangle([x - r, y - r, x + r, y + r], outline=(0, 255, 255), width=max(1, int(s / 2)))
        d.text((x, y), p['id'], font=font, fill=(255, 255, 255), anchor='mm', stroke_width=2, stroke_fill=(0, 0, 0))
    return im


def main():
    ap = argparse.ArgumentParser(description='your own strategic world map (docs/WORLDMAP.md)')
    ap.add_argument('command', choices=('preview', 'install', 'remove', 'status'))
    ap.add_argument('table', nargs='?')
    ap.add_argument('--game', help='default: see kit/settings.py')
    ap.add_argument('--out', help='preview: folder for the pictures')
    ap.add_argument('--size', default='auto', choices=('auto', '2048', '4096'),
                    help='map picture size; auto keeps the size already installed (stock: 2048)')
    ap.add_argument('--keep-squares', action='store_true', help='leave the squares of the original country visible')
    args = ap.parse_args()
    if args.command in ('preview', 'install') and not args.table:
        ap.error('%s needs a table' % args.command)

    if args.command == 'preview':
        if not args.out:
            ap.error('preview needs --out')
        table = load_table(args.table)
        t = draw.terrain(table)
        os.makedirs(args.out, exist_ok=True)
        picture = draw.diffuse(table, t, 2048 if args.size == 'auto' else int(args.size))
        picture.save(os.path.join(args.out, 'map.png'))
        draw.paper(table, t).save(os.path.join(args.out, 'loading.png'))
        _, info = graph.build(table, t)
        overlay(picture, table, info['points']).save(os.path.join(args.out, 'squares.png'))
        print('wrote map.png, loading.png, squares.png to %s; %d travel points; unreached: %s'
              % (args.out, len(info['points']), ', '.join(info['unreached_places']) or 'none'))
        return

    game = os.path.abspath(settings.need(args.game, 'game'))
    if not os.path.isfile(os.path.join(game, 'Data', 'HardLife.zip')):
        raise SystemExit('no Data\\HardLife.zip under %s: this tool is for 7.62 Hard Life' % game)
    store = Store(game)
    if args.command == 'status':
        print('%d files installed' % len(store.record['files']) if store.record['files'] else 'no world map installed')
        print('installed map picture: %d pixels' % installed_size(game))
        for rel, info in store.record['files'].items():
            state = 'ok' if os.path.exists(store.full(rel)) and md5(read(store.full(rel))) == info['md5'] else 'CHANGED'
            print('  %-7s %s' % (state, rel))
        return
    if game_running():
        raise SystemExit('the game is running: close it first')
    if args.command == 'remove':
        if not store.record['files']:
            print('no world map installed')
            return
        store.remove()
        print('removed; the files that were there before are back')
        return

    table = load_table(args.table)
    if store.record['files']:                                   # start again from the game's own state
        previous = installed_size(game)
        store.remove()
        if store.record['files']:
            raise SystemExit('nothing installed: sort out the changed files above first')
        size = previous if args.size == 'auto' else int(args.size)
    else:
        size = installed_size(game) if args.size == 'auto' else int(args.size)
    print('painting at %d x %d' % (size, size))
    t = draw.terrain(table)
    data, info = graph.build(table, t)
    files = pictures(table, t, size)
    files['Data/WorldINI/TerrainPaths.grf'] = data
    squares, placed, missing, hidden = sector_changes(game, table, not args.keep_squares)
    files.update(squares)
    if table.get('square_scale'):
        files.update(square_signs(game, float(table['square_scale'])))
    store.install(files)
    print('installed: %d travel points, %d squares placed, %d other squares hidden' % (len(info['points']), len(placed),
                                                                                       hidden))
    if missing:
        print('no square for maps that are not installed yet (run this again after installing them):',
              ', '.join(missing))
    print('Start a new game to test: a squad saved on another map may not be able to move on this one.')
    print('Before rebuilding or reinstalling a level, run "remove", then "install" again afterwards.')


if __name__ == '__main__':
    main()
