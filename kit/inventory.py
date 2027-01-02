"""Write a character's inventory file (InventoryINI\\*.inv) from a short description of what goes where.

Every item is copied, as the game wrote it, out of the inventory files in the player's own copy, so nothing of the
game is kept in the kit.  A loaded magazine or box is filled to the most rounds the game's files ever put in it.

    stock = Stock(game_dir)
    data = stock.build({
        HANDS: [stock.item('Pistol Glock 17 (9mm)')],
        LEG_LEFT: [stock.item('Field Paramedic Kit')],
        WAIST: stock.container('Basic Belt', {BELT_HOLSTER: [...]}, {BELT_POUCH: ...}),
    })

Pocket numbers are the ones the game's files use (docs/PIPELINE.md, "Inventory files").
"""
import re
import zipfile

# the body: eleven pockets, then three places that things with pockets of their own hang from
QUEST, UNIFORM, HEAD, FACE, HANDS, NECK, SHOULDER_LEFT, SHOULDER_RIGHT, TORSO, LEG_LEFT, LEG_RIGHT = range(1, 12)
WAIST, BAG, VEST = 12, 13, 14
BODY_POCKETS = (1, 3, 4, 5, 7, 8, 6, 9, 10, 11, 2)
BODY_PINS = (12, 14, 13)

BELT_HOLSTER, BELT_CLIP, BELT_POUCH = 59, 60, 17            # Basic Belt: two pockets and one place for a pouch
POUCH = (81, 82, 83, 84, 85, 86)                            # Ammo Cartouche6: six 1x1
VEST_LEFT, VEST_RIGHT, VEST_MAIN = 31, 32, 37               # VestNew: two 1x2 and one 3x2
VEST_SMALL = (33, 34, 35, 36, 38, 39)                       # and six 1x1

CONTAINERS = {                                              # name: (pockets, pins), in the order the files use
    'Basic Belt': ((BELT_HOLSTER, BELT_CLIP), (BELT_POUCH,)),
    'Ammo Cartouche6': (POUCH, ()),
    'VestNew': ((31, 32, 37, 33, 34, 35, 36, 38, 39), ()),
    'Case_Guitar': ((93, 94, 95, 96, 97, 98), ()),
}
STAGES = 16                                                 # every inventory file has one list per game level

TOKEN = re.compile(r'"[^"]*"|[^\s"]+')
NUMBER = re.compile(r'^-?\d+(\.\d+)?$')


def _end(toks, i):
    """Index just past the item that starts at toks[i] == 'Item'."""
    depth = 0
    for j in range(i + 1, len(toks)):
        if toks[j] == 'SpecificData':
            depth += 1
        elif toks[j] == 'Used':
            depth -= 1
            if depth == 0:
                return j + 4                                # Used <n> Prob <p>
    raise ValueError('an item does not end')


def _name(block):
    return block[block.index('Name') + 1].strip('"')


def _rounds(block):
    return [int(block[k + 1]) for k, t in enumerate(block) if t == 'RoundsLeft']


def _magazine(block):
    """The name of the magazine in a weapon, or None."""
    if 'CurrentClip' not in block:
        return None
    k = block.index('CurrentClip')
    if 'Name' not in block[k:k + 6]:
        return None
    return block[block.index('Name', k) + 1].strip('"')


# Names the game's own inventory files still use for things it no longer has.  Loading one is fatal
# ("Item not found by name"), so it is swapped for a cartridge that exists.
DEAD_NAMES = {'7.62x25мм (7.63мм маузер)': 'China Sport 7.62x25'}


def _live_names(text):
    for dead, live in DEAD_NAMES.items():
        text = text.replace('"%s"' % dead, '"%s"' % live)
    return text


class Item:
    def __init__(self, tokens):
        self.tokens = tokens

    def at(self, x, y):
        return Item(['Item', str(x), str(y)] + self.tokens[3:])


