"""The sector editor: move fighters' positions, entry points and patrol routes on a map in the browser.

python kit/editor.py --game "<game>" [--port 8765] [--no-browser]

Works on every sector with a level in the game folder.  It writes only loose files under
Data\\WorldINI, keeps what was there before so that Revert can put it back, and for the kit's own maps also
saves layouts\\<name>.places so that a rebuild keeps the work.
"""
import argparse
import base64
import glob
import hashlib
import json
import os
import re
import sys
import threading
import webbrowser
import zipfile
import zlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE, os.path.join(ROOT, 'scripts')]
import battlelist
import mapview
import places
from azp_read import toc
from build import CX, CZ

SECTORS = 'Data/WorldINI/Sectors/'
RECORD = 'mapkit_editor.json'


class Game:
    def __init__(self, path):
        self.path = os.path.abspath(path)
        archive = os.path.join(self.path, 'Data', 'HardLife.zip')
        if not os.path.isfile(archive):
            raise SystemExit('no Data\\HardLife.zip under %s: is that the game folder?' % self.path)
        self.zip = zipfile.ZipFile(archive)
        self.zipped = {n.lower(): n for n in self.zip.namelist()}
        self.lock = threading.Lock()
        self.pictures = {}

    def full(self, rel):
        return os.path.join(self.path, rel)

    def read(self, rel):
        """A game file: the loose one if there is one, else the archive's."""
        if os.path.exists(self.full(rel)):
            with open(self.full(rel), 'rb') as f:
                return f.read()
        name = self.zipped.get(rel.lower()[len('data/'):])
        return self.zip.read(name) if name else None

    def record(self):
        if os.path.exists(self.full(RECORD)):
            with open(self.full(RECORD), encoding='utf-8') as f:
                return json.load(f)
        return {}

    # ------------------------------------------------------------ what there is
    def layouts(self):
        out = {}
        for path in glob.glob(os.path.join(ROOT, 'layouts', '*.json')):
            with open(path, encoding='utf-8') as f:
                out[json.load(f)['name'].lower()] = path
        return out

    def sectors(self):
        stems = {os.path.basename(n)[:-4] for n in self.zipped if re.match(r'worldini/sectors/[^/]+\.ini$', n)}
        stems |= {os.path.basename(p)[:-4].lower() for p in glob.glob(os.path.join(glob.escape(self.full(SECTORS)), '*.ini'))}
        layouts, record, out = self.layouts(), self.record(), []
        for stem in sorted(stems):
            data = self.read(SECTORS + stem + '.ini')
            if data is None:
                continue
            text = data.decode('cp1251', 'replace')
            title = re.search(r'^\s*Name\s+"([^"]*)"', text, re.M)
            pack = re.search(r'^\s*Pack\s+"([^"]*)"', text, re.M)
            if not pack or not os.path.isfile(self.full('Data/Media.pack/%s_geom.mesh' % pack[1])):
                continue
            out.append({'id': stem, 'title': title[1] if title else stem, 'pack': pack[1],
                        'ours': pack[1].lower() in layouts, 'edited': SECTORS + stem + '.ini.places' in record,
                        'battle': bool(re.search(r'^\s*Pos\s+Random', text, re.M))})
        return out

    def sector(self, stem):
        found = next((s for s in self.sectors() if s['id'] == stem), None)
        if not found:
            raise ValueError('no such sector')
        return found

    # ------------------------------------------------------------ one sector
    def marks(self, pack):
        path = self.full('Data/Media.pack/%s.azp' % pack)
        with open(path, 'rb') as f:
            for name, offset, stored, _ in toc(f):
                if name.upper() == 'MARKS.CP':
                    f.seek(offset)
                    return mapview.nav_points(zlib.decompress(f.read(stored)))
        return []

    def picture(self, stem):
        pack = self.sector(stem)['pack']
        with self.lock:
            path = self.full('Data/Media.pack/%s_geom.mesh' % pack)
            key = (pack.lower(), os.path.getmtime(path))
            if key not in self.pictures:
                with open(path, 'rb') as f:
                    geometry = f.read()
                points = self.marks(pack)
                if points:
                    xs, zs = [p[0] for p in points], [p[2] for p in points]
                else:
                    boxes = [m['bbox'] for m in mapview.meshes(geometry) if m['bbox'][3] - m['bbox'][0] < 900]
                    xs, zs = [v for b in boxes for v in (b[0], b[3])], [v for b in boxes for v in (b[2], b[5])]
                box = (min(xs) - 6, max(xs) + 6, min(zs) - 6, max(zs) + 6)
                image, mapping = mapview.render(geometry, box, 1400, mapview.FOLIAGE)
                mapping.update(width=image[0], height=image[1])
                self.pictures[key] = (mapview.png(*image), mapping, points)
            return self.pictures[key]

    def items(self, stem):
        data = self.read(SECTORS + stem + '.ini.places')
        return places.parse(data.decode('latin-1') if data else 'END  ')

    def walkers(self, pack):
        path = self.layouts().get(pack.lower())
        if not path:
            return {}
        with open(path, encoding='utf-8') as f:
            return {p['name']: p.get('walkers', 0) for p in json.load(f).get('patrols', [])}

    def open(self, stem):
        info = self.sector(stem)
        _, mapping, points = self.picture(stem)
        items = [dict({k: v for k, v in item.items() if k != 'raw'}, id=i)
                 for i, item in enumerate(self.items(stem)) if item['kind'] not in ('', '?', 'END')]
        return {'info': info, 'map': mapping, 'items': items, 'walkers': self.walkers(info['pack']),
                'walk': [[round(v, 2) for v in p] for p in points]}

    # ------------------------------------------------------------ writing
    def save(self, stem, sent, walkers):
        info = self.sector(stem)
        original = self.items(stem)
        kept = {item['id']: item for item in sent if item.get('id') is not None}
        self.settle(info['pack'], original, sent)
        out = []
        for i, item in enumerate(original):
            if item['kind'] in ('', '?', 'END'):
                out.append(item)
            elif i in kept:
                out.append(checked(dict(item, **kept[i])))
        out += [checked(dict(item, raw=None)) for item in sent if item.get('id') is None]
        if not any(i['kind'] == 'END' for i in out):
            out.append({'kind': 'END', 'raw': 'END  '})
        if not any(i['kind'] == 'ExitPlace' for i in out):
            raise ValueError('A sector needs at least one exit point, or the game crashes on arrival.')
        data = places.dump(out).encode('latin-1')
        rel = SECTORS + stem + '.ini.places'
        with self.lock:
            self.write(rel, data)
            if info['ours']:
                self.keep_in_layout(rel, info['pack'], data, out, walkers)

    def settle(self, pack, original, sent):
        """Put everything that was added or moved on the ground.  The browser only has a rough height."""
        spots = []                                            # (item, the point to move, is it a look-at point's owner)
        for item in sent:
            before = original[item['id']] if item.get('id') is not None and item['id'] < len(original) else {}
            if item.get('nodes') is not None:
                old = [(n[0], n[2]) for n in before.get('nodes', [])]
                spots += [(None, n) for n in item['nodes'] if (n[0], n[2]) not in old]
            elif item.get('pos'):
                was = before.get('pos')
                if not was or abs(was[0] - item['pos'][0]) > 1e-6 or abs(was[2] - item['pos'][2]) > 1e-6:
                    spots.append((item, item['pos']))
        if not spots:
            return
        with open(self.full('Data/Media.pack/%s_geom.mesh' % pack), 'rb') as f:
            found = mapview.surfaces(f.read(), [(p[0], p[2]) for _, p in spots])
        for (item, point), heights in zip(spots, found):
            if heights:
                height = min(heights, key=lambda h: abs(h - point[1]))
                if item and item.get('look'):
                    item['look'] = [item['look'][0], item['look'][1] + height - point[1], item['look'][2]]
                point[1] = height

    def write(self, rel, data):
        record = self.record()
        path = self.full(rel)
        if rel not in record:
            before = None
            if os.path.exists(path):
                with open(path, 'rb') as f:
                    before = base64.b64encode(f.read()).decode()
            record[rel] = {'before': before}
            with open(self.full(RECORD), 'w', encoding='utf-8') as f:
                json.dump(record, f, indent=1)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'wb') as f:
            f.write(data)
        self.note_in_manifests(rel, data)

    def note_in_manifests(self, rel, data):
        """The kit refuses to overwrite a file that changed since it installed it; tell it of this change."""
        for manifest in glob.glob(os.path.join(glob.escape(self.path), 'mapkit_*.json')):
            if os.path.basename(manifest) in (RECORD, 'mapkit_battle.json', 'mapkit_scripts.json'):
                continue
            with open(manifest, encoding='utf-8') as f:
                listed = json.load(f)
            # the editor works in lower case; the record keeps the file's own spelling (Random_<name>.ini)
            held = next((k for k in listed if k.lower() == rel.lower()), None) if isinstance(listed, dict) else None
            if held:
                if data is None:
                    del listed[held]
                else:
                    listed[held] = hashlib.md5(data).hexdigest()
                with open(manifest, 'w', encoding='utf-8') as f:
                    json.dump(listed, f, indent=1)

    def keep_in_layout(self, rel, pack, data, items, walkers):
        path = self.layouts()[pack.lower()]
        with open(os.path.splitext(path)[0] + '.places', 'wb') as f:
            f.write(data)
        with open(path, encoding='utf-8') as f:
            text = f.read()
        layout = json.loads(text)
        routes = [i for i in items if i['kind'] == 'PatrolPath']
        patrols = [dict({'name': r['name'], 'nodes': [[round(x - CX, 2), round(z - CZ, 2)] for x, _, z in r['nodes']]},
                                  **({'walkers': int(walkers[r['name']])} if walkers.get(r['name']) else {}))
                             for r in routes]
        if patrols == layout.get('patrols', []):
            return
        layout['patrols'] = patrols
        record = self.record()                                  # so that Revert can put the layout back too
        record[rel].setdefault('layout', text)
        with open(self.full(RECORD), 'w', encoding='utf-8') as f:
            json.dump(record, f, indent=1)
        with open(path, 'w', encoding='utf-8', newline='\n') as f:
            json.dump(layout, f, indent=1)
            f.write('\n')

    def revert(self, stem):
        info = self.sector(stem)
        rel = SECTORS + stem + '.ini.places'
        with self.lock:
            record = self.record()
            if rel not in record:
                return
            entry = record.pop(rel)
            before = entry['before']
            if info['ours'] and 'layout' in entry:
                with open(self.layouts()[info['pack'].lower()], 'w', encoding='utf-8', newline='\n') as f:
                    f.write(entry['layout'])
            if before is None:
                os.remove(self.full(rel))
                self.note_in_manifests(rel, None)
            else:
                data = base64.b64decode(before)
                with open(self.full(rel), 'wb') as f:
                    f.write(data)
                self.note_in_manifests(rel, data)
            with open(self.full(RECORD), 'w', encoding='utf-8') as f:
                json.dump(record, f, indent=1)
            if info['ours']:
                extra = os.path.splitext(self.layouts()[info['pack'].lower()])[0] + '.places'
                if os.path.exists(extra):
                    os.remove(extra)

    def battles(self):
        state = battlelist.state(self.path)
        return {'shipped': [{'name': n, 'off': n in state['off']} for n in battlelist.names(self.path)],
                'added': [{'name': n, 'off': n in state['off']} for n in state['added']]}


