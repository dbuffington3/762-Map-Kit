"""From a layout file to a playable level, in one step.

python make_map.py <layout.json> --game <game dir> --work <empty dir without spaces> [--view | --install]

Stages: build the source, lay out the light maps, compile with the game's own level compiler, bake sun,
moon and lamp light in Blender, pack.  --view copies the level in and opens the game's level viewer
(remove the copies with --remove).  The game must not be running.
"""
import argparse
import contextlib
import tempfile
import time
import glob
import hashlib
import json
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(HERE, '..', 'scripts')


@contextlib.contextmanager
def game_lock(game, wait=True):
    """One builder at a time may run the game's level compiler or write into the game; builds can run side by side
    up to that point.  The lock goes away by itself if its holder dies.  Gives False if wait is False and busy."""
    key = hashlib.md5(os.path.normcase(os.path.abspath(game)).encode()).hexdigest()[:8]
    with open(os.path.join(tempfile.gettempdir(), 'mapkit_%s.lock' % key), 'a+b') as f:
        held = os.name != 'nt'
        if os.name == 'nt':
            import msvcrt
            while not held:
                try:
                    f.seek(0)
                    msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
                    held = True
                except OSError:
                    if not wait:
                        break
                    time.sleep(1)
        try:
            yield held
        finally:
            if os.name == 'nt' and held:
                f.seek(0)
                msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)


@contextlib.contextmanager
def compiler(game):
    """A folder whose level compiler is free.  MAPKIT_COMPILERS names a folder of spare game copies (one
    sub-folder each, the exe renamed mkc<n>.exe), which compile side by side and do not need the game closed;
    without it, the game itself, one map at a time."""
    copies = os.environ.get('MAPKIT_COMPILERS')
    folders = sorted(glob.glob(os.path.join(glob.escape(copies), '*', 'mkc*.exe'))) if copies else []
    if not folders:
        with game_lock(game):
            yield game
        return
    while True:
        for exe in folders:
            with game_lock(os.path.dirname(exe), wait=False) as held:
                if held:
                    yield os.path.dirname(exe)
                    return
        time.sleep(1)


def run(command, show=None):
    done = subprocess.run(command, capture_output=True, text=True, errors='replace')
    lines = (done.stdout + done.stderr).splitlines()
    for line in lines if show is None else [l for l in lines if any(s in l for s in show)]:
        print('  ' + line[:200])
    if done.returncode or any('Traceback' in l for l in lines):
        print('\n'.join(lines[-30:]))
        raise SystemExit('failed: %s' % ' '.join(command))


def blender():
    found = sorted(glob.glob(r'C:\Program Files\Blender Foundation\Blender *\blender.exe'))
    path = os.environ.get('BLENDER') or (found[-1] if found else shutil.which('blender'))
    if not path:
        raise SystemExit('Blender not found: install it or set the BLENDER environment variable')
    return path


def digest(path):
    with open(path, 'rb') as f:
        return hashlib.md5(f.read()).hexdigest()


def sector_stem(name, battle):
    """File name (no .ini) of a map's sector.  The game only picks a sector for a fight if its settings file
    name contains "Random" (DecideOnRandomSector), so a battle map's has to."""
    return 'Random_' + name if battle else name


def rename_battle_files(game, name):
    """Give the sector files of a battle map installed by an earlier kit the name the game asks for."""
    installed, changed = Installed(game, name), False
    for suffix in ('.ini', '.ini.places'):
        old, new = ('Data/WorldINI/Sectors/%s%s' % (stem, suffix) for stem in (name, sector_stem(name, True)))
        if old not in installed.record or not os.path.exists(os.path.join(game, old)):
            continue
        if os.path.exists(os.path.join(game, new)):
            os.remove(os.path.join(game, old))                  # already rebuilt under the new name
            del installed.record[old]
        else:
            os.rename(os.path.join(game, old), os.path.join(game, new))
            installed.record[new] = installed.record.pop(old)
        changed = True
    if changed:
        installed.save()
    return os.path.exists(os.path.join(game, 'Data/WorldINI/Sectors/%s.ini' % sector_stem(name, True)))


