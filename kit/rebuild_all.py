"""Rebuild a whole campaign in one go: every map, then the quest script, then the world map.  Game closed throughout.

python kit/rebuild_all.py --game <game> --work <folder without spaces> [--jobs 6] [--world table.json --size 4096]
       [--fix <fix file> | --no-fixes] [--dossier dossier.json] [--retire old_map_name ...] [--dry-run] <layout.json> ...

The order matters and is why this exists: world map squares are removed before levels are rebuilt, maps that were
renamed are taken out under their old names (--retire), the quest script is compiled with exactly the maps that
built, and the squares go back last.  Quest files, sector files and the kit's records are copied to <work>/backup first.
"""
import argparse
import glob
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)


def running():
    out = subprocess.run(['tasklist'], capture_output=True, text=True).stdout.lower()
    return any(line.startswith('hla') for line in out.splitlines())


def backup(game, work):
    out = os.path.join(work, 'backup')
    n = 1
    while os.path.exists(out):                               # never write over an earlier backup
        n += 1
        out = os.path.join(work, 'backup%d' % n)
    for pattern in ('Data/HARDLIFE/Quests/*', 'Data/WorldINI/Sectors/*', 'mapkit_*.json'):
        for f in glob.glob(os.path.join(glob.escape(game), *pattern.split('/'))):
            if os.path.isfile(f):
                to = os.path.join(out, os.path.relpath(f, game))
                os.makedirs(os.path.dirname(to), exist_ok=True)
                shutil.copy2(f, to)
    print('backup:', out)
    return out


def retire(game, name):
    from make_map import Installed
    Installed(game, name + '_game').remove()
    Installed(game, name).remove()
    for f in glob.glob(os.path.join(glob.escape(game), 'Data', 'WorldINI', 'Sectors', '*.ini*')):
        stem = os.path.basename(f).split('.')[0].lower()
        if stem in (name.lower(), 'random_' + name.lower(), 'visit_' + name.lower()):
            os.remove(f)                                     # edited since it was installed: it is in the backup
    record = os.path.join(game, 'mapkit_%s.json' % name)
    if os.path.exists(record):
        os.remove(record)
    print('retired', name)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('layouts', nargs='+')
    ap.add_argument('--game', required=True)
    ap.add_argument('--work', required=True)
    ap.add_argument('--jobs', type=int, default=6)
    ap.add_argument('--world')
    ap.add_argument('--size', default='auto')
    ap.add_argument('--fix', action='append', default=[])
    ap.add_argument('--no-fixes', action='store_true')
    ap.add_argument('--dossier')
    ap.add_argument('--retire', nargs='*', default=[])
    ap.add_argument('--dry-run', action='store_true', help='print the steps and change nothing')
    args = ap.parse_args()

    def step(script, *more, check=True):
        cmd = [sys.executable, os.path.join(HERE, script)] + list(more)
        print('>', script, ' '.join(more) if len(more) < 12 else ' '.join(more[:8]) + ' ...', flush=True)
        if args.dry_run:
            return
        env = dict(os.environ, MAPKIT_GAME=args.game)
        code = subprocess.run(cmd, env=env).returncode
        if code and check:
            raise SystemExit('%s failed (%d); nothing after it was run' % (script, code))

    if not args.dry_run:
        if running():
            raise SystemExit('Close the game first.')
        os.makedirs(args.work, exist_ok=True)
        backup(args.game, args.work)
    if args.world:
        step('worldmap.py', 'remove', '--game', args.game, check=False)
    for name in args.retire:
        if args.dry_run:
            print('> retire', name)
        else:
            retire(args.game, name)
    logs = [os.path.join(args.work, os.path.splitext(os.path.basename(p))[0] + '.log') for p in args.layouts]
    if not args.dry_run:
        for log in logs:                                     # a full rebuild: last run's "done" does not count
            if os.path.exists(log):
                os.remove(log)
    step('build_all.py', '--game', args.game, '--work', args.work, '--jobs', str(args.jobs), *args.layouts, check=False)

    def done(log):
        if args.dry_run:
            return True
        with open(log, encoding='utf-8', errors='replace') as f:
            return f.read().rstrip().endswith('done')

    built = [p for p, log in zip(args.layouts, logs) if done(log)]
    failed = [p for p in args.layouts if p not in built]
    if not built:
        raise SystemExit('no map built')
    if not args.dry_run and running():
        raise SystemExit('The game was started during the builds; the quest script was not compiled.')
    fixes = [a for f in args.fix for a in ('--fix', f)] + (['--no-fixes'] if args.no_fixes else [])
    step('quest.py', *built, *fixes, '--install', '--drop')
    if args.dossier:
        step('describe.py', args.dossier, '--game', args.game, '--backup', os.path.join(args.work, 'described'))
    if args.world:
        step('worldmap.py', 'install', args.world, '--game', args.game, '--size', args.size)
    print('%d built, %d failed' % (len(built), len(failed)), *failed)


if __name__ == '__main__':
    main()
