"""Do the kits of loadouts.py fit the player's own game, and what are they worth?

    python kit/loadout_check.py [--game DIR] [--coeff 4] [--population FILE] [--wages 9000]

Reads the finished inventory files back and looks at every man of every table, tier and role:
  - every item is known to the plain game and to the game with the mods that are switched on now;
  - the magazine fits the gun, the rounds fit the magazine, every sight, laser and light fits its mount, one to a
    mount, and none that another fitted part shuts out;
  - every thing lies inside its pocket, on no other thing, and is of a kind the game itself puts there;
  - three to five spare magazines for the gun, and nothing the table asked for is missing.
Then it reckons what a dealer who pays 1/coeff of the list price gives for it all.  With --population (the town's
people file, docs/URBAN.md) it adds that up for each map.  Installs nothing.
"""
import argparse
import collections
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'scripts'))
import textdoc                                              # noqa: E402
import vfs                                                  # noqa: E402

import inventory as inv                                     # noqa: E402
import loadouts                                             # noqa: E402
import settings                                             # noqa: E402

ITEMS = 'ini/items/'
SOURCES = {'weapon': ('weaponinfo', textdoc.keyword('ITEM')), 'addon': ('addoninfo', textdoc.keyword('Addon')),
           'clip': ('clipinfo', textdoc.keyword('CLIP')), 'box': ('clipinfo', textdoc.keyword('BOX')),
           'ammo': ('ammoinfo', textdoc.ammo), 'armour': ('armourinfo', textdoc.named),
           'gear': ('items', textdoc.named)}
SLOTS = {s.lower(): s for s in ('Laser', 'Light', 'Scope', 'Bipod', 'Silencer', 'ILauncher', 'Bayonet', 'Magazine')}
SQUARE = 22.656                                             # a pocket square, in picture points times their scale
# columns and rows of the pockets used, as far as the game's own files ever fill them
ROOM = {inv.HEAD: (2, 2), inv.FACE: (2, 2), inv.HANDS: (5, 2), inv.TORSO: (2, 2), inv.LEG_LEFT: (2, 2),
        inv.LEG_RIGHT: (2, 2), inv.BELT_HOLSTER: (2, 2), inv.BELT_CLIP: (1, 2), inv.VEST_LEFT: (1, 2),
        inv.VEST_RIGHT: (1, 2), inv.VEST_MAIN: (3, 2)}
ROOM.update({n: (1, 1) for n in inv.POUCH + inv.VEST_SMALL})


class Data:
    """The item tables of one way of starting the game."""

    def __init__(self, game, mods):
        self.view = vfs.Game(game, mods=mods)
        self.records, docs = {}, {}
        for kind, (name, starts) in SOURCES.items():
            if name not in docs:
                docs[name] = textdoc.Doc(self.view.read(ITEMS + name))
            for rec in textdoc.split(docs[name], starts):
                if kind == 'armour' and (len(rec.tokens) < 2 or rec.tokens[1].value not in ('Body', 'Head', 'Slot')):
                    continue
                self.records[kind, rec.name.lower()] = rec
        text = textdoc.Doc(self.view.read('ini/economy.ini')).text
        self.prices = {n.lower(): float(p) for n, p in re.findall(r'(?m)^\s*Item\s+"([^"]+)"\s+([\d.]+)', text)}

    def find(self, name):
        for kind in SOURCES:
            if (kind, name.lower()) in self.records:
                return kind, self.records[kind, name.lower()]
        return None, None

    def after(self, rec, word):
        toks = rec.tokens
        return next((toks[i + 1].value for i, t in enumerate(toks[:-1]) if not t.quoted and t.value == word), '')

    def mounts(self, rec):
        """{slot: ({plugs}, {slots it shuts out})} of a weapon."""
        out, toks = {}, rec.tokens
        for i, t in enumerate(toks):
            if t.quoted or t.value != 'ATT' or i + 1 >= len(toks):
                continue
            plugs, shut, blocking = set(), set(), False
            for u in toks[i + 2:]:
                if u.quoted:
                    plugs.add(u.value.lower())
                elif u.value.lower() == 'blocks':
                    blocking = True
                elif blocking and u.value.lower() in SLOTS:
                    shut.add(SLOTS[u.value.lower()])
                elif not (textdoc.is_number(u.value) or blocking and u.value.lower() == 'and'):
                    break
            out[SLOTS.get(toks[i + 1].value.lower(), toks[i + 1].value)] = (plugs, shut)
        return out

    def plugs(self, rec):
        toks = rec.tokens
        return [(SLOTS[t.value.lower()], toks[i + 1].value.lower()) for i, t in enumerate(toks[:-1])
                if not t.quoted and t.value.lower() in SLOTS and toks[i + 1].quoted]

    def size(self, name):
        """Columns and rows of the item's picture, or None where it has none that says so."""
        _, rec = self.find(name)
        icon = rec and next((t.value for t in rec.tokens if t.value.lower().endswith('.e5b')), None)
        if not icon or not self.view.has('bmp/items/' + icon):
            return None
        text = self.view.read('bmp/items/' + icon).decode('cp1251', 'replace')
        width, height, scale = (re.search(word + r'\s+([\d.]+)', text) for word in ('Width', 'Height', 'Scale'))
        if not width or not height:
            return None
        k = float(scale[1]) if scale else 1.0
        return tuple(max(1, int(round(float(m[1]) * k / SQUARE))) for m in (width, height))

    def price(self, name):
        return self.prices.get(name.lower(), 0.0)


