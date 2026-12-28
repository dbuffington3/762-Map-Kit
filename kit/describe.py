"""Give installed maps their own world-map and journal descriptions.

python kit/describe.py <texts.json> --game <game dir> [--backup <dir>]

texts.json: {"locations": {map name: {"text": ...}}}.  Every sector file of the game whose Pack is that map name
gets the text as its Desc.  Run it after installing maps; installing a map again puts its old description back.
"""
import argparse
import glob
import hashlib
import json
import os
import re
import shutil

ap = argparse.ArgumentParser()
ap.add_argument('texts')
ap.add_argument('--game', required=True)
ap.add_argument('--backup')
args = ap.parse_args()
with open(args.texts, encoding='utf-8') as f:
    texts = {k.lower(): v['text'] for k, v in json.load(f)['locations'].items()}
def record_change(path, old, new):
    """The kit only removes or replaces files whose contents it knows: tell its records about the new text."""
    rel = os.path.relpath(path, args.game).replace(os.sep, '/').lower()
    for record in glob.glob(os.path.join(args.game, 'mapkit_*.json')):
        with open(record, encoding='utf-8') as f:
            held = json.load(f)
        if not isinstance(held, dict):
            continue
        keys = [k for k, v in held.items() if k.lower() == rel and v == hashlib.md5(old).hexdigest()]
        if keys:
            held.update({k: hashlib.md5(new).hexdigest() for k in keys})
            with open(record, 'w', encoding='utf-8') as f:
                json.dump(held, f, indent=1)


done = set()
for path in glob.glob(os.path.join(args.game, 'Data', 'WorldINI', 'Sectors', '*.ini')):
    with open(path, 'rb') as f:
        data = f.read().decode('cp1251')
    pack = re.search(r'(?m)^Pack\s+"([^"]*)"', data)
    if not pack or pack[1].lower() not in texts:
        continue
    text = texts[pack[1].lower()]
    if any(c in text for c in '"\\\r\n'):
        raise SystemExit('%s: a description holds no quotes, backslashes or line breaks' % pack[1])
    new = re.sub(r'(?m)^(Desc\s+)"[^"]*"', lambda m: m[1] + '"' + text + '"', data, count=1)
    if new != data:
        if args.backup:
            os.makedirs(args.backup, exist_ok=True)
            if not os.path.exists(os.path.join(args.backup, os.path.basename(path))):
                shutil.copy2(path, args.backup)
        with open(path, 'wb') as f:
            f.write(new.encode('cp1251'))
        record_change(path, data.encode('cp1251'), new.encode('cp1251'))
    done.add(pack[1].lower())
print('described %d of %d maps' % (len(done), len(texts)))
if set(texts) - done:
    print('not installed: %s' % ', '.join(sorted(set(texts) - done)))
