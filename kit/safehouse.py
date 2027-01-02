"""One safehouse map shared by every safehouse door: in from a town, and back to the door used.

In the layout of the safehouse map:   "game": {"safehouse": {"arrive": <place>, "keeper": <npc id>,
                                                             "keeper_place": <place>, "ask": "...",
                                                             "yes": "...", "no": "..."},
                                               "npcs": [{"id": <npc id>, "name": "...", ...}]}
In a town with a door to it:          "game": {"safehouse_doors": {<door id>: <place outside the door>}}

Further ways out, offered by the keeper beside "yes":  "exits": [{"say": <reply>, "map": <layout>, "place": <place>}]
takes the squad to a place on another town map in the same script.
A story (or anything else that writes script) goes in with the lines enter(module, <door id>) returns.
A shop in the safehouse (optional), under "safehouse":
    "shop": {"name": <file name>, "title": <shown>, "open": <reply that opens it>, "coeff": 4,
             "stock": [[<item>, <game level>, <price>, <how many>], ...],
             "like": {"shop": <a shop file of the game>, "skip": [<name starts>], "floor_price": 20}},
"like" adds everything that game shop sells, at its levels and prices (those under 1 are raised to floor_price);
items already in "stock" and game level 16 (never on sale) are left out.

An order desk (optional), also under "shop":
    "orders": {<supplier>: [<regular expression on item names>, ...]}, "markup": 1.25
A matching item stays off the shelf until the story says the supplier is known, and costs that much more.
meet(module, <supplier>) gives the script lines that open a supplier's orders, meet(module, <supplier>, False)
those that close them again.
    "sellers": [{"id": <npc id>, "place": <place>, "ask": "..."}]     more people who open the same shop
The keeper and every seller open it, and the shelves are filled up again on each visit.

The containers in the safehouse (the stash_crate asset) are the same whichever door was used.
"""
import os
import re
import zipfile

import storylib


def doors(layouts):
    return [(door, place, l['name']) for l in layouts for door, place in l['game'].get('safehouse_doors', {}).items()]


def reserve(module, layouts):
    """Before the maps are added: the object that keeps which door was used, so that stories can call it."""
    module.safehouse = None
    homes = [l for l in layouts if l['game'].get('safehouse')]
    if len(homes) > 1:
        raise SystemExit('only one map can be the safehouse')
    names = [d for d, _, _ in doors(layouts)]
    if len(set(names)) != len(names):
        raise SystemExit('safehouse door ids must differ between maps: %s' % names)
    if homes:
        module.safehouse = 'Object^[%d:SafehouseState]' % module.take('objects')
        module.top.append('%s;\n' % module.safehouse)


def people(game):
    """The characters this file gives a conversation to."""
    settings = game.get('safehouse', {})
    return [settings[k] for k in ('keeper',) if k in settings] + [s['id'] for s in settings.get('sellers', [])]


LINE = re.compile(r'^\s*Item\s+"([^"]+)"\s+Level\s+(\d+)\s+Price\s+([\d.]+)', re.M)


def borrowed(game_dir, like, have):
    """[(item, level, price)] from a shop file of the game."""
    wanted = 'SHOPINI/%s.INI' % like['shop'].upper()
    for archive in ('HardLife_En.zip', 'HardLife.zip'):
        path = os.path.join(game_dir, 'Data', archive)
        if not os.path.isfile(path):
            continue
        with zipfile.ZipFile(path) as z:
            names = {n.upper(): n for n in z.namelist()}
            if wanted in names:
                text = z.read(names[wanted]).decode('cp1251')
                break
    else:
        raise SystemExit('the game has no shop file %s' % wanted)
    out = []
    for item, level, price in LINE.findall(text):
        if item in have or int(level) >= 16 or item.startswith(tuple(like.get('skip', ()))):
            continue
        have.add(item)
        out.append((item, int(level), float(price) if float(price) >= 1 else like.get('floor_price', 20)))
    return out


def supplier_of(shop, item):
    """Whose order an item is, or None if it is on the shelf."""
    for supplier, patterns in shop.get('orders', {}).items():
        if any(re.search(pattern, item) for pattern in patterns):
            return supplier
    return None


