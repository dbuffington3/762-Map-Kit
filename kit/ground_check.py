"""No bare earth in a rich district.

python kit/ground_check.py <layout.json> ...     ends "N map(s) fail", exit 1 when N is not 0

For each map of the affluent tier (kit/tiers.py), every ground texture it shows must be lawn, grass or paving: the
three of the ground blend, the flat and grass ground under them, and any paving piece or road strip.  Other tiers
are passed.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build                              # noqa: E402
import grounds                            # noqa: E402
import tiers                              # noqa: E402

BARE = ('sand', 'dirt', 'mud', 'earth', 'soil', 'rubble', 'gravel')


def check(layout):
    """Returns the faults, one string each ([] for a map that is not affluent)."""
    if tiers.tier_of(layout) != 'affluent':
        return []
    grounds.apply(layout)
    flat = dict(build.TEXTURES, **layout.get('textures', {}))
    used = [('blend_textures', t) for t in layout.get('blend_textures', build.BLEND)] if layout.get('blend', True) else []
    used += [('textures ' + k, flat[k]) for k in ('flat', 'grass')]
    used += [('paving', p.get('options', {}).get('surface', 'sidewalk'))
             for p in layout.get('place', []) if p['asset'] == 'paving']
    used += [('road surface', r['surface']) for r in layout.get('roads', []) if r.get('surface')]
    return sorted({'%s is bare ground: %s' % (where, t) for where, t in used if any(w in t for w in BARE)})


def main(paths):
    failed = 0
    for path in paths:
        with open(path, encoding='utf-8') as f:
            faults = check(json.load(f))
        failed += bool(faults)
        for line in faults:
            print('%s: %s' % (os.path.basename(path), line))
    print('%d map(s) fail' % failed)
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
