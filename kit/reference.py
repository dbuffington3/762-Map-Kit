"""Build docs/reference/: every Lua function and quest-script built-in of 7.62 Hard Life.

    python kit/reference.py --e1p HardLife_en.e1p [--game DIR] [--out docs/reference]

Names, groups and argument types are read from HLA.exe, where each function is handed to Lua.  Examples are one call
each, copied from the game's own Lua files (Data/HardLife.zip) and from a decompiled text of its quest scripts
(--e1p; without it the quest examples are left out).  Needs capstone (pip install capstone).
"""
import argparse, collections, glob, os, re, struct, zipfile

import capstone

KIT = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(KIT)


class Exe:
    def __init__(self, path):
        d = self.data = open(path, 'rb').read()
        o = struct.unpack_from('<I', d, 0x3c)[0]
        nsec, osz = struct.unpack_from('<H', d, o + 6)[0], struct.unpack_from('<H', d, o + 20)[0]
        self.base = struct.unpack_from('<I', d, o + 52)[0]
        self.secs = []
        for i in range(nsec):
            _, rva, rs, ro = struct.unpack_from('<IIII', d, o + 24 + osz + 40 * i + 8)
            self.secs.append((self.base + rva, rs, ro))
        self.imports = {}
        p = self.off(self.base + struct.unpack_from('<I', d, o + 24 + 104)[0])
        while True:
            oft, _, _, name, ft = struct.unpack_from('<IIIII', d, p)
            if not name:
                break
            k = 0
            while True:
                e = struct.unpack_from('<I', d, self.off(self.base + (oft or ft)) + 4 * k)[0]
                if not e:
                    break
                if not e & 0x80000000:
                    self.imports[self.base + ft + 4 * k] = self.cstr(self.base + e + 2)
                k += 1
            p += 20

    def va(self, off):
        for a, rs, ro in self.secs:
            if ro <= off < ro + rs:
                return a + off - ro

    def off(self, v):
        for a, rs, ro in self.secs:
            if a <= v < a + rs:
                return ro + v - a

    def cstr(self, v):
        f = self.off(v)
        if f is None:
            return None
        s = self.data[f:self.data.find(b'\0', f)]
        return s.decode() if 0 < len(s) < 80 and all(32 <= c < 127 for c in s) else None

    def thunk(self, v):
        """The imported name behind a `jmp [IAT]` stub."""
        f = self.off(v)
        if f is not None and self.data[f:f + 2] == b'\xff\x25':
            return self.imports.get(struct.unpack_from('<I', self.data, f + 2)[0])

    def calls(self):
        a, rs, ro = self.secs[0]
        i = ro
        while True:
            i = self.data.find(b'\xe8', i, ro + rs - 5)
            if i < 0:
                return
            yield i, self.va(i) + 5 + struct.unpack_from('<i', self.data, i + 1)[0]
            i += 1


