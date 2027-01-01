"""Quest items of your own for 7.62 Hard Life: they go to the quest pocket, beside the dog tag.

    python kit/questitems.py items.json --install      (game closed; --remove takes them out again)
    python kit/questitems.py items.json --install --to <folder>    (try it: writes <folder>/Mods, not the game's)

items.json: [{"id": "MkKeepsake", "name": "Keepsake", "text": "...", "like": "Persfoto",
              "model": "art/keepsake.act", "picture": "art/keepsake_icon.png"}, ...]
"like" is any item of the game's whose inventory picture and 3D model to borrow.
"model" and "picture" are your own, paths relative to the json file; either may be left out or missing on disk, and
"like" then supplies it.  The model is a text DirectX .x file; its textures are .tga files beside it, named in it.
The picture is a PNG with a clear background, a multiple of 29 pixels each way (one pocket cell is 29 x 29).

A quest item is one listed in INI/ITEMS/KEYITEMS; its name and description come from ITEMINFO.  Mods replace
those files whole, so this writes a small mod of its own, loaded last: a copy of whichever files the game would
have used, with your entries added.  Run it again after changing your mod list or saving in an item editor.
The copies are the game's and your mods' data: keep them on your machine.

"use" is optional: a line for the item's right-click menu.  Choosing it raises the game's "USE Item" event.
With MAPKIT_TEST_JUMPS=1 the test item of testjumps.py is added too; without it the item is left out.
"""
import json
import os
import re
import struct
import sys
import zipfile
import zlib

import testjumps

GAME = os.environ.get('MAPKIT_GAME', r'C:\Program Files (x86)\Steam\steamapps\common\7.62 Hard Life')
MOD, MOD_ID, LANG = 'mapkit-items', 762000002, 'en'
FILES = ('KEYITEMS', 'ITEMINFO', 'ITEMSROTATION', 'ITEMLEVELS.INI')


def config(path, default):
    if not os.path.isfile(path):
        return default
    with open(path, encoding='utf-8-sig') as f:
        return json.load(f)


def mods():
    """{id: folder} of every mod on disk except ours."""
    places = [os.path.join(GAME, 'Mods'),
              os.path.join(os.path.dirname(os.path.dirname(GAME)), 'workshop', 'content', '306290')]
    found = {}
    for place in places:
        for name in os.listdir(place) if os.path.isdir(place) else []:
            path = os.path.join(place, name)
            if os.path.isdir(path) and name != MOD:
                info = config(os.path.join(path, 'modinfo.config'), {})
                found[info.get('steam_id') or (int(name) if name.isdigit() else 0)] = path
    return found


def from_zip(path, name):
    if not os.path.isfile(path):
        return None
    with zipfile.ZipFile(path) as z:
        for entry in z.namelist():
            if entry.replace('\\', '/').upper() == name.upper():
                return z.read(entry)


def current(name, enabled):
    """The bytes the game would use: the archives, then loose files, then each mod in load order."""
    data = os.path.join(GAME, 'Data')
    found = [from_zip(os.path.join(data, z), name) for z in ('HardLife.zip', 'HardLife_%s.zip' % LANG.title())]
    have = mods()
    for folder in [data] + [os.path.join(have[i], 'Data') for i in enabled if i in have]:
        loose = os.path.join(folder, name)
        if os.path.isfile(loose):
            with open(loose, 'rb') as f:
                found.append(f.read())
        if folder != data:
            for stem in ('Data', 'Language'):
                found.append(from_zip(os.path.join(os.path.dirname(folder), '%s_%s.zip' % (stem, LANG)), name))
    found = [b for b in found if b is not None]
    if not found:
        raise SystemExit('the game has no %s' % name)
    return found[-1]


def art(like, source):
    """(picture, model) of an item, from its block in KEYITEMS or ITEMS."""
    block = re.search(r'(?im)^"%s"[ \t]*\r?\n(?:(?![ \t]*\r?$).*\r?\n?){1,4}' % re.escape(like), source)
    picture = block and re.search(r'"([^"]+\.e5b)"', block.group(0))
    model = block and re.search(r'"(Items\\[^"]+\.act)"', block.group(0))
    if not (picture and model):
        raise SystemExit('the game has no item called %s to borrow a picture from' % like)
    return picture.group(1), model.group(1)