Thing = collections.namedtuple('Thing', 'name x y holder pocket prob block inside')


def things(toks, i, end, holder=None):
    """Every item of a list of pockets, with what its own pockets hold."""
    out, pocket = [], None
    while i < end:
        if toks[i] == 'Item':
            j = inv._end(toks, i)
            block = toks[i:j]
            inside = []
            if 'Stuff' in block:
                k = block.index('Stuff')
                inside = things(block, k + 2, len(block) - 4, inv._name(block))
                own = block[:k] + block[-4:]                # a belt is not loaded with what hangs on it
            else:
                own = block
            out.append(Thing(inv._name(block), int(block[1]), int(block[2]), holder, pocket, float(block[-1]), own, inside))
            i = j
            continue
        if inv.NUMBER.match(toks[i]):
            pocket = int(toks[i])
        i += 1
    return out


def flat(items):
    for thing in items:
        yield thing
        yield from flat(thing.inside)


def levels(data):
    """[[things of each list]] for the 16 levels of an inventory file."""
    toks, out = inv.TOKEN.findall(data.decode('cp1251')), []
    for i, t in enumerate(toks):
        if t == 'Stage':
            out.append([])
        elif t == 'VARIANT':
            start, end = toks.index('Pockets', i), toks.index('END_VARIANT', i)
            stop = max(k for k in range(start, end) if toks[k] == 'Money')
            out[-1].append(things(toks, start, stop))
    return out


def fitted(block):
    return [loadouts._named(f) for f in loadouts._fittings(block)[1]]


def loaded(block):
    """(rounds name, how many) in a magazine, a box or a gun's magazine."""
    if 'AmmoInfo' not in block:
        return None, 0
    k = block.index('AmmoInfo')
    return block[k - 2].strip('"'), int(block[block.index('RoundsLeft', k) + 1])


def man_faults(man, data, label, used):
    """What is wrong with one man in one state of the game."""
    out, every = [], list(flat(man))
    for thing in every:
        kind, rec = data.find(thing.name)
        if not rec:
            out.append('%s: unknown item %s' % (label, thing.name))
            continue
        rounds, _ = loaded(thing.block)
        magazine = inv._magazine(thing.block)
        if kind == 'weapon' and not thing.name.split(' Hand Grenade ')[1:]:
            mounts = data.mounts(rec)
            fits = mounts.get('Magazine', (set(), set()))[0]
            _, clip = data.find(magazine or '')
            if not clip:
                out.append('%s: %s holds unknown magazine %s' % (label, thing.name, magazine))
            elif 'built-in' not in fits and clip.tokens[3].value.lower() not in fits:
                out.append('%s: %s does not take %s' % (label, thing.name, magazine))
            if clip and clip.tokens[2].value != data.after(rec, 'Caliber'):
                out.append('%s: %s and %s are of different calibre' % (label, thing.name, magazine))
            seen = {}
            for name in fitted(thing.block):
                _, addon = data.find(name)
                if not addon:
                    out.append('%s: unknown part %s on %s' % (label, name, thing.name))
                    continue
                if 'butt' in name.lower():
                    continue
                slot = next((s for s, plug in data.plugs(addon) if plug in mounts.get(s, (set(),))[0]), None)
                if not slot:
                    out.append('%s: %s does not fit %s' % (label, name, thing.name))
                elif slot in seen:
                    out.append('%s: %s and %s on one mount of %s' % (label, name, seen[slot], thing.name))
                seen[slot] = name
            for slot in seen:
                for other in mounts.get(slot, (set(), set()))[1] & set(seen):
                    out.append('%s: on %s, %s shuts out %s' % (label, thing.name, seen[slot], seen[other]))
        if rounds:
            _, ammo = data.find(rounds)
            source = data.find(magazine or thing.name)[1]
            if not ammo:
                out.append('%s: unknown rounds %s in %s' % (label, rounds, thing.name))
            elif source and source.tokens[0].value.upper() == 'CLIP' and ammo.tokens[1].value != source.tokens[2].value:
                out.append('%s: %s in a %s magazine' % (label, rounds, source.tokens[2].value))
        if thing.pocket in ROOM:
            size = data.size(thing.name)
            wide, high = ROOM[thing.pocket]
            if size and (thing.x + size[0] > wide or thing.y + size[1] > high):
                out.append('%s: %s (%dx%d) sticks out of pocket %s' % (label, thing.name, size[0], size[1], thing.pocket))
            reckoned = size if thing.pocket in (inv.HANDS, inv.HEAD, inv.FACE, inv.TORSO, inv.BELT_HOLSTER) \
                else loadouts.SIZES[thing.name]
            if size and (size[0] > reckoned[0] or size[1] > reckoned[1]):
                out.append('%s: %s is %dx%d, and was reckoned as %dx%d' % ((label, thing.name) + size + reckoned))
    squares = collections.Counter()
    for thing in every:
        size = data.size(thing.name) or (1, 1)
        squares.update((thing.holder, thing.pocket, thing.x + a, thing.y + b) for a in range(size[0]) for b in range(size[1]))
    out += ['%s: two things in square %s of pocket %s' % (label, k[2:], k[1]) for k, n in squares.items()
            if n > 1 and k[1] in ROOM]
    for thing in every:
        kind, _ = data.find(thing.name)
        if kind and (thing.holder, place_of(thing), kind) not in used:
            out.append('%s: the game never puts a %s in pocket %s of %s' % (label, kind, thing.pocket, thing.holder or 'a body'))
    return out