def registrations(exe):
    """[(group, name, code address)] in the order the game registers them, and {enum table: [values]}."""
    d = exe.data
    names = {}
    raw = []
    for i, target in exe.calls():
        if target not in names:
            names[target] = exe.thunk(target)
        kind = names[target]
        if kind not in ('lua_setfield', 'lua_setglobal'):
            continue
        w = d[i - 12:i]
        at = [j for j in range(len(w) - 4) if w[j] == 0x68 and exe.cstr(struct.unpack_from('<I', w, j + 1)[0])]
        if not at:
            continue
        s = i - 12 + at[-1]
        name = exe.cstr(struct.unpack_from('<I', d, s + 1)[0])
        pre, func = d[s - 24:s], None
        j = pre.rfind(b'\xe8')
        if j >= 0 and j + 5 <= len(pre):
            tgt = exe.va(s - 24 + j) + 5 + struct.unpack_from('<i', pre, j + 1)[0]
            if exe.thunk(tgt) == 'lua_pushcclosure':
                q = pre[:j]
                h = q.rfind(b'\x68')
                if 0 <= h <= len(q) - 5:
                    func = struct.unpack_from('<I', q, h + 1)[0]
        raw.append((kind, name, func))

    out, enums, funcs, values = [], {}, [], []
    for kind, name, func in raw:
        if func:
            funcs.append((name, func))
            continue
        if name == '__index':                        # closes an object type's method table
            out += [(None, n, f) for n, f in funcs]
            out.append(('end', None, None))
            funcs = []
        elif kind == 'lua_setglobal':                # closes a named table
            if funcs:
                out += [(name, n, f) for n, f in funcs]
                funcs = []
            if values:
                enums[name] = values
                values = []
        else:
            values.append(name)

    # object types have no name in the exe: recognise each by a method only it has
    kinds = [('ToRaw', 'Value conversions'), ('SetAnimationState', 'Character'), ('GetItemsFromServer', 'Shop'),
             ('Pos', 'Named place'), ('GetBulletCount', 'Item'),
             ('GetMisfireProb', 'Item type: weapons, ammunition, addons'), ('GetCanContainItem', 'Item type: other'),
             ('SubContent', 'Item type: other'), ('AddItem', 'Item container'), ('GetItem', 'Item list'),
             ('SetState', 'State'), ('GetType', 'Typed value'), ('SetItemsCount', 'Stack and uses'),
             ('GetThrowEvent', 'Object on the map'), ('AttrInt', 'XML node'), ('XPath', 'XML document'), ('Value', 'XML attribute'),
             ('WriteInt', 'Text writer'), ('ReadIdent', 'Text reader'), ('GetObjFileName', 'Actor on the map'),
             ('CreateMeta', 'Item meta data')]
    done, pending = [], []
    for group, name, func in out + [('end', None, None)]:
        if group == 'end':
            have = {n for n, _ in pending}
            label = next((label for key, label in kinds if key in have), 'Unnamed object type')
            done += [(label, n, f) for n, f in pending]
            pending = []
        elif group is None:
            pending.append((name, func))
        else:
            group = {'concatToStringMt': 'Globals', 'Vector3': 'Vector3', 'Matrix4x4': 'Matrix4x4'}.get(group, group)
            done.append((group, name, func))
    return done, enums


READS = {'lua_tointegerx': 'int', 'luaL_optinteger': 'int?', 'lua_tonumberx': 'number', 'lua_tolstring': 'string',
         'lua_toboolean': 'bool', 'lua_touserdata': 'object', 'lua_type': None}
PUSHES = {'lua_pushinteger': 'int', 'lua_pushnumber': 'number', 'lua_pushstring': 'string',
          'lua_pushlstring': 'string', 'lua_pushboolean': 'bool', 'lua_pushnil': 'nil',
          'lua_createtable': 'table', 'lua_newuserdata': 'object'}


def signature(exe, md, addr):
    """(argument types by position, returned types) as far as the function's own code shows them."""
    args, rets, stack = {}, [], []
    start = exe.off(addr)
    code = exe.data[start:start + 4000]
    end = code.find(b'\xcc\xcc')
    for ins in md.disasm(code[:end if end > 0 else len(code)], addr):
        if ins.mnemonic == 'push':
            try:
                stack.append(int(ins.op_str, 0))
            except ValueError:
                stack.append(None)
        elif ins.mnemonic == 'call':
            try:
                kind = exe.thunk(int(ins.op_str, 0))
            except ValueError:
                kind = None
            if kind in READS and len(stack) >= 2:
                index = stack[-2]                      # pushes run right to left: ..., index, L
                if index is not None and 0 < index < 20:
                    if READS[kind] or index not in args:
                        args[index] = READS[kind] or args.get(index, 'any')
            if kind in PUSHES and PUSHES[kind] not in rets:
                rets.append(PUSHES[kind])
            stack = []
    top = max(args, default=0)
    return [args.get(i, '?') for i in range(1, top + 1)], rets


def call_at(text, start):
    """The call that begins at text[start], through its closing bracket."""
    depth, quote, i = 0, None, text.index('(', start)
    while i < min(len(text), start + 600):
        c = text[i]
        if quote:
            if c == '\\':
                i += 1
            elif c == quote or c == '\n':
                quote = None
        elif c in '"\'':
            quote = c
        elif c == '(':
            depth += 1
        elif c == ')':
            depth -= 1
            if not depth:
                return text[start:i + 1]
        i += 1


def tidy(call):
    """One line, with the game's sentences taken out."""
    def blank(m):
        s = m.group(0)[1:-1]
        return m.group(0) if len(s) <= 28 and s.isascii() and s.count(' ') < 2 else '"..."'
    call = re.sub(r'"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\'', blank, ' '.join(call.split()))
    return call if len(call) <= 100 and call.isascii() else None


TABLES = ('Engine', 'Util', 'CarSystem', 'SmallCover', 'SQL', '_Cast', 'UserFuncs')