def meet(module, supplier, known=True):
    """Lines that open (or close) the orders from one supplier."""
    if not module.safehouse:
        return []
    return ['%s.Met_%s = %d;' % (module.safehouse, supplier, known)]


def shelves(layout, game_dir):
    """[(item, level, price, how many or None)]: the shop's own lines, then the borrowed ones."""
    shop = layout['game']['safehouse']['shop']
    stock = [tuple(line) for line in shop['stock']]
    if shop.get('like'):
        stock += [line + (None,) for line in borrowed(game_dir, shop['like'], {line[0] for line in stock})]
    return [(item, level, price * (shop.get('markup', 1) if supplier_of(shop, item) else 1), count)
            for item, level, price, count in stock]


def shop_files(layout, game_dir):
    """The stock list of the safehouse shop, as the game reads it."""
    shop = layout.get('game', {}).get('safehouse', {}).get('shop')
    if not shop:
        return {}
    lines = ['Name  "%s"' % shop.get('title', 'Shop'), 'Type  0 ', 'PriceCoeff  %d' % shop.get('coeff', 4), '']
    lines += ['Item\t"%s"\tLevel %d\tPrice %d' % line[:3] for line in shelves(layout, game_dir)]
    return {'Data/SHOPINI/%s.INI' % shop['name'].upper():
            ('\r\n'.join(lines + ['', 'END']) + '\r\n').encode('cp1251')}     # without END the game crashes


def enter(module, door):
    """Lines that take the squad into the safehouse a moment from now (after the open window has closed)."""
    if not module.safehouse:
        return []
    return ['on_event^(-%d, (event_id("T0") + 1), %s.Enter_%s(), 0);' % (module.event_id(), module.safehouse, door)]


def _move(town, place):
    """Lines that move the squad.  The loot panel is closed first: what was taken from the ground stays tied to the map until
    that panel closes, so leaving with it open frees things the player now carries, and the next HasItem crashes."""
    return storylib.CLEAR_SCREEN + [
            '%s.SetSector(%s, %s);' % (storylib.PLAYER, town, storylib.q(place)),
            'call Phrase[1286](ObjectRef[21] = %s);' % town]


def _trade(obj, shop, stock):
    """The lines of the step that fills the shelves and opens the shop."""
    def count(item, how_many):
        return 'SetNumberOfItemInShop(%s.Store, %s, %d);' % (obj, storylib.q(item), how_many)

    def ordered(item, how_many):
        return how_many or (30 if re.search('Ammo|clip|Mag', item) else 6)

    lines = storylib.block('if ((%s.Store == ""))' % obj,
                           ['%s.Store = RegisterShop("%s.ini");' % (obj, shop['name'].upper())])
    lines += [count(item, n) for item, _, _, n in stock if n is not None and not supplier_of(shop, item)]
    for supplier in shop.get('orders', {}):
        theirs = [(item, n) for item, _, _, n in stock if supplier_of(shop, item) == supplier]
        lines += storylib.block('if ((%s.Met_%s == 1))' % (obj, supplier),
                                [count(item, ordered(item, n)) for item, n in theirs])
        lines += storylib.block('if ((%s.Met_%s == 0))' % (obj, supplier), [count(item, 0) for item, _ in theirs])
    if shop.get('trace'):                              # popups that show how far the step gets
        lines = (['ShowDialog("Shop 1: starting.", 4);'] + lines
                 + ['ShowDialog(("Shop 2: stock set, shop is " + %s.Store), 4);' % obj])
    return lines + ['CallShop(%s.Store);' % obj]


