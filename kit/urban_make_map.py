"""make_map.py for layouts that use the urban prefabs: the same options, but the build stage is urban_build.py.

python kit/urban_make_map.py <layout.json> --game <game dir> --work <dir> [--view | --install]
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import make_map

_run = make_map.run


def run(command, show=None):
    command = [os.path.join(HERE, 'urban_build.py') if part == os.path.join(HERE, 'build.py') else part
               for part in command]
    return _run(command, show)


make_map.run = run

if __name__ == '__main__':
    make_map.main()