def png_to_tga(path):
    """(width, height, 32-bit TGA bytes) of an 8-bit RGBA PNG without interlacing."""
    with open(path, 'rb') as f:
        data = f.read()
    w, h, depth, colour, _, _, interlace = struct.unpack_from('>IIBBBBB', data, 16)
    if data[:8] != b'\x89PNG\r\n\x1a\n' or (depth, colour, interlace) != (8, 6, 0):
        raise SystemExit('%s: save the picture as an 8-bit PNG with transparency' % path)
    pos, packed = 8, b''
    while pos + 8 <= len(data):
        n, tag = struct.unpack_from('>I4s', data, pos)
        if tag == b'IDAT':
            packed += data[pos + 8:pos + 8 + n]
        pos += 12 + n
    raw, line, above, out = zlib.decompress(packed), w * 4, bytearray(w * 4), bytearray()
    for y in range(h):
        kind, row = raw[y * (line + 1)], bytearray(raw[y * (line + 1) + 1:(y + 1) * (line + 1)])
        for i in range(line):
            a, b, c = row[i - 4] if i >= 4 else 0, above[i], above[i - 4] if i >= 4 else 0
            if kind == 4:
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                row[i] = row[i] + (a if pa <= pb and pa <= pc else b if pb <= pc else c) & 255
            elif kind:
                row[i] = row[i] + (a if kind == 1 else b if kind == 2 else (a + b) // 2) & 255
        out += row
        above = row
    out[0::4], out[2::4] = out[2::4], out[0::4]                       # TGA is blue first; 0x28 = top row first
    return w, h, struct.pack('<BBBHHBHHHHBB', 0, 0, 2, 0, 0, 0, 0, 0, w, h, 32, 0x28) + bytes(out)


def own_art(item, base):
    """({path under the mod's Data: bytes}, picture name or None, model name or None) of the item's own art."""
    files, picture, model, stem = {}, None, None, item['id'].lower()
    path = os.path.join(base, item.get('picture') or '')
    if item.get('picture') and os.path.isfile(path):
        w, h, tga = png_to_tga(path)
        picture = stem + '.e5b'
        files['BMP/Items/%s.tga' % stem] = tga
        files['BMP/Items/%s' % picture] = ('MasterName "%s.tga"\r\nStartX 0\r\nStartY 0\r\nWidth %d\r\n'
                                           'Height %d\r\nScale 0.781250\r\n' % (stem, w, h)).encode('ascii')
    path = os.path.join(base, item.get('model') or '')
    if item.get('model') and os.path.isfile(path):
        with open(path, 'rb') as f:
            body = f.read()
        used = [t.decode('ascii') for t in re.findall(rb'TextureFilename\s*\{\s*"([^"]+)"', body)]
        textures = [os.path.join(os.path.dirname(path), t) for t in used]
        if all(os.path.isfile(t) for t in textures):
            model = 'Items\\%s.act' % stem
            files['Actors/Items/%s.act' % stem] = body
            for name, texture in zip(used, textures):
                with open(texture, 'rb') as f:
                    files['Media/Items/' + name] = f.read()
    return files, picture, model


def extend(name, raw, items, source, own=None):
    text = raw.decode('latin-1').rstrip('\r\n \t\x00')
    end = re.search(r'\r?\nEND$', text) if name != 'ITEMINFO' else None    # the lists stop at a line END
    if end:
        text = text[:end.start()].rstrip('\r\n \t')
    added = []
    for item in items:
        if re.search(r'(?im)^(ITEM\s+)?"%s"' % re.escape(item['id']), text):
            raise SystemExit('%s already has an item called %s' % (name, item['id']))
        if name == 'ITEMINFO':
            added.append('ITEM "%s"\r\nRealName "%s"\r\n%s\r\nEND' % (item['id'], item['name'], item['text']))
        elif name == 'KEYITEMS':
            picture, model = (own or {}).get(item['id'], (None, None))
            if not (picture and model):
                borrowed = art(item['like'], source)
                picture, model = picture or borrowed[0], model or borrowed[1]
            use = 'UseString  "%s"\r\n' % item['use'] if item.get('use') else ''
            added.append('"%s"\r\nNone  \r\n"%s" "%s"\r\n%s0 ' % (item['id'], picture, model, use))
        elif name == 'ITEMSROTATION':
            added.append('"%s"\r\nX  0 \r\nY  0 \r\nZ  0 ' % item['id'])
        else:
            added.append('"%s"0 0' % item['id'])
    joint = '\r\n' if name in ('ITEMSROTATION', 'ITEMLEVELS.INI') else '\r\n\r\n'
    text += joint + joint.join(added) + '\r\n' + ('\r\n\r\nEND  ' if end else '')
    return text.encode('latin-1')


def main(args):
    into = args[args.index('--to') + 1] if '--to' in args else GAME
    place = os.path.join(into, 'Mods', MOD)
    listing = os.path.join(into, 'Mods', 'global.config')
    listed = [i for i in config(os.path.join(GAME, 'Mods', 'global.config'), []) if i != MOD_ID]

    def save(path, value):
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(value, f, indent=1)

    if '--remove' in args:
        save(listing, listed)
        print('quest items: taken out of the mod list (%s is left on disk)' % place)
        return
    with open(args[0], encoding='utf-8') as f:
        items = json.load(f)
    if testjumps.on():
        items.append(testjumps.ITEM)
    source = current('INI/ITEMS/KEYITEMS', listed).decode('latin-1') + '\r\n\r\n' + \
        current('INI/ITEMS/ITEMS', listed).decode('latin-1')
    own, files = {}, {}
    for item in items:
        extra, picture, model = own_art(item, os.path.dirname(os.path.abspath(args[0])))
        own[item['id']] = picture, model
        files.update(extra)
        for key, got in (('picture', picture), ('model', model)):
            if item.get(key) and not got:
                print('quest items: %s has no %s of its own yet, borrowing from %s' % (item['id'], key, item['like']))
    made = {name: extend(name, current('INI/ITEMS/' + name, listed), items, source, own) for name in FILES}
    if '--install' not in args:
        print('quest items: %d checked, %d art files (not installed)' % (len(items), len(files)))
        return
    for name, raw in files.items():
        path = os.path.join(place, 'Data', *name.split('/'))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'wb') as f:
            f.write(raw)
    os.makedirs(os.path.join(place, 'Data', 'INI', 'ITEMS'), exist_ok=True)
    for name, raw in made.items():
        with open(os.path.join(place, 'Data', 'INI', 'ITEMS', name), 'wb') as f:
            f.write(raw)
    save(os.path.join(place, 'modinfo.config'), {'name': 'mapkit quest items', 'start_after': listed,
                                                'steam_id': MOD_ID, 'require_new_game': False})
    save(os.path.join(place, 'packinfo.config'), {'order': 101})
    if os.path.isfile(listing) and not os.path.isfile(listing + '.before_mapkit'):
        with open(listing, 'rb') as a, open(listing + '.before_mapkit', 'wb') as b:
            b.write(a.read())
    save(listing, listed + [MOD_ID])
    print('quest items: %d installed in %s' % (len(items), place))


if __name__ == '__main__':
    main(sys.argv[1:])