def place_of(thing):
    """A pocket of the body or of the belt is its own place; the many small ones of a pouch or a vest are alike."""
    return thing.pocket if thing.holder in (None, 'Basic Belt') else 'any'


def places_used(stock, data):
    """{(holder, pocket, kind of item)} over every inventory file of the plain game."""
    out = set()
    for text in stock.files.values():
        toks = inv.TOKEN.findall(text)
        for i, t in enumerate(toks):
            if t == 'VARIANT' and 'Pockets' in toks[i:i + 8]:
                start, end = toks.index('Pockets', i), toks.index('END_VARIANT', i)
                for thing in flat(things(toks, start, end)):
                    out.add((thing.holder, place_of(thing), data.find(thing.name)[0]))
    return out


def worth(man, data, coeff):
    """(what a dealer pays for all of it, for the gun in hand with what is on it)."""
    total = gun = 0.0
    for thing in flat(man):
        value = data.price(thing.name)
        magazine = inv._magazine(thing.block)
        if magazine:
            value += data.price(magazine)
        if 'AddonsCount' in thing.block:
            value += sum(data.price(name) for name in fitted(thing.block))
        rounds, count = loaded(thing.block)
        if rounds:
            value += data.price(rounds) * count
        value *= thing.prob / coeff
        total += value
        if thing.pocket == inv.HANDS and thing.holder is None:
            gun = value
    return total, gun


def spares(man):
    """(spare magazines or boxes of the gun in hand, pistol ones)."""
    hand = next(t for t in man if t.pocket == inv.HANDS)
    magazine = inv._magazine(hand.block)
    entry = next((g for g in loadouts.GUNS.values() if g['weapon'] == hand.name and g['magazine'] == magazine), None)
    wanted = entry['spare'] if entry else magazine
    return sum(1 for t in flat(man) if t.name == wanted)


def asked(stock, kit, tier):
    """How many items each man of a tier was to get, counted before the file is written."""
    return [sum(1 for _ in flat(things(stock.body(worn), 0, len(stock.body(worn)))))
            for _, worn in loadouts.men(stock.loadout_maker, kit, tier)]