def examples(texts, wanted, prefix=None):
    """{name: shortest tidy call of it} over every text.  prefix '' takes bare calls only, 'object' methods, a table name
    that table's."""
    best = {}
    pattern = re.compile(r'(?:\b[A-Za-z_]\w*(?:\^?\[[^\]\n]{1,12}\])?[.:])?\b([A-Za-z_]\w*)\(')
    for text in texts:
        for m in pattern.finditer(text):
            name = m.group(1)
            head = text[m.start():m.start(1)]
            if prefix == '' and (head or text[m.start() - 1:m.start()] in ('.', ':')):
                continue
            if prefix == 'object' and (not head or head[:-1] in TABLES):
                continue
            if prefix not in (None, '', 'object') and head[:-1] != prefix:
                continue
            if name not in wanted:
                continue
            before = text[max(0, m.start() - 12):m.start()]
            if before.rstrip().endswith(('function', 'phrase')):
                continue
            call = call_at(text, m.start())
            line = call and tidy(call)
            if not line:
                continue
            key = (line.endswith('()'), len(line))     # prefer one that shows arguments
            if name not in best or key < best[name][0]:
                best[name] = (key, line)
    return {k: v[1] for k, v in best.items()}


def our_calls():
    """Names our own kit and layout scripts call, and names our notes mention."""
    code = ''
    for pattern in ('kit/*.py', 'kit/*.lua', 'layouts/*.py', 'examples/**/*.py', 'examples/**/*.lua', 'examples/**/*.json'):
        for p in glob.glob(os.path.join(REPO, pattern), recursive=True):
            if os.path.basename(p) != 'reference.py' and not os.path.basename(p).startswith('story_'):
                code += open(p, encoding='utf-8', errors='ignore').read()
    notes = ''.join(open(p, encoding='utf-8', errors='ignore').read()
                    for p in glob.glob(os.path.join(REPO, 'docs', '*.md')))
    return set(re.findall(r'\b([A-Za-z_]\w*)\(', code)), set(re.findall(r'\w+', notes))


def row(*cells):
    return '| ' + ' | '.join(str(c).replace('|', '\\|') for c in cells) + ' |\n'


def table(items, exe, md, shipped, ours, notes, returns=True):
    head = ['Function', 'Arguments'] + ['Returns'] * returns + ['Mark', 'Example']
    out = row(*head) + row(*['---'] * len(head))
    for name, addr in items:
        args, rets = signature(exe, md, addr)
        mark = ('ours' if name in ours else 'shipped' if name in shipped else 'name') + (', notes' if name in notes else '')
        ex = shipped.get(name)
        out += row('`%s`' % name, ', '.join(args), *([', '.join(rets)] if returns else []), mark, '`%s`' % ex if ex else '')
    return out