class Installed:
    """What the kit has added to the game for one map.  Never overwrites or deletes anything else."""

    def __init__(self, game, name):
        self.game, self.path = game, os.path.join(game, 'mapkit_%s.json' % name)
        self.record = {}
        if os.path.exists(self.path):
            with open(self.path, encoding='utf-8') as f:
                self.record = json.load(f)

    def save(self):
        with open(self.path, 'w', encoding='utf-8') as f:
            json.dump(self.record, f, indent=1)

    def others(self):
        """Files (lower case) that other maps' records also hold: textures two ported maps share."""
        held = set()
        for path in glob.glob(os.path.join(glob.escape(self.game), 'mapkit_*.json')):
            if os.path.normcase(path) == os.path.normcase(self.path):
                continue
            with open(path, encoding='utf-8') as f:
                record = json.load(f)
            if isinstance(record, dict):
                held.update(k.lower() for k in record if '/' in k)
        return held

    def records(self):
        """{record path: record} of the other maps installed by the kit."""
        found = {}
        for path in glob.glob(os.path.join(glob.escape(self.game), 'mapkit_*.json')):
            if os.path.normcase(path) == os.path.normcase(self.path):
                continue
            with open(path, encoding='utf-8') as f:
                record = json.load(f)
            if isinstance(record, dict):
                found[path] = record
        return found

    def add(self, files):
        """files: {path inside the game folder: bytes}"""
        others = self.records()
        ours = {}                                    # file -> the contents some map of the kit installed
        for record in others.values():
            for k, v in record.items():
                if '/' in k:
                    ours.setdefault(k.lower(), set()).add(v)
        blocked = [rel for rel in files if os.path.exists(os.path.join(self.game, rel))
                   and self.record.get(rel) != digest(os.path.join(self.game, rel))
                   and digest(os.path.join(self.game, rel)) not in ours.get(rel.lower(), ())
                   # an identical file another map already put there is shared, whatever its record says
                   and not (rel.lower() in ours and digest(os.path.join(self.game, rel))
                            == hashlib.md5(files[rel]).hexdigest())]
        if blocked:
            raise SystemExit('these exist and were not put there by the kit (or changed since); nothing was changed:\n  '
                             + '\n  '.join(blocked))
        self.record.update({rel: hashlib.md5(data).hexdigest() for rel, data in files.items()})
        self.save()                                             # first, so a partial copy is still known
        new = {rel.lower(): hashlib.md5(data).hexdigest() for rel, data in files.items()}
        for path, record in others.items():                     # shared files now hold this map's version
            changed = {k: new[k.lower()] for k, v in record.items() if k.lower() in new and v != new[k.lower()]}
            if changed:
                record.update(changed)
                with open(path, 'w', encoding='utf-8') as f:
                    json.dump(record, f, indent=1)
        for rel, data in files.items():
            os.makedirs(os.path.dirname(os.path.join(self.game, rel)), exist_ok=True)
            with open(os.path.join(self.game, rel), 'wb') as f:
                f.write(data)

    def remove(self):
        kept, held = {}, self.others()
        for rel, known in self.record.items():
            if rel.lower() in held:
                continue
            path = os.path.join(self.game, rel)
            if os.path.exists(path):
                if digest(path) == known:
                    os.remove(path)
                else:
                    kept[rel] = known
        folders = {os.path.dirname(os.path.join(self.game, rel)) for rel in self.record}
        for folder in folders:
            if os.path.isdir(folder) and not os.listdir(folder) and 'mk_' in os.path.basename(folder).lower():
                os.rmdir(folder)
        self.record = kept
        if kept:
            self.save()
            print('left in place (changed since):', *kept, sep='\n  ')
        elif os.path.exists(self.path):
            os.remove(self.path)


# layout 'battle_places' key -> the line the game reads; 'attack' places are where an ambushed squad starts
KINDS = {'guard': 'GuardPlace', 'sniper': 'SniperPlace', 'machinegunner': 'MachinegunnerPlace',
         'commander': 'CommanderPlace', 'defend': 'DefendPlace', 'skirmish': 'SkirmishPlace'}


def battle_text(spots, patrols, cx, cz):
    out, attack = [], 0
    for kind, (x, y, z) in spots:
        face = 'LookAt  %g %g %g \r\n' % (cx, y, cz)
        if kind == 'attack':
            attack += 1
            out.append('Place  "AttackPlace%d"%g %g %g \r\nRadius  4 \r\n%s' % (attack, x, y, z, face))
        else:
            out.append('%s  %g %g %g \r\nRadius  1 \r\n%s' % (KINDS[kind], x, y, z, face))
    for name, nodes in patrols:
        out.append('PatrolPath  \r\nName  "%s"\r\nNodeCount  %d \r\n' % (name, len(nodes))
                   + ''.join('%g %g %g \r\n' % tuple(n) for n in nodes))
    return ''.join(out)


