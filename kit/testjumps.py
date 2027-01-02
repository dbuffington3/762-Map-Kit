"""Testing shortcuts: "[TEST]" replies that send the squad straight to another map.

One switch: the environment variable MAPKIT_TEST_JUMPS.  Set to 1, quest.py puts the replies in; unset or 0, none of
them exist.  Start a New Game after changing it.

In a layout:  "game": {"test_jumps": {<conversation>: [{"say": <words>, "map": <layout>, "place": <place>}]}}
              or {"say": <words>, "safehouse": <door id>} for the safehouse,
      or {"say": <words>, "every": <place>} for a menu of every other battle map, a page of names at a time.
<conversation> is the name a story gave the talk: the step <conversation>::MainConv.  Talking to that character then
offers the jumps first, plus "Just talk".

The same switch also gives the player a test item in the quest pocket (ITEM below; questitems.py --install adds it to
the game).  Right-clicking it, from wherever the player is, offers every battle map, the safehouse and the way to the
world map.
"""
import os

import safehouse
import storylib

PAGE = 8
# the test item: an entry in the shape questitems.py reads; "use" is its right-click line
ITEM = {'id': 'MkTestMenu', 'name': '[TEST] Map menu', 'like': 'secret_map', 'use': '[TEST] Jump to a map',
        'text': 'A testing tool. Right-click it to jump to a map.'}


def _go(module, key, name, place):
    """Lines that move the squad to the map `name` once the window has closed."""
    step = module.phrase('TestJumps::%s' % key, ['SetMayExitFromSector(1);']
                         + safehouse._move(module.squares.get(name) or module.towns[name], place)).split(':')[0] + ']'
    return ['on_event^(-%d, (event_id("T0") + 1), call %s(), 0);' % (module.event_id(), step)]


def _menu(entries):
    """The replies [(words, value, lines)] and what each does, with a way out."""
    replies, cases = [], {}
    for words, value, lines in entries:
        replies += storylib.answer('[TEST] ' + words, value)
        cases[value] = lines
    replies += storylib.answer('[TEST] Never mind.', -199)
    cases[-199] = []
    return replies + storylib.when(cases)


def _every(module, talk, layouts, place):
    maps = sorted(((l.get('title') or l['name'], l['name']) for l in layouts
                   if l['game'].get('battle') and '"%s::MainConv"' % talk not in str(l['game'].get('test_jumps', ''))))
    pages = []
    for g in range(0, len(maps), PAGE):
        some = maps[g:g + PAGE]
        entries = [(title + '.', -300 - g - k, _go(module, '%s_all%d' % (talk, g + k), name, place))
                   for k, (title, name) in enumerate(some)]
        pages.append(('%s to %s.' % (some[0][0], some[-1][0]), -200 - g // PAGE, _menu(entries)))
    return _menu(pages), len(maps)


def on():
    return os.environ.get('MAPKIT_TEST_JUMPS', '0') == '1'


def _item(module, layouts):
    """The test item: hand it over in a New Game and open a menu when it is used.  Returns the number of maps."""
    player, item = storylib.PLAYER, storylib.q(ITEM['id'])
    towns, count = _every(module, 'TestItem', layouts, 'entry')
    top = [('Go to a town map.', -191, towns)] if count else []
    door = safehouse.doors(layouts)
    if door and module.safehouse:
        top.append(('Go to the safehouse.', -192, safehouse.enter(module, door[0][0])))
    # there is no built-in that opens the world map: unlock the exits, and the player leaves the usual way
    out = storylib.block('if (!((%s.MySector == Object[0])))' % player, ['%s.MySector.CanExitFromAnywhere = 1;' % player])
    top.append(('Open the way to the world map.', -193, out + [
        'SetMayExitFromSector(1);',
        '%s.Say(%s);' % (player, storylib.q('[TEST] Exits are open: leave this map for the world map.'))]))
    # laid out like the game's own dog tag menu
    menu = (['Flag^[7] = 1;', 'SetTalkingWithInCode(%s.ININame);' % player] + _menu(top)
            + ['Flag^[7] = 0;', 'stop_chat;'])
    used = module.phrase('TestJumps::ItemMenu',
                         storylib.block('if ((StringFlag[1:EventStrParm1] == %s))' % item, menu)).split(':')[0] + ']'
    give = module.phrase('TestJumps::GiveItem', storylib.block(
        'if ((%s.HasItem(%s) == 0))' % (player, item), ['%s.AddItem(%s);' % (player, item)])).split(':')[0] + ']'
    # bit 0 of a timer's number makes it repeat: the item can be used any number of times
    start = ['on_event^(-%d, event_id("\\"USE Item\\""), call %s(), 0);' % (module.event_id() + 1, used),
             'on_event^(-%d, (event_id("T1") + 3), call %s(), 0);' % (module.event_id(), give)]
    if module.start is None:
        module.initial += start
    else:
        module.start[-1:-1] = start                     # before the move to the opening map
    return count


def add(module, layouts):
    """Last of all, after every story and the safehouse: the new steps then come after all the others."""
    if not on():
        return
    count = 0
    for layout in layouts:
        for talk, jumps in layout['game'].get('test_jumps', {}).items():
            found = [k for k, t in enumerate(module.top) if '"%s::MainConv"' % talk in t]
            if len(found) != 1:
                raise SystemExit('%s: test_jumps names "%s", which has %d conversations' % (layout['name'], talk, len(found)))
            replies, cases = [], {}
            for k, jump in enumerate(jumps):
                value = -90 - k
                if 'every' in jump:
                    others = [l for l in layouts if l is not layout]
                    go, found_maps = _every(module, talk, others, jump['every'])
                    count += found_maps
                elif 'safehouse' in jump:
                    go = safehouse.enter(module, jump['safehouse'])
                else:
                    go = _go(module, '%s_%d' % (talk, k), jump['map'], jump['place'])
                replies += storylib.answer('[TEST] ' + jump['say'], value)
                cases[value] = go + ['stop_chat;']
                count += 1
            replies += storylib.answer('[TEST] Just talk.', -89)
            cases[-89] = []
            lines = ''.join('    %s\n' % line for line in replies + storylib.when(cases))
            mark = '    ObjectRef[0].Show();\n'
            assert module.top[found[0]].count(mark) == 1, talk
            module.top[found[0]] = module.top[found[0]].replace(mark, mark + lines)
    print('[TEST] jumps added: %d' % count)
    print('[TEST] map menu item: %d battle maps' % _item(module, layouts))
    listed = os.path.join(module.game_dir, 'Mods', 'mapkit-items', 'Data', 'INI', 'ITEMS', 'KEYITEMS')
    found = os.path.isfile(listed)
    if found:
        with open(listed, 'rb') as f:
            found = ('"%s"' % ITEM['id']).encode() in f.read()
    if not found:
        print('WARNING: the game has no item %s yet: run questitems.py --install with MAPKIT_TEST_JUMPS=1' % ITEM['id'])