INTRO = """Generated by [kit/reference.py](../../kit/reference.py); change that, not this file.

**Arguments** and **Returns** are read from the compiled function, so they can be incomplete: `?` is a position the
code does not show, and a blank may mean the reading happens inside a helper.  Trust the example over the columns.
For a method (`object:Name`), position 1 is the object itself.  **Returns** lists every type the function can push,
not several values at once.

**Mark:** `ours` our own scripts call it; `shipped` the game's scripts call it, we have not; `name` nothing we read
calls it.  `notes` means [CAPABILITIES.md](../CAPABILITIES.md) or another page says more, including what goes wrong.
A wrong argument can crash the game: try anything new in the sandbox first.
"""


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--game', default=os.environ.get('MAPKIT_GAME'))
    ap.add_argument('--e1p', nargs='*', default=[], help='decompiled quest script text')
    ap.add_argument('--out', default=os.path.join(REPO, 'docs', 'reference'))
    a = ap.parse_args()
    if not a.game:
        ap.error('give --game or set MAPKIT_GAME')
    exe = Exe(os.path.join(a.game, 'HLA.exe'))
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_32)
    regs, enums = registrations(exe)
    groups = collections.OrderedDict()
    for group, name, addr in regs:
        groups.setdefault(group, collections.OrderedDict())[name] = addr
    with zipfile.ZipFile(os.path.join(a.game, 'Data', 'HardLife.zip')) as z:
        lua = [z.read(n).decode('cp1251', 'replace') for n in z.namelist() if n.lower().endswith('.lua')]
    lua = [re.sub(r'--\[\[.*?\]\]|--[^\n]*', '', t, flags=re.S if '--[[' in t else 0) for t in lua]
    quest = [open(p, encoding='utf-8', errors='replace').read() for p in a.e1p]
    ours, notes = our_calls()
    os.makedirs(a.out, exist_ok=True)

    def write(name, text):
        open(os.path.join(a.out, name), 'w', encoding='utf-8', newline='\n').write(text)

    # quest built-ins: the UserFuncs table, which quest scripts call by bare name
    uf = groups.pop('UserFuncs')
    ex = examples(quest, set(uf), '')
    lua_ex = examples(lua, set(uf), 'UserFuncs')
    text = ('# Quest script built-ins (%d)\n\nThe engine functions a quest script calls by name.  Lua reaches the same ones '
            'as `UserFuncs.Name(...)`.\nThere is no way to add to this list short of patching HLA.exe; call your own Lua '
            'with `DoLua`, or\n`DoLuaWithResult` then `LuaResultInt` / `LuaResultString` to get an answer back.\n\n'
            'Each is a thin wrapper round one engine routine that takes a list of numbers and a list of strings, so **Arguments** is '
            'the\norder the Lua side reads them.  The return type is decided while it runs and is not listed.\n\n' % len(uf))
    text += INTRO + '\n' + table(uf.items(), exe, md, {**lua_ex, **ex}, ours, notes, returns=False)
    write('QUEST-BUILTINS.md', text)

    total = sum(len(v) for v in groups.values())
    text = '# Lua functions built into the game (%d)\n\n' % total + INTRO
    text += ('\nThe [quest built-ins](QUEST-BUILTINS.md) are also callable, as `UserFuncs.Name`.  Object types have no name '
             'in the exe;\nthe headings for them are ours.\n')
    for group, items in groups.items():
        ex = examples(lua, set(items), group if group in TABLES else '' if group == 'Globals' else 'object')
        text += '\n## %s\n\n' % group + table(items.items(), exe, md, ex, ours, notes)
    text += '\n## Constant tables\n\n'
    for name, values in enums.items():
        text += '- `%s`: %s\n' % (name, ', '.join('`%s`' % v for v in values))
    write('LUA-BUILTINS.md', text)

    # functions written in Lua by the game itself
    builtin = {n for _, n, _ in regs}
    found = collections.OrderedDict()
    for t in lua:
        for m in re.finditer(r'^(?!local)\s*function\s+([\w.:]+)\s*\(([^)\n]*)\)', t, re.M):
            if m.group(1) not in builtin:
                found.setdefault(m.group(1), ' '.join(m.group(2).split()))
    text = ('# Helpers the game wrote in Lua (%d)\n\nFunctions defined in the files of Data/HardLife.zip, callable once '
            '`main.lua` has loaded their file.  Arguments are\nthe names the file gives them.  Not tried by us unless '
            'our notes say so.\n\n' % len(found)) + row('Function', 'Arguments') + row('---', '---')
    for name, args in sorted(found.items(), key=lambda kv: kv[0].lower()):
        text += row('`%s`' % name, args)
    write('LUA-GAME-HELPERS.md', text)

    # methods the quest scripts give their own objects
    methods = collections.Counter()
    defs = collections.defaultdict(set)
    for t in quest:
        for m in re.finditer(r'^phrase \d+ "(\w+)::(\w+)"', t, re.M):
            defs[m.group(2)].add(m.group(1))
        methods.update(re.findall(r'\.([A-Z]\w*)\(', t))
    if quest:
        shared = {n for n in methods if methods[n] >= 10 and n not in uf}
        ex = examples(quest, shared)
        text = ('# Quest script object methods (%d)\n\nMethods called at least ten times in the game\'s quest scripts.  Unlike '
                'the built-ins, these are mostly written in\nquest script and attached to objects, so a method works only '
                'on an object that has it, and you can write your own.\n**Defined on** counts the objects whose definition '
                'we found.\n\n' % len(shared)) + row('Method', 'Calls', 'Defined on', 'Mark', 'Example') + row(*['---'] * 5)
        for n in sorted(shared, key=lambda n: -methods[n]):
            mark = ('ours' if n in ours else 'shipped') + (', notes' if n in notes else '')
            text += row('`%s`' % n, methods[n], len(defs.get(n, ())) or '', mark, '`%s`' % ex[n] if n in ex else '')
        write('QUEST-METHODS.md', text)
    print('quest built-ins', len(uf), '| lua built-ins', total, '| lua helpers', len(found),
          '| enums', len(enums), '| groups', len(groups))


if __name__ == '__main__':
    main()