def squads_of(plan, types, faction):
    """[(key, men, team, role, gun)] of a map as population.py would man it: posts of two, in squads of six."""
    row = dict(types[plan['type']], **plan)
    count = row.get('guards', row.get('posts', 0) + row.get('patrol', 0))
    return [(k, min(2, count - 2 * k), k // 3, None, None) for k in range((count + 1) // 2)]


def main():
    ask = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ask.add_argument('--game')
    ask.add_argument('--coeff', type=float, default=4.0, help='the dealer pays 1/coeff of the list price')
    ask.add_argument('--population', help='the people file, to add up each map')
    ask.add_argument('--wages', type=float, help='what the hired men cost a week, to compare with')
    args = ask.parse_args()
    game = settings.need(args.game, 'game')
    stock = inv.Stock(game)
    states = {'plain game': Data(game, []), 'with mods': Data(game, None)}
    used = places_used(stock, states['plain game'])
    now = states['with mods']
    faults, kits = collections.Counter(), []
    guns = {('marksman', 'Sniper Rifle M21 (7.62x51mm)', 'Rifle ammo clip (M14/10)', 'Optical Sight Leatherwood 3-9x (M14)'),
            ('marksman', 'Sniper Rifle Dragunov SVD (7.62x54mm)', 'Rifle ammo clip (Dragunov/10)', 'Optical Sight PSO1-M2 (Dragunov)'),
            ('machinegunner', 'Chain-gun MG3 (7.62x51mm)', 'Machinegun box (MG3/50)', None),
            ('machinegunner', 'Machinegun RPD (7.62x39mm)', 'Machinegun box (RPD/100)', None)}
    people = None
    if args.population:
        with open(args.population, encoding='utf-8') as f:
            people = json.load(f)
        for faction in people['factions'].values():
            for role, gun in faction.get('roles', {}).items():
                if role in loadouts.GIVEN_ROLES:
                    guns.add((role, gun['weapon'], gun.get('magazine'), gun.get('scope')))
    for table in loadouts.TABLES:
        kits += [loadouts.Kit(table, 0.0), loadouts.Kit(table, 1.0), loadouts.Kit(table, 0.0, 'rifle')]
        kits += [loadouts.Kit(table, 0.0, role, tuple(gun)) for role, *gun in sorted(guns, key=str)]
    men = checked = 0
    value = {}
    for kit in kits:
        name, data = loadouts.file(stock, kit)
        found = levels(data)
        if len(found) != inv.STAGES:
            faults['%s: %d levels' % (name, len(found))] += 1
        for tier, (first, last) in enumerate(loadouts.LEVELS):
            lists = found[first - 1]
            wanted = asked(stock, kit, tier)
            if [sum(1 for _ in flat(m)) for m in lists] != wanted:
                faults['%s, tier %d: items lost on the way into the file' % (name, tier + 1)] += 1
            checked += sum(wanted)
            men += len(lists)
            for man in lists:
                count = spares(man)
                if not 3 <= count <= 5:
                    faults['%s, tier %d: %d spare magazines' % (name, tier + 1, count)] += 1
                for state, tables in states.items():
                    for fault in man_faults(man, tables, state, used):
                        faults['%s, tier %d: %s' % (name, tier + 1, fault)] += 1
            value[kit, tier] = [sum(v) / len(lists) for v in zip(*(worth(m, now, args.coeff) for m in lists))]
    print('loadouts: %d files, %d men, %d items read back' % (len(kits), men, checked))
    print('\nwhat a dealer pays for everything on one man / for his gun alone, by game level (list price / %g)' % args.coeff)
    print('%-11s %-6s' % ('table', '') + ''.join('%14s' % ('%d-%d' % pair) for pair in loadouts.LEVELS))
    for table in loadouts.TABLES:
        for word, share in (('plain', 0.0), ('rich', 1.0)):
            row = [value[loadouts.Kit(table, share), t] for t in range(len(loadouts.LEVELS))]
            print('%-11s %-6s' % (table, word) + ''.join('%14s' % ('%.0f / %.0f' % tuple(v)) for v in row))
    if people:
        print('\nall the guards of a map, everything sold / only the rich men\'s goods and no one else\'s')
        for name, plan in sorted(people['maps'].items()):
            faction = people['factions'].get(plan.get('faction'), {})
            table = plan.get('loadout') or faction.get('loadout')
            posts = squads_of(plan, people['types'], faction) if table else []
            if not posts:
                continue
            given = loadouts.assign(posts, table)
            count = {k: n for k, n, *_ in posts}
            line = ''
            for tier in range(len(loadouts.LEVELS)):
                rich = sum(count[k] * kit.rich * value[loadouts.Kit(table, 1.0), tier][0] for k, kit in given.items())
                plain = sum(count[k] * (1 - kit.rich) * value[loadouts.Kit(table, 0.0), tier][0] for k, kit in given.items())
                line += '%16s' % ('%.0f / %.0f' % (rich + plain, rich))
            print('%-17s %-9s %2d' % (name, table, sum(count.values())) + line)
        if args.wages:
            print('wages to compare with: %.0f a week' % args.wages)
    if faults:
        print('\n%d kinds of fault' % len(faults))
        for text, n in sorted(faults.items()):
            print('  %s%s' % (text, ' (%d times)' % n if n > 1 else ''))
        raise SystemExit(1)
    print('\nloadouts: no faults')


if __name__ == '__main__':
    main()