def add(module, layouts):
    """After the maps are added: the ways in, the way out and the keeper."""
    if not module.safehouse:
        return
    home = next(l for l in layouts if l['game'].get('safehouse'))
    settings, town = home['game']['safehouse'], module.towns[home['name']]
    obj, steps = module.safehouse, {}

    def step(name, lines, **locals_):
        steps[name] = module.phrase('SafehouseState::%s' % name, lines, **locals_)

    out = []
    # {"title", "journal": [..], "objective": [..], "say"}: shown the first time the squad comes in
    welcome = settings.get('arrival')
    if welcome:
        lines = [storylib.note(welcome['title'], text) for text in welcome['journal']]
        lines += [storylib.objective(welcome['title'], text) for text in welcome['objective']]
        if welcome.get('say'):                        # the main character, over their own head
            assert not set(welcome['say']) & set('"\\]'), welcome['say']
            lines.append('DoLua((("GetMonsterByID(" + %s.LocalID) + "):Say([[%s]])"));' % (storylib.PLAYER, welcome['say']))
        step('Welcome', storylib.block('if ((%s.Seen == 0))' % obj, ['%s.Seen = 1;' % obj] + lines))
        module.initial.append('%s.add_attr(0, "Seen", 0);' % obj)
    for k, (door, place, name) in enumerate(doors(layouts), 1):
        go = (['%s.From = %d;' % (obj, k), 'SetMayExitFromSector(1);'] + _move(town, settings['arrive'])
              + ['on_event^(-%d, (event_id("T1") + 2), call LOCK_STEP(), 0);' % module.event_id()]
              + (['on_event^(-%d, (event_id("T1") + 3), %s.Welcome(), 0);' % (module.event_id(), obj)] if welcome else []))
        step('Enter_%s' % door, go)
        out += storylib.block('if ((%s.From == %d))' % (obj, k),
                              ['SetMayExitFromSector(1);'] + _move(module.towns[name], place))
    step('Leave', out or ['SetMayExitFromSector(1);'])
    module.initial.append('%s.add_attr(1, "DISPLAYNAME", "SafehouseState");' % obj)
    module.initial.append('%s.add_attr(0, "From", 0);' % obj)
    module.initial += ['%s.add_method("%s", %s);' % (obj, n, p) for n, p in steps.items()]

    shop = settings.get('shop')
    buy, open_shop = [], {}
    if shop:
        step('Trade', _trade(obj, shop, shelves(home, module.game_dir)))
        module.initial += ['%s.add_attr(0, "Met_%s", 0);' % (obj, s) for s in shop.get('orders', {})]
        module.initial.append('%s.add_attr(1, "Store", "");' % obj)
        module.initial.append('%s.add_method("Trade", %s);' % (obj, steps['Trade']))
        buy = storylib.answer(shop.get('open', 'Show me what you have.'), -4)
        open_shop = {-4: ['%s.Trade();' % obj]}

    # A save keeps each method as the number of its step, so a step added later goes after the ones that
    # existed, and is called by number (an old save has no method of that name).
    lock = module.phrase('SafehouseState::Lock', ['SetMayExitFromSector(0);']).split(':')[0] + ']'
    module.top[:] = [t.replace('LOCK_STEP', lock) for t in module.top]

    # "exits": [{"say", "map", "place"}]: further ways out that the keeper offers, each to a place on another map
    ways, cases = [], {}
    for k, way in enumerate(settings.get('exits', [])):
        leave = module.phrase('SafehouseState::Exit_%d' % k, ['SetMayExitFromSector(1);']
                              + _move(module.towns[way['map']], way['place'])).split(':')[0] + ']'
        ways += storylib.answer(way['say'], -20 - k)
        cases[-20 - k] = ['on_event^(-%d, (event_id("T0") + 1), call %s(), 0);' % (module.event_id(), leave)]

    key = settings['keeper']
    story = storylib.Story(module, town, key + 'Keeper', [])
    talk = story.talk(key, [storylib.say(settings.get('ask', 'Going out?'))] + buy
                      + storylib.answer(settings.get('yes', 'Yes. (end conversation)'), -3) + ways
                      + storylib.answer(settings.get('no', 'Not yet. (end conversation)'), -11)
                      # one switch: each reading of wait_choice waits for a reply of its own
                      + storylib.when({**open_shop, -3: ['on_event^(-%d, (event_id("T0") + 1), %s.Leave(), 0);'
                                                         % (module.event_id(), obj)], **cases, -11: []}))
    story.person(story.new(key), key, settings['keeper_place'], main=talk)
    for seller in settings.get('sellers', []):
        talk = story.talk(seller['id'], [storylib.say(seller.get('ask', 'Yes?'))] + buy
                          + storylib.answer(seller.get('no', 'Nothing. (end conversation)'), -11)
                          + storylib.when({**open_shop, -11: []}))
        story.person(story.new(seller['id']), seller['id'], seller['place'], main=talk)
    story.finish()
