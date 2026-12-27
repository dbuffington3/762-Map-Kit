"""Package an installed map so that someone else can drop it into their game.

python kit/export.py layouts/village.json --game <game dir> --out examples/river-village [--questkit <dir>]

Run it after make_map.py --install and quest.py --install.  It writes <out>\\game (the files, laid out from the
game's root), <out>\\<folder name>.zip (the same, to extract into the game) and, with --questkit,
<out>\\quest-additions.e1p.txt (the script lines quest.py added, to read).  The README there is written by hand.

The quest files are the game's whole quest module with the map's additions, and whatever quest fixes were
installed with it.  A character's .ini is adapted from one of the game's.  Publishing those is the repository
owner's decision (AGENTS.md rule 2).
"""
import argparse
import difflib
import glob
import json
import os
import re
import shutil
import sys
import zipfile
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, '..', 'scripts')]
from azp_read import toc
from make_map import digest, read

MODULE = 'HardLife'
QUEST_FILES = ('gen', 'pht', 'cht', 'rht', 'rep')


def installed_files(game, name):
    """Paths, from the game's root, of everything the two installers added for this map."""
    files = {}
    for manifest in ('mapkit_%s.json' % name, 'mapkit_%s_game.json' % name):
        path = os.path.join(game, manifest)
        if os.path.exists(path):
            with open(path, encoding='utf-8') as f:
                files.update(json.load(f))
        elif not manifest.endswith('_game.json'):
            raise SystemExit('%s is not installed in that game: run make_map.py --install first' % name)
    for rel, known in files.items():
        if digest(os.path.join(game, rel)) != known:
            raise SystemExit('changed since it was installed: ' + rel)
    quests = ['Data/%s/Quests/%s.%s' % (MODULE.upper(), MODULE, e) for e in QUEST_FILES]
    present = [rel for rel in quests if os.path.exists(os.path.join(game, rel))]
    if os.path.exists(os.path.join(game, 'mapkit_%s_game.json' % name)) and len(present) != len(quests):
        raise SystemExit('quest files are missing: run quest.py --install first')
    return sorted(files) + present


def personal(path):
    """True if the file, or an entry of a level archive, names this computer's user."""
    user = os.environ.get('USERNAME', '')
    words = [r'[A-Za-z]:[\\/]Users[\\/]'] + ([re.escape(user)] if len(user) > 3 else [])
    pattern = re.compile('|'.join(words).encode(), re.I)
    blobs = [read(path)]
    if path.lower().endswith('.azp'):
        with open(path, 'rb') as f:
            for _, offset, stored, _ in toc(f):
                f.seek(offset)
                blobs.append(zlib.decompress(f.read(stored)))
    return any(pattern.search(b) or pattern.search(b.replace(b'\0', b'')) for b in blobs)


def write_zip(path, root, files):
    """Leaves an up-to-date zip alone, so that a repeat run adds nothing to the repository."""
    if os.path.exists(path):
        with zipfile.ZipFile(path) as z:
            if sorted(z.namelist()) == sorted(files) and all(z.read(n) == read(os.path.join(root, n)) for n in files):
                return False
    with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for name in sorted(files):
            z.write(os.path.join(root, name), name)
    return True


def additions(questkit, layout):
    """The lines quest.py added: pure insertions only, so no changed line of the game's script is copied."""
    work = os.path.join(questkit, 'work', 'out', 'mapkit')
    texts = [read(os.path.join(work, d, MODULE + '.e1p')).decode('latin-1').splitlines()
             for d in ('baseline', 'patched')]
    out = ['// What quest.py adds to the HardLife quest module for %s (decompiler syntax).'
           % layout.get('title', layout['name']),
           '// Generated from the map\'s layout file. This is an extract to read, not a file to compile:',
           '// the rest of the module is the game\'s own and is not included.']
    for tag, _, _, start, end in difflib.SequenceMatcher(None, *texts, autojunk=False).get_opcodes():
        if tag == 'insert':
            out += ['', '// ---- added at line %d of the compiled module ----' % (start + 1)] + texts[1][start:end]
    return '\r\n'.join(out) + '\r\n'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('layout')
    ap.add_argument('--game', help='default: see kit/settings.py')
    ap.add_argument('--out', required=True)
    ap.add_argument('--questkit', help='the questkit folder quest.py was run with')
    args = ap.parse_args()
    import settings
    args.game = settings.need(args.game, 'game')
    args.questkit = args.questkit or settings.get('questkit')
    with open(args.layout, encoding='utf-8') as f:
        layout = json.load(f)
    files = installed_files(args.game, layout['name'])
    bad = [rel for rel in files if personal(os.path.join(args.game, rel))]
    if bad:
        raise SystemExit('these name this computer\'s user; nothing was written:\n  ' + '\n  '.join(bad))
    root = os.path.join(args.out, 'game')
    shutil.rmtree(root, ignore_errors=True)
    for rel in files:
        os.makedirs(os.path.dirname(os.path.join(root, rel)), exist_ok=True)
        shutil.copyfile(os.path.join(args.game, rel), os.path.join(root, rel))
    zip_path = os.path.join(args.out, os.path.basename(os.path.abspath(args.out)) + '.zip')
    changed = write_zip(zip_path, root, files)
    print('%d files in %s; zip %s' % (len(files), root, 'written' if changed else 'already up to date'))
    if args.questkit:
        with open(os.path.join(args.out, 'quest-additions.e1p.txt'), 'w', encoding='utf-8', newline='') as f:
            f.write(additions(args.questkit, layout))


if __name__ == '__main__':
    main()
