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
import urban_props_scene                  # noqa: F401  (story props, the border block)
import zlib

import urban_textures
import texture_cache
import build


def main(layout_path, work, edited=None):
    with open(layout_path, encoding='utf-8') as f:
        layout = json.load(f)
    import urban_textures_art
    urban_textures_art.DIRT = int(layout.get('dirt', 1))            # before any texture is painted
    urban_textures_art.VARY = 'set%d' % (zlib.crc32(layout.get('name', '').encode()) % 6) \
        if layout.get('game', {}).get('battle') else None
    dirt = urban_textures_art.DIRT
    urban_textures_art.MAP = layout.get('name')
    for key, suffix in (('signs', '_%s_d%d_n%d' % (urban_textures_art.VARY or 'own', dirt, len(urban_textures_art.SIGNS))), ('graffiti', '_d%d' % dirt)):
        old, new = urban_textures.NAMES[key], urban_textures.NAMES[key].split('~')[0] + suffix
        urban_textures.MAKERS[new] = urban_textures.textures.MAKERS[new] = urban_textures.MAKERS[old]
        urban_textures.NAMES[key] = new
    # the names and the wear above must be in place first: build() paints the textures it uses
    build.build(layout_path, work, edited)
    named = [r.get('surface') for r in layout.get('roads', [])] + layout.get('blend_textures', []) \
        + layout.get('hill_textures', [])
    for name in sorted(set(named) & set(urban_textures.MAKERS)):
        build.put(os.path.join(work, 'textures'), name + '.tga', texture_cache.paint(name))
    missing = sorted({n for n in named if n and 'mku' in n} - set(urban_textures.MAKERS))
    if missing:
        raise SystemExit('the layout names urban textures that do not exist: %s' % missing)


if __name__ == '__main__':
    main(*sys.argv[1:4])
