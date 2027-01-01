"""A brighter full moon: soft blue night light with shadows that show.

python moonlight.py [--game <game dir>] [--moon 2.5] [--ambient 1.5] [--remove]

The night's colours are one setting for the whole game (INI\\ENVIRONMENT\\LMSETTINGS.INI in HardLife.zip), so this
changes every map, not only the kit's.  A changed copy goes under Data\\, where the game reads it instead; --remove
takes it out again.  Restart the game afterwards.
"""
import argparse
import os
import re
import zipfile

from make_map import Installed

ENTRY = 'INI/ENVIRONMENT/LMSETTINGS.INI'
NIGHT = '14'                    # the sample with no sun; the hours after it run from it to sample 4


def brighter(text, moon, ambient):
    """text with the moon of samples 14 and 4 and the ambient light of sample 14 multiplied."""
    sample = None
    lines = text.split('\n')
    for k, line in enumerate(lines):
        words = line.split()
        if words[:1] == ['Sample']:
            sample = words[1]
        factor = (moon if words[:1] == ['Moon'] and sample in (NIGHT, '4') else
                  ambient if words[:1] == ['Ambient'] and sample == NIGHT else None)
        if factor:
            lines[k] = re.sub(r'\d+', lambda m: str(min(255, round(int(m[0]) * factor))), line)
    return '\n'.join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--game', help='default: see kit/settings.py')
    ap.add_argument('--moon', type=float, default=2.5)
    ap.add_argument('--ambient', type=float, default=1.5)
    ap.add_argument('--remove', action='store_true')
    args = ap.parse_args()
    import settings
    game = settings.need(args.game, 'game')
    installed = Installed(game, 'moonlight')
    if args.remove:
        installed.remove()
        print('the game has its own night again')
        return
    with zipfile.ZipFile(os.path.join(game, 'Data', 'HardLife.zip')) as z:
        names = {n.upper(): n for n in z.namelist()}
        text = z.read(names[ENTRY]).decode('cp1251')
    installed.add({'Data/' + ENTRY: brighter(text, args.moon, args.ambient).encode('cp1251')})
    print('moon x%g, night ambient x%g; restart the game' % (args.moon, args.ambient))


if __name__ == '__main__':
    main()