class Stock:
    def __init__(self, game_dir):
        with zipfile.ZipFile(game_dir + '/Data/HardLife.zip') as z:
            files = {n.upper(): _live_names(z.read(n).decode('cp1251')) for n in z.namelist()
                     if n.upper().startswith('INVENTORYINI/') and n.upper().endswith('.INV')}
        self.files = files
        self.blocks = {}                                    # name: every copy of it in the game's files
        self.full = {}                                      # magazine or box name: its most rounds
        for name in sorted(files):
            toks = TOKEN.findall(files[name])
            for i, t in enumerate(toks):
                if t == 'Item' and toks[i + 4] == 'Name':
                    block = toks[i:_end(toks, i)]
                    block[-1] = '1'                         # always there, never left to chance
                    self.blocks.setdefault(_name(block), []).append(block)
                if t == 'Name' and toks[i + 2:i + 4] == ['SpecificData', 'ClipInfo']:
                    k = next((k for k in range(i, len(toks)) if toks[k] == 'RoundsLeft'), None)
                    if k is not None and toks[k - 2:k] == ['SpecificData', 'AmmoInfo']:
                        clip = toks[i + 1].strip('"')
                        self.full[clip] = max(self.full.get(clip, 0), int(toks[k + 1]))

    def _copy(self, name):
        found = self.blocks.get(name)
        if not found:
            raise SystemExit('the game has no inventory file holding %r to copy it from' % name)
        return found

    def item(self, name, magazine=None, rounds=None, addons=()):
        """A thing without pockets: a weapon (loaded), a magazine or box (full), a grenade, a knife.
        magazine: which one is in the gun.  rounds: how many are in it (default: full).
        addons: sights and the like to fit to a gun (the game does not check here that they fit)."""
        if name in CONTAINERS:
            return self.container(name)
        found = self._copy(name)
        if magazine:
            found = [b for b in found if _magazine(b) == magazine]
            if not found:
                raise SystemExit('the game never puts %r in %r' % (magazine, name))
        # the copy with the most rounds in it, then the plainest (fewest attachments)
        block = list(max(found, key=lambda b: (sum(_rounds(b)), -len(b))))
        inside = _magazine(block) or name
        full = rounds if rounds is not None else self.full.get(inside)
        if full is not None and 'RoundsLeft' in block:
            start = block.index('CurrentClip') if 'CurrentClip' in block else 0
            block[block.index('RoundsLeft', start) + 1] = str(full)
        if addons:
            k = block.index('AddonsCount')
            if block[k + 1] != '0':
                raise SystemExit('every copy of %r already has something fitted' % name)
            fitted = [str(len(addons))]
            for addon in addons:
                fitted += ['0', '0', '8', 'Name', '"%s"' % addon, 'SpecificData', 'AddonInfo', 'Resource', '1',
                           'BulletsCount', '0', 'MasterBone', '-1', 'EndOfSpecificData', 'Used', '0', 'Prob', '1']
            block[k + 1:k + 2] = fitted
        return Item(block).at(0, 0)

    def made(self, name, like='Money'):
        """An item that no inventory file holds, written like an ordinary one."""
        block = list(self._copy(like)[0])
        block[block.index('Name') + 1] = '"%s"' % name
        return Item(block).at(0, 0)

    def container(self, name, pockets=None, pins=None):
        """A belt, pouch, vest or case.  pockets: {pocket: [items]}, pins: {pin: item}."""
        pockets, pins = pockets or {}, pins or {}
        order, pin_order = CONTAINERS[name]
        if set(pockets) - set(order) or set(pins) - set(pin_order):
            raise SystemExit('%s has no such pocket: %s %s' % (name, sorted(pockets), sorted(pins)))
        source = self._copy(name)[0]
        head = source[:source.index('EndOfSpecificData') + 1]
        stuff = source.index('Stuff', len(head))
        out = head + source[stuff:stuff + 2] + ['Pockets']
        for number in order:
            out.append(str(number))
            for item in pockets.get(number, []):
                out += item.tokens
        out.append('Pins')
        for number in pin_order:
            out.append(str(number))
            if number in pins:
                out += pins[number].tokens
        return Item(out + ['Used', '0', 'Prob', '1']).at(0, 0)

    def build(self, worn, money=0, keep=None):
        """The bytes of one inventory file.  worn: {pocket or pin: item or [items]}.  keep: the items of an existing
        file's first list (as tokens of Item blocks) to put in the quest pocket beside ours."""
        body = self.body(worn, keep)
        return self.build_levels([[(body, money)]] * STAGES)

    def body(self, worn, keep=None):
        """The pockets of one list, as tokens; see build."""
        unknown = set(worn) - set(BODY_POCKETS) - set(BODY_PINS)
        if unknown:
            raise SystemExit('no such pocket on a body: %s' % sorted(unknown))
        body = ['Pockets']
        for number in BODY_POCKETS:
            body.append(str(number))
            if number == QUEST and keep:
                body += keep
            held = worn.get(number, [])
            for item in held if isinstance(held, list) else [held]:
                body += item.tokens
        body.append('Pins')
        for number in BODY_PINS:
            body.append(str(number))
            if number in worn:
                body += worn[number].tokens
        return body

    def build_levels(self, levels):
        """An inventory file that changes with the game's level.  levels: for each of the 16 levels, the lists
        [(body, money)] that a man may get; the game picks one of them by chance, each as likely as the next."""
        if len(levels) != STAGES or not all(levels):
            raise SystemExit('an inventory file needs at least one list for each of %d levels' % STAGES)
        out = ['NewFormatInventory']
        for stage, variants in enumerate(levels, 1):
            out += ['Stage', str(stage), 'Variants', str(len(variants))]
            for k, (body, money) in enumerate(variants, 1):
                out += ['VARIANT', '"Variant %d"' % k, '1'] + body + ['Money', str(money), 'END_VARIANT']
            out.append('EndStage')
        return write(out)

    def kept_items(self, path):
        """The item blocks at the start of a game inventory file (a preset's own dog tag)."""
        toks = TOKEN.findall(self.files[path.upper()])
        end = toks.index('END_VARIANT')
        out, i = [], 0
        while i < end:
            if toks[i] == 'Item':
                j = _end(toks, i)
                out += toks[i:j]
                i = j
            else:
                i += 1
        return out


def write(tokens):
    """Tokens back into the game's layout: each keyword starts a line, its numbers and names follow it."""
    lines = []
    for k, t in enumerate(tokens):
        value = t.startswith('"') or NUMBER.match(t)
        if not value or not lines:
            lines.append(t)
        elif lines[-1].startswith('VARIANT') and t == '1':
            lines[-1] += t
        else:
            lines[-1] += (' ' if len(lines[-1].split()) > 1 else '  ') + t
    return ('\r\n'.join(line + ' ' for line in lines) + '\r\n').encode('cp1251')