def checked(item):
    """Refuse anything that would not read back as written."""
    number = lambda v: isinstance(v, (int, float)) and abs(v) < 1e5
    vector = lambda v: isinstance(v, list) and len(v) == 3 and all(map(number, v))
    if not re.fullmatch(r'(\w*Place|PatrolPath)', item.get('kind', '')):
        raise ValueError('unknown kind of place')
    name = item.get('name', '')
    if not isinstance(name, str) or any(c in name for c in '"\r\n'):
        raise ValueError('a name cannot contain quotes or line breaks')
    if item['kind'] == 'PatrolPath':
        if not name or len(item.get('nodes', [])) < 2 or not all(map(vector, item['nodes'])):
            raise ValueError('a patrol route needs a name and at least two points')
    elif not vector(item.get('pos')) or not (item.get('look') is None or vector(item['look'])) \
            or not (item.get('radius') is None or number(item['radius'])):
        raise ValueError('bad numbers in ' + item['kind'])
    return item


class Handler(BaseHTTPRequestHandler):
    game = None

    def log_message(self, *args):
        pass

    def send(self, code, body, kind='application/json; charset=utf-8'):
        if not isinstance(body, bytes):
            body = json.dumps(body).encode()
        self.send_response(code)
        self.send_header('Content-Type', kind)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(body)

    def local(self):
        """Only this computer's own browser, on this server's own address."""
        port = self.server.server_address[1]
        return self.headers.get('Host') in ('127.0.0.1:%d' % port, 'localhost:%d' % port)

    def do_GET(self):
        url = urlparse(self.path)
        query = {k: v[0] for k, v in parse_qs(url.query).items()}
        if not self.local():
            return self.send(403, {'error': 'local use only'})
        try:
            if url.path == '/':
                with open(os.path.join(HERE, 'editor.html'), 'rb') as f:
                    return self.send(200, f.read(), 'text/html; charset=utf-8')
            if url.path == '/api/sectors':
                return self.send(200, self.game.sectors())
            if url.path == '/api/sector':
                return self.send(200, self.game.open(query['id']))
            if url.path == '/api/map.png':
                return self.send(200, self.game.picture(query['id'])[0], 'image/png')
            if url.path == '/api/battles':
                return self.send(200, self.game.battles())
            self.send(404, {'error': 'not found'})
        except (ValueError, KeyError, OSError) as error:
            self.send(400, {'error': str(error)})

    def do_POST(self):
        if not self.local() or self.headers.get('X-Editor') != '1':
            return self.send(403, {'error': 'local use only'})
        try:
            body = json.loads(self.rfile.read(int(self.headers.get('Content-Length', 0))))
            if self.path == '/api/save':
                self.game.save(body['id'], body['items'], body.get('walkers', {}))
            elif self.path == '/api/revert':
                self.game.revert(body['id'])
            elif self.path == '/api/battles':
                known = set(battlelist.names(self.game.path)) | set(battlelist.state(self.game.path)['added'])
                battlelist.apply(self.game.path, off=[n for n in body['off'] if n in known])
            else:
                return self.send(404, {'error': 'not found'})
            self.send(200, {'ok': True})
        except (ValueError, KeyError, OSError) as error:
            self.send(400, {'error': str(error)})


def main():
    ap = argparse.ArgumentParser()
    import settings
    ap.add_argument('--game', default=settings.get('game', r'C:\Program Files (x86)\Steam\steamapps\common\7.62 Hard Life'))
    ap.add_argument('--port', type=int, default=8765)
    ap.add_argument('--no-browser', action='store_true')
    args = ap.parse_args()
    Handler.game = Game(args.game)
    server = ThreadingHTTPServer(('127.0.0.1', args.port), Handler)
    address = 'http://127.0.0.1:%d/' % args.port
    print('sector editor at %s   (Ctrl+C to stop)' % address, flush=True)
    if not args.no_browser:
        webbrowser.open(address)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == '__main__':
    main()
