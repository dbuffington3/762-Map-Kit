"""Put a built level into the game, or take it out again.

usage: install_map.py install   <game dir> <build dir> [--pos X Y]
       install_map.py uninstall <game dir>

<build dir> holds pack\\ (from pack_level.py) and textures\\ (from shanty.py).
Only new, loose files are added. A file that exists and was not installed by this script is never
overwritten, and uninstall leaves files that changed since they were installed.
"""
import argparse, glob, hashlib, json, os, subprocess, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

LEVEL, SECTOR = 'mapkit_shanty', 'Shanty'
MANIFEST = 'mapkit_installed.json'


def md5(data):
    return hashlib.md5(data).hexdigest()


def read(path):
    with open(path, 'rb') as f:
        return f.read()


def refuse_if_running():
    out = subprocess.run(['tasklist', '/FO', 'CSV', '/NH'], capture_output=True, text=True, errors='replace').stdout
    if any(line.upper().startswith('"HLA') and '.EXE' in line.upper() for line in out.splitlines()):
        sys.exit('close the game first; nothing was changed')


def sector_files(x, y):
    """(Shanty.ini, Shanty.ini.places): an entry, exit and car place in the middle of each side."""
    import shanty
    ini = ('Sector\r\nName "Shanty Town"\r\nPack "%s"\r\n'
           'Desc "A crowded shanty town on three levels. Close quarters."\r\nPos %g %g\r\nVisible 1\r\n' % (LEVEL, x, y))
    edge, ground = shanty.HALF + 4, shanty.GROUND
    spots = [(shanty.CX + dx * edge, ground + shanty.height(dx * edge, dz * edge), shanty.CZ + dz * edge)
             for dx, dz in ((0, -1), (1, 0), (0, 1), (-1, 0))]
    out = ['Place  "entry"%g %g %g \r\nRadius  2 \r\nLookAt  %g %g %g \r\n' % (
        px, ground, pz, shanty.CX, ground, shanty.CZ) for px, _, pz in spots]
    out += ['ExitPlace  %g %g %g \r\nRadius  3 \r\n' % p for p in spots]
    for px, py, pz in spots:
        ax, az = (8, 0) if px == shanty.CX else (0, 8)
        out.append('CarPlace  %g %g %g \r\nRadius  3 \r\nLookAt  %g %g %g \r\n' % (
            px + ax, py, pz + az, px + 2 * ax, py, pz + 2 * az))
    # the trailing "END  " is essential: without it the game loops forever loading the world map
    return ini.encode('cp1251'), (''.join(out) + 'END  ').encode('cp1251')


def plan(build, x, y):
    """{path inside the game folder: bytes}"""
    files = {}
    for name in (LEVEL + '.azp', LEVEL + '_geom.mesh', LEVEL + '_phys.mesh'):
        data = read(os.path.join(build, 'pack', name))
        files['Data/Media.pack/' + name] = data          # what the game loads
        files['Media.pack/' + name] = data               # what -levelview loads
    textures = glob.glob(os.path.join(glob.escape(build), 'textures', '*.dds'))
    if not textures:
        sys.exit('no textures in %s' % os.path.join(build, 'textures'))
    for path in textures:
        files['Data/Media/' + os.path.basename(path)] = read(path)
    ini, places = sector_files(x, y)
    files['Data/WorldINI/Sectors/%s.ini' % SECTOR] = ini
    files['Data/WorldINI/Sectors/%s.ini.places' % SECTOR] = places
    return files


def load_manifest(game):
    path = os.path.join(game, MANIFEST)
    return json.loads(read(path)) if os.path.exists(path) else {}


def install(game, build, x, y):
    files, record = plan(build, x, y), load_manifest(game)
    in_the_way = [rel for rel in files
                  if os.path.exists(os.path.join(game, rel)) and record.get(rel) != md5(read(os.path.join(game, rel)))]
    if in_the_way:
        sys.exit('these files exist and were not installed by this script (or changed since):\n  '
                 + '\n  '.join(in_the_way) + '\nnothing was changed')
    record.update({rel: md5(data) for rel, data in files.items()})
    with open(os.path.join(game, MANIFEST), 'w', encoding='utf-8') as f:     # first, so a partial copy is known
        json.dump(record, f, indent=1)
    for rel, data in files.items():
        path = os.path.join(game, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'wb') as f:
            f.write(data)
    print('installed %d files; world map position %g %g' % (len(files), x, y))


def uninstall(game):
    record, kept = load_manifest(game), {}
    for rel, digest in record.items():
        path = os.path.join(game, rel)
        if not os.path.exists(path):
            continue
        if md5(read(path)) == digest:
            os.remove(path)
        else:
            kept[rel] = digest
    path = os.path.join(game, MANIFEST)
    if kept:
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(kept, f, indent=1)
        print('left in place (changed since install):', *kept, sep='\n  ')
    elif os.path.exists(path):
        os.remove(path)
    print('removed %d files' % (len(record) - len(kept)))


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('action', choices=('install', 'uninstall'))
    ap.add_argument('game')
    ap.add_argument('build', nargs='?')
    ap.add_argument('--pos', nargs=2, type=float, default=(429.0, 315.0), metavar=('X', 'Y'))
    a = ap.parse_args()
    if not os.path.isfile(os.path.join(a.game, 'HLA.exe')):
        sys.exit('no HLA.exe in %s' % a.game)
    refuse_if_running()
    if a.action == 'uninstall':
        uninstall(a.game)
    elif not a.build:
        sys.exit('install needs the build folder')
    else:
        install(a.game, a.build, *a.pos)
