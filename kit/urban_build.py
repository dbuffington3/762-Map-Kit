"""build.py for layouts that use the urban prefabs and textures (which it registers first).

python kit/urban_build.py <layout.json> <work dir> [<edited.glb>]

Also writes the urban textures a layout names in "roads[].surface", "blend_textures" or "hill_textures", which
build.py alone does not copy.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import urban_prefabs                      # noqa: F401  (registers the prefabs)
import urban_textures
import build


def main(layout_path, work, edited=None):
    build.build(layout_path, work, edited)
    with open(layout_path, encoding='utf-8') as f:
        layout = json.load(f)
    named = [r.get('surface') for r in layout.get('roads', [])] + layout.get('blend_textures', []) \
        + layout.get('hill_textures', [])
    for name in sorted(set(named) & set(urban_textures.MAKERS)):
        build.put(os.path.join(work, 'textures'), name + '.tga', urban_textures.MAKERS[name]())
    missing = sorted({n for n in named if n and 'mku' in n} - set(urban_textures.MAKERS))
    if missing:
        raise SystemExit('the layout names urban textures that do not exist: %s' % missing)


if __name__ == '__main__':
    main(*sys.argv[1:4])
