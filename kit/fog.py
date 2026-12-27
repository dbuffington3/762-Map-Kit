"""Thin the game's distance haze, which hides the far side of large maps.

python fog.py [--game <game dir>] [--start 180] [--end 450] [--remove]

The haze is one setting for the whole game (INI\\ENVIRONMENT\\SKY.INI in HardLife.zip), so this changes every
map, not only the kit's.  A changed copy goes under Data\\, where the game reads it instead; --remove takes it
out again.  Restart the game afterwards.
"""
import argparse
import os
import re
import zipfile

from make_map import Installed

ENTRY = 'INI/ENVIRONMENT/SKY.INI'


def thinned(text, start, end):
    """text with the near fog running from start to end metres, and the static fog 120 and 100 further out."""
    for key, value in (('Start', start), ('End', end), ('StaticStart', start + 120), ('StaticEnd', end + 100)):
        text = re.sub(r'(?m)^(FOG\.%s\s+)\d+' % key, lambda m: m[1] + str(value), text)
    return text


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--game', help='default: see kit/settings.py')
    ap.add_argument('--start', type=int, default=180)
    ap.add_argument('--end', type=int, default=450)
    ap.add_argument('--remove', action='store_true')
    args = ap.parse_args()
    import settings
    game = settings.need(args.game, 'game')
    installed = Installed(game, 'fog')
    if args.remove:
        installed.remove()
        print('the game has its own haze again')
        return
    with zipfile.ZipFile(os.path.join(game, 'Data', 'HardLife.zip')) as z:
        names = {n.upper(): n for n in z.namelist()}
        text = z.read(names[ENTRY]).decode('cp1251')
    installed.add({'Data/' + ENTRY: thinned(text, args.start, args.end).encode('cp1251')})
    print('haze now runs from %d to %d m; restart the game' % (args.start, args.end))


if __name__ == '__main__':
    main()
