"""Folders you set once instead of typing them in every session.

Looked for in this order: the command-line option, the environment variable, mapkit.ini in the kit's top folder.

    python kit/settings.py --game "<game folder>" --work C:/mapkit-work --questkit <762-Quest-Editor folder>
    python kit/settings.py                       shows what is in force and where it came from
"""
import argparse
import configparser
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INI = os.path.join(ROOT, 'mapkit.ini')
NAMES = {'game': 'MAPKIT_GAME', 'work': 'MAPKIT_WORK', 'questkit': 'MAPKIT_QUESTKIT', 'e5': 'MAPKIT_E5'}


def _saved():
    ini = configparser.ConfigParser(interpolation=None)
    ini.read(INI, encoding='utf-8-sig')
    return ini['mapkit'] if ini.has_section('mapkit') else {}


def found(name):
    """(folder, where it came from), or (None, None)."""
    if os.environ.get(NAMES[name]):
        return os.environ[NAMES[name]], NAMES[name]
    value = _saved().get(name, '').strip().strip('"\'')
    if value:
        value = os.path.expandvars(value)
        return os.path.normpath(os.path.join(ROOT, value)), 'mapkit.ini'
    return None, None


def get(name, default=None):
    return found(name)[0] or default


def need(value, name):
    """The command-line value if given, else the saved one; stops with advice if there is neither."""
    value = value or get(name)
    if not value:
        raise SystemExit('no %s folder: pass --%s, set %s, or save it once with: python kit/settings.py --%s <folder>'
                         % (name, name, NAMES[name], name))
    return value


def main():
    ap = argparse.ArgumentParser(description='show or save the folders the kit uses')
    for name in NAMES:
        ap.add_argument('--' + name)
    args = ap.parse_args()
    given = {n: os.path.abspath(getattr(args, n)) for n in NAMES if getattr(args, n)}
    if given:
        for name, value in given.items():
            if not os.path.isdir(value) and name != 'work':
                raise SystemExit('not a folder: %s' % value)
            if name == 'work' and ' ' in value:
                raise SystemExit('the level compiler cannot take paths with spaces: choose another --work')
        ini = configparser.ConfigParser(interpolation=None)
        ini['mapkit'] = dict(_saved(), **given)
        with open(INI, 'w', encoding='utf-8') as f:
            ini.write(f)
        print('saved', INI)
    for name in NAMES:
        value, source = found(name)
        print('%-9s %s' % (name, '%s   (%s)' % (value, source) if value else 'not set'))


if __name__ == '__main__':
    main()