def sector_files(layout, places, pos, named=None, extra=None, exits=None):
    """The world-map sector: its description and its entry, exit and vehicle places."""
    title = layout.get('title', layout['name'])
    # pos None: a battle map, hidden, that the game picks when a patrol catches the squad
    ini = 'Sector\r\nName "%s"\r\nPack "%s"\r\nDesc "%s"\r\nPos %s\r\nVisible %d\r\n' % (
        title, layout['name'], layout.get('description', title), '%g %g' % tuple(pos) if pos else 'Random', bool(pos))
    cx, cz = sum(p[0] for p in places) / len(places), sum(p[2] for p in places) / len(places)
    out = ['Place  "entry"%g %g %g \r\nRadius  2 \r\nLookAt  %g %g %g \r\n' % (x, y, z, cx, y, cz) for x, y, z in places]
    out += ['ExitPlace  %g %g %g \r\nRadius  3 \r\n' % tuple(p) for p in exits or places]
    for x, y, z in places:
        ax, az = (7, 0) if abs(z - cz) > abs(x - cx) else (0, 7)
        out.append('CarPlace  %g %g %g \r\nRadius  3 \r\nLookAt  %g %g %g \r\n' % (
            x + ax, y, z + az, x + 2 * ax, y, z + 2 * az))
    for spot, (x, y, z) in (named or {}).items():              # where characters and enemies stand
        out.append('Place  "%s"%g %g %g \r\nRadius  2 \r\nLookAt  %g %g %g \r\n' % (spot, x, y, z, cx, y, cz))
    if extra:
        out.append(battle_text(extra['spots'], extra['patrols'], cx, cz))
    marks = layout.get('map_places') or []      # [x, z, width, depth, name]: named on the minimap under the mouse
    if marks:
        edge = layout.get('size', 96) / 2 + 8   # as build.py draws it
        scale = 512 / (2 * edge)                # the minimap picture, north at the top
        ini += 'MapPlaces\r\nCount %d\r\n' % len(marks) + ''.join(
            'Rect %d %d %d %d Hint "%s"\r\n' % ((x - w / 2 + edge) * scale, (edge - z - d / 2) * scale,
                                                 w * scale, d * scale, name) for x, z, w, d, name in marks)
    # the trailing "END  " matters: without it the game loops forever loading the world map
    return ini.encode('cp1251'), (''.join(out) + 'END  ').encode('cp1251')


