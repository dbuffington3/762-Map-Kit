"""Read and rewrite a sector's .ini.places file: entry and exit points, fighters' positions, patrol routes.

The file is a list of blocks.  A block that is not edited is written back exactly as it was read, comments
and spacing included; an edited one only has its numbers replaced.

    <Kind>Place ["name"]  x y z   [Radius r]  [LookAt x y z]
    PatrolPath  Name "..."  NodeCount n  x y z ... (n times)
    END
"""
import re

_START = re.compile(r'//[^\n]*|/\*.*?\*/|"[^"\n]*"|(?<![\w])(\w*Place|PatrolPath|END)(?![\w])', re.S)
_TOKEN = re.compile(r'//[^\n]*|/\*.*?\*/|"[^"\n]*"|(?:(?!//|/\*)[^\s"])+', re.S)
_NUMBER = re.compile(r'^[-+]?(\d+(\.\d*)?|\.\d+)([eE][-+]?\d+)?$')


def _tokens(text):
    return [m for m in _TOKEN.finditer(text) if not m[0].startswith(('//', '/*'))]


def _take(toks, i, count):
    found = toks[i:i + count]
    if len(found) == count and all(_NUMBER.match(t[0]) for t in found):
        return found
    return None


def _block(raw):
    """One block's text to an item; 'raw' stays with it until something changes."""
    toks = _tokens(raw)
    item = {'kind': toks[0][0], 'raw': raw}
    if item['kind'] == 'PatrolPath':
        name, nodes, i = '', [], 1
        while i < len(toks):
            word = toks[i][0].lower()
            if word == 'name' and i + 1 < len(toks):
                name, i = toks[i + 1][0].strip('"'), i + 2
            elif word == 'nodecount' and i + 1 < len(toks):
                count = int(toks[i + 1][0])
                i += 2
                for _ in range(count):
                    triple = _take(toks, i, 3)
                    if not triple:
                        break
                    nodes.append([float(t[0]) for t in triple])
                    i += 3
            else:
                i += 1
        item.update(name=name, nodes=nodes)
    elif item['kind'] != 'END':
        i, name = 1, ''
        if i < len(toks) and toks[i][0].startswith('"'):
            name, i = toks[i][0].strip('"'), i + 1
        position = _take(toks, i, 3)
        if not position:
            return {'kind': '?', 'raw': raw}
        item.update(name=name, pos=[float(t[0]) for t in position], radius=None, look=None)
        for j in range(i + 3, len(toks)):
            word = toks[j][0].lower()
            if word == 'radius' and _take(toks, j + 1, 1):
                item['radius'] = float(toks[j + 1][0])
            elif word == 'lookat' and _take(toks, j + 1, 3):
                item['look'] = [float(t[0]) for t in toks[j + 1:j + 4]]
    return item


def parse(text):
    """[item]; the first item has kind '' and holds whatever precedes the first block."""
    starts = [m.start(1) for m in _START.finditer(text) if m[1]]
    edges = starts + [len(text)]
    items = [{'kind': '', 'raw': text[:edges[0]]}]
    items += [_block(text[a:b]) for a, b in zip(edges, edges[1:])]
    return items


def _number(v):
    text = ('%.5f' % v).rstrip('0').rstrip('.')
    return '0' if text in ('', '-0') else text


def _swap(raw, spans, values):
    for (start, end), value in sorted(zip(spans, values), reverse=True):
        raw = raw[:start] + value + raw[end:]
    return raw


def _fresh(item):
    kind, name = item['kind'], item.get('name', '')
    if kind == 'PatrolPath':
        return ('PatrolPath  \r\nName  "%s"\r\nNodeCount  %d \r\n' % (name, len(item['nodes']))
                + ''.join(' '.join(map(_number, n)) + ' \r\n' for n in item['nodes']) + '\r\n')
    out = '%s  %s%s \r\n' % (kind, '"%s" ' % name if name or kind == 'Place' else '', ' '.join(map(_number, item['pos'])))
    if item.get('radius') is not None:
        out += 'Radius  %s \r\n' % _number(item['radius'])
    if item.get('look'):
        out += 'LookAt  %s \r\n' % ' '.join(map(_number, item['look']))
    return out + '\r\n'


def _rewrite(item):
    """The text of an edited item, keeping the layout of the original where the shape still matches."""
    raw = item.get('raw')
    if not raw:
        return _fresh(item)
    old = _block(raw)
    same = lambda a, b: a is None and b is None or (a is not None and b is not None and len(a) == len(b)
                                                    and all(abs(x - y) < 1e-6 for x, y in zip(a, b)))
    if old['kind'] == 'PatrolPath' or item['kind'] == 'PatrolPath':
        if old['kind'] == item['kind'] and old['name'] == item['name'] and len(old['nodes']) == len(item['nodes']) \
                and all(same(a, b) for a, b in zip(old['nodes'], item['nodes'])):
            return raw
        return _fresh(item)
    if (old['kind'] != item['kind'] or old['name'] != item.get('name', '')
            or (old['radius'] is None) != (item.get('radius') is None)
            or (old['look'] is None) != (item.get('look') is None)):
        return _fresh(item)
    toks = _tokens(raw)
    first = 2 if toks[1][0].startswith('"') else 1
    spans, values = [], []

    def change(at, new, before):
        for k, (a, b) in enumerate(zip(before, new)):
            if abs(a - b) >= 1e-6:
                spans.append(toks[at + k].span())
                values.append(_number(b))

    change(first, item['pos'], old['pos'])
    for j in range(first + 3, len(toks)):
        word = toks[j][0].lower()
        if word == 'radius' and old['radius'] is not None:
            change(j + 1, [item['radius']], [old['radius']])
        elif word == 'lookat' and old['look']:
            change(j + 1, item['look'], old['look'])
    return _swap(raw, spans, values)


def dump(items):
    """The file text.  New blocks go before END, which the game insists on."""
    body, end = [], []
    for item in items:
        if item['kind'] == 'END':
            end.append(item['raw'] if item.get('raw') else 'END  ')
        elif item['kind'] in ('', '?'):
            body.append(item['raw'])
        else:
            text = _rewrite(item)
            if body and body[-1] and not body[-1].endswith('\n'):
                body.append('\r\n')
            body.append(text)
    text = ''.join(body)
    if text and not text.endswith('\n'):
        text += '\r\n'
    return text + (''.join(end) or 'END  ')
