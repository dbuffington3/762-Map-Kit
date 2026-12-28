"""Build and install many maps, several at a time.

python kit/build_all.py --game <game> --work <folder without spaces> [--jobs 6] <layout.json> ...

Each map gets its own work folder and log under --work.  The level compiler and the install step take turns (see
make_map.game_lock).  A map whose log ends in "done" is skipped, so a stopped run can simply be started again.
Close the game first and leave it closed.
"""
import argparse
import concurrent.futures
import os
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))


def build(layout, args):
    name = os.path.splitext(os.path.basename(layout))[0]
    work, log = os.path.join(args.work, name), os.path.join(args.work, name + '.log')
    if os.path.exists(log):
        with open(log, encoding='utf-8', errors='replace') as f:
            if f.read().rstrip().endswith('done'):
                return name, 'already done', 0
    start = time.time()
    with open(log, 'w', encoding='utf-8') as f:
        code = subprocess.run([sys.executable, '-u', os.path.join(HERE, 'urban_make_map.py'), layout, '--game', args.game,
                               '--work', work, '--install'], stdout=f, stderr=subprocess.STDOUT).returncode
        if code == 0:
            f.write('done\n')
    if code == 0 and not args.keep:
        shutil.rmtree(work, ignore_errors=True)
    return name, 'ok' if code == 0 else 'FAILED (see %s)' % log, int(time.time() - start)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('layouts', nargs='+')
    ap.add_argument('--game', required=True)
    ap.add_argument('--work', required=True)
    ap.add_argument('--jobs', type=int, default=6)
    ap.add_argument('--keep', action='store_true', help='keep each work folder after a good build')
    args = ap.parse_args()
    args.work = os.path.abspath(args.work)
    os.makedirs(args.work, exist_ok=True)
    failed = 0
    with concurrent.futures.ThreadPoolExecutor(args.jobs) as pool:
        jobs = [pool.submit(build, layout, args) for layout in args.layouts]
        for i, job in enumerate(concurrent.futures.as_completed(jobs), 1):
            name, result, seconds = job.result()
            failed += result.startswith('FAILED')
            print('%d/%d %s: %s (%d s)' % (i, len(jobs), name, result, seconds), flush=True)
    print('finished; %d failed' % failed)
    sys.exit(1 if failed else 0)


if __name__ == '__main__':
    main()