def read(path):
    with open(path, 'rb') as f:
        return f.read()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('layout')
    ap.add_argument('--game', help='default: see kit/settings.py')
    ap.add_argument('--work', help='default: see kit/settings.py')
    ap.add_argument('--view', action='store_true')
    ap.add_argument('--install', action='store_true', help='copy the level and its textures into the game')
    ap.add_argument('--remove', action='store_true', help='take this level out of the game again')
    ap.add_argument('--sector', nargs=2, type=float, metavar=('X', 'Y'),
                    help='with --install: also add a world-map square at this position')
    ap.add_argument('--mesh', help='build from this .glb (and its .mesh.json) instead of the layout\'s own geometry')
    ap.add_argument('--save-mesh', action='store_true', help='copy the geometry to meshes\\<name>.glb for editing')
    args = ap.parse_args()
    import safehouse
    import settings
    args.game = settings.need(args.game, 'game')
    with open(args.layout, encoding='utf-8') as f:
        layout = json.load(f)
    name = layout['name']
    os.environ['MAPKIT_GAME'] = os.path.abspath(args.game)     # for the game's own vehicle models
    installed = Installed(args.game, name)
    if args.remove:
        installed.remove()
        print('removed', name)
        return
    if not shutil.which('pwsh'):
        raise SystemExit('PowerShell 7 (pwsh) is needed and was not found; Windows PowerShell 5 is not enough. '
                         'Install it with: winget install Microsoft.PowerShell   then open a new terminal.')
    args.work = settings.need(args.work, 'work')
    if ' ' in os.path.abspath(args.work):
        raise SystemExit('the level compiler cannot take paths with spaces: choose another --work')
    work = os.path.abspath(args.work)
    src, out, pack = (os.path.join(work, d) for d in ('src', 'out', 'pack'))
    for folder in (src, out, pack, os.path.join(work, 'media'), os.path.join(work, 'textures')):
        shutil.rmtree(folder, ignore_errors=True)
    os.makedirs(out)
    os.makedirs(pack)
    print('build');    run([sys.executable, os.path.join(HERE, 'e5port.py' if layout.get('e5') else 'build.py'), args.layout, work]
                         + ([os.path.abspath(args.mesh)] if args.mesh else []))
    if args.save_mesh:
        folder = os.path.join(HERE, '..', 'meshes')
        os.makedirs(folder, exist_ok=True)
        for suffix in ('.glb', '.mesh.json'):
            shutil.copyfile(os.path.join(work, name + suffix), os.path.join(folder, name + suffix))
        print('saved meshes\\%s.glb' % name)
    print('light map layout');    run([sys.executable, os.path.join(HERE, 'lightmap.py'), src])
    print('compile')
    with compiler(args.game) as folder:
        run(['pwsh', '-NoProfile', '-File', os.path.join(SCRIPTS, 'compile_level.ps1'), '-Game', folder,
             '-Source', src, '-Out', out, '-TimeoutSeconds', '5400'], show=['rror'])     # large maps are slow
    print('bake')
    run([blender(), '--background', '--factory-startup', '--python', os.path.join(HERE, 'bake.py'), '--', src, out],
        show=['baked', 'Error'])
    print('pack')
    donor = os.path.join(args.game, 'Data', 'Media.pack', 'Test_level.azp')
    run([sys.executable, os.path.join(SCRIPTS, 'pack_level.py'), out, os.path.join(pack, name), donor], show=['rror'])
    if args.view or args.install:
        files = {}
        for suffix in ('.azp', '_geom.mesh', '_phys.mesh'):
            data = read(os.path.join(pack, name + suffix))
            files['Data/Media.pack/' + name + suffix] = data             # what the game loads
            files['Media.pack/' + name + suffix] = data                  # what -levelview loads
        for path in glob.glob(os.path.join(glob.escape(work), 'media', name, '*')):
            files['Data/Media/%s/%s' % (name, os.path.basename(path))] = read(path)
        import texpack
        pack_them, ours = texpack.wanted(layout), texpack.installed(args.game)
        for path in glob.glob(os.path.join(glob.escape(work), 'textures', '*')):   # a ported level's own textures
            rel, data = texpack.for_game('Data/Media/%s' % os.path.basename(path), read(path), args.game, pack_them, ours)
            files[rel] = data
        for box in {i['options']['box'].upper() for i in layout.get('place', [])
                    if i['asset'] == 'stash_crate' and i.get('options', {}).get('box')}:      # empty to start with
            files['Data/SHOPINI/%s.INI' % box] = b'Name  "Crate"\r\nType  1 \r\nEND\r\n'
        files.update(safehouse.shop_files(layout, args.game))
        game = layout.get('game', {})
        pos = None if game.get('battle') else (args.sector or game.get('world'))
        if args.install and (pos or game.get('battle')):
            with open(os.path.join(work, 'places.json'), encoding='utf-8') as f, \
                    open(os.path.join(work, 'named.json'), encoding='utf-8') as g, \
                    open(os.path.join(work, 'spots.json'), encoding='utf-8') as h, \
                    open(os.path.join(work, 'exits.json'), encoding='utf-8') as i:
                ini, places = sector_files(layout, json.load(f), pos, json.load(g), json.load(h), json.load(i))
            edited = os.path.splitext(args.layout)[0] + '.places'
            if os.path.exists(edited):                  # saved by the sector editor: it wins
                places = read(edited)
            stem = sector_stem(name, game.get('battle'))
            files['Data/WorldINI/Sectors/%s.ini' % stem] = ini
            files['Data/WorldINI/Sectors/%s.ini.places' % stem] = places
        with game_lock(args.game):
            installed.add(files)
            if game.get('battle'):
                rename_battle_files(args.game, name)            # clears files under the old name
        print('copied %d files into the game' % len(files))
    if args.view:
        run(['pwsh', '-NoProfile', '-File', os.path.join(SCRIPTS, 'view_level.ps1'), '-Game', args.game, '-Level', name,
             '-Wait', '12', '-Keep'])


if __name__ == '__main__':
    main()
