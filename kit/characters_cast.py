"""A cast of named people: each one gets their own clothes (as in characters_uniforms.py) and their own face
(age, hair, beard, skin tone, lips, as in characters.py).

    python characters_cast.py make  --cast my_cast.json [--out folder]
    python characters_cast.py sheet --cast my_cast.json [--out folder] [--blender blender.exe] [--to sheet.jpg]
    python characters.py install --out <folder>      (and "remove")

The file is {"camos": {...}, "people": [{"id": "baker", "title": "The baker", "base": actor, "head": actor,
..clothes.., "age": true, "hair": "grey", "beard": "full", "tone": "tanned", "lips": "rose"}]}.
The person's model is mkc_p_<id>: name it in a layout's npc as "actor".  Everything made holds game art, so it
is for your own machine, never for a repository.
"""
import argparse
import json
import os
import re
import shutil

import numpy as np
from PIL import Image

import characters as c
import azp  # characters puts it on the path
import characters_uniforms as u
import settings

FEATURES = ('age', 'hair', 'beard', 'tone', 'lips')


def face(game, p, data_dir, cache):
    """Repaint the head of an already dressed person."""
    name = p['name']
    mon = os.path.join(data_dir, 'Actors', 'Monsters')
    source = game.parts(p['head'])[1]
    head = c.load(cache, game, c.Head, source)
    skin = head.rgb
    if p.get('tone'):
        skin = c.tone(skin, head.skin, c.TONES[p['tone']])
    if p.get('age'):
        skin = head.age(skin, 0.10 if head.woman else 0.17)
    if p.get('beard'):
        dark = head.rgb[head.hair]
        natural = np.median(dark, 0) if len(dark) > 20 else np.array(c.HAIR['dark brown'])
        skin = head.beard(skin, p['beard'], np.array(c.HAIR.get(p.get('hair'), np.minimum(natural, (80, 62, 52)))))
    if p.get('lips'):
        skin = head.lips(skin, p['lips'])
    if p.get('hair') == 'grey' and head.hairy:
        skin = c.salt_and_pepper(skin, head.hair)
        skin = c.salt_and_pepper(skin, head.brows, 0.25)
    elif p.get('hair') and head.hairy:
        skin = c.dye(skin, head.hair, c.HAIR[p['hair']])
        skin = c.dye(skin, head.brows, c.HAIR[p['hair']], 0.55)
    if np.abs(skin - head.rgb).max() < 3:
        return p
    tex, part = name + '_head.tga', name + '_Head'
    path = os.path.join(mon, p['head_part'] + '.azp')
    if os.path.exists(path):                        # make() already rewrote this head, without its hat
        a = azp.Azp(path)
        entries = {e[0]: a.read(e) for e in a.entries}
    else:
        entries = head.entries
    c.put(os.path.join(data_dir, 'Media', 'Actors', tex), c.dds(skin, game.texture(head.tex)))
    azp.write(os.path.join(mon, part + '.azp'), list(c.retexture(entries, head.tex, tex).items()))
    actor = azp.Azp(os.path.join(mon, name + '.azp'))
    own = {e[0]: actor.read(e) for e in actor.entries}
    for k in own:
        if k.upper() == 'ACTOR.ACT.DESCR':
            own[k] = re.sub(r'(?i)(COPYFROM\s+Head\s+)(?!\S*helmet)\S+', lambda m: m.group(1) + part,
                            own[k].decode('latin-1'), count=1).encode('latin-1')
    azp.write(os.path.join(mon, name + '.azp'), list(own.items()))
    return dict(p, head_part=part)


def make(game, spec, out_dir):
    data_dir = os.path.join(out_dir, 'Data')
    shutil.rmtree(data_dir, ignore_errors=True)
    shutil.rmtree(os.path.join(out_dir, 'camo'), ignore_errors=True)
    cache, done = {}, []
    for person in spec['people']:
        role = dict(person, faction='p', faction_title='Cast', name='%s_p_%s' % (c.PREFIX.rstrip('_'), person['id']))
        if len(role['name']) > 20 + len(c.PREFIX):
            raise SystemExit('id too long: %s' % person['id'])
        made = u.make(game, role, spec.get('camos', {}), data_dir, cache)
        if any(made.get(k) for k in FEATURES):
            made = face(game, made, data_dir, cache)
        done.append(made)
        print(' ', made['name'], made['title'])
    with open(os.path.join(out_dir, 'uniforms.json'), 'w', encoding='utf-8') as f:
        json.dump(done, f, indent=1)
    print('made %d people in %s' % (len(done), out_dir))


def sheet(game, spec, out_dir, blender, target, across=8):
    """The people in rows: uniforms.sheet draws a row per group, so group them in eights."""
    path = os.path.join(out_dir, 'uniforms.json')
    with open(path, encoding='utf-8') as f:
        people = json.load(f)
    rows = [dict(p, faction='r%d' % (i // across), faction_title='', title=p['title']) for i, p in enumerate(people)]
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(rows, f, indent=1)
    u.sheet(game, {'factions': {}, 'camos': {}}, out_dir, blender, target)


def main():
    ap = argparse.ArgumentParser(description='named people on the game\'s models')
    ap.add_argument('command', choices=('make', 'sheet'))
    ap.add_argument('--game')
    ap.add_argument('--cast', required=True)
    ap.add_argument('--out', help='default: <work folder>/cast')
    ap.add_argument('--blender')
    ap.add_argument('--to')
    args = ap.parse_args()
    game = c.Game(settings.need(args.game, 'game'))
    out = os.path.abspath(args.out or os.path.join(settings.get('work', '.'), 'cast'))
    if os.path.normcase(out).startswith(os.path.normcase(os.path.abspath(game.root))):
        raise SystemExit('--out must be outside the game folder: use "characters.py install"')
    with open(args.cast, encoding='utf-8-sig') as f:
        spec = json.load(f)
    if args.command == 'make':
        make(game, spec, out)
    else:
        sheet(game, spec, out, args.blender, args.to or os.path.join(out, 'cast.jpg'))


if __name__ == '__main__':
    main()
