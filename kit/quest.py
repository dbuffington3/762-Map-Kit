"""Give a kit map its game side: the town's script object, characters, quests and enemies.

python quest.py <layout.json> --game <game dir> --questkit <762-Quest-Editor folder> [--install | --remove]

Reads the "game" section of the layout, adds it to the installed HardLife quest script and compiles it.
Without --install nothing in the game changes.  The script's start-up code registers the town, so it
appears only in a NEW GAME started afterwards.
"""
import argparse
import importlib.util
import json
import os
import re
import sys
import zipfile

import battlelist
import inventory
import loadouts
from make_map import Installed, rename_battle_files, sector_stem

NAME = re.compile(r'^[A-Za-z][A-Za-z0-9_]*$')
STD_SECTOR, STD_SUBJECT, STD_QUEST = 'Object[555]', 'Object[1]', 'Object[813]'
RANDOM_SECTOR = 'Object[584]'       # the class of the maps used when a patrol catches the squad
ENEMY = 'Object[511]'               # StdBanditsRegular: the game's ordinary bandit
PLAYER = 'Object[601]'
LOG = 'Object^[0:DebugModule].WriteToLog("mapkit : %s");'
BANDITS = 'Object[507]'             # StdBanditsBase: what every squad of bandits is made from
MOST_BANDITS = 15                   # the most the game's own ordinary squad holds


def q(text):
    """A script string literal."""
    text = str(text)
    if any(c in text for c in '"\\\r\n'):
        raise SystemExit('quotes, backslashes and line breaks are not allowed in script text: %r' % text)
    text.encode('cp1251')
    return '"%s"' % text


def ident(text):
    if not NAME.match(str(text)):
        raise SystemExit('ids must be letters, digits and _: %r' % text)
    return text


def call(phrase):
    """A script line that runs the step Module.phrase() returned."""
    return 'call %s();' % (phrase.split(':')[0] + ']')


def locals_header(ints=0, objs=0):
    """The words after a step's name that set room aside for its local_int[] and local_obj[].  The compiler's "strs" is
    the number of integers and its "ints" the number of strings: the game reads them so (UpdateLocalsCount 7ef860), and
    so does every step the game ships.  With the two the other way about, every local_int of a step is one and the same
    number and the log fills with "Local variable ID is out of range".  They do not start at 0: set before use."""
    if ints > 31 or objs > 7:
        raise SystemExit('a step can have 31 local_int and 7 local_obj, not %d and %d' % (ints, objs))
    return '[locals: ints=0, strs=%d, objs=%d]' % (ints, objs)


class Module:
    """Hands out the next free numbers of the module and collects the new script text."""

    def __init__(self, text, base_text):
        self.text = text
        counts = re.search(r'^counts: (.*);', text, re.M)
        self.count = {k: int(v) for k, v in re.findall(r'(\w+)=(\d+)', counts[1])}
        both = text + base_text
        self.next = {
            'phrase': 1 + max(int(n) for n in re.findall(r'^\s*phrase (\d+)\b', text, re.M)),
            'conv': 1 + max(int(n) for n in re.findall(r'^\s*conv (\d+)\b', both, re.M)),
        }
        # A room's id is really the number of a list, and the engine looks it up in the base game's module even for
        # rooms of this one.  Past the base game's last list (2221) every talk the player opens logs "Object ID is out
        # of range".  So all our rooms share the list of the base game's last room, which nothing ever fills.
        self.room = max(int(n) for n in re.findall(r'^room "[^"]*" id=(\d+)', base_text, re.M))
        # The number of a timed event is packed: bit 0 makes it repeat for ever, bit 1 delays reading its
        # arguments, the rest names it.  Only multiples of 4 are plain one-shots (docs/AGENT-SCRIPTS.md).
        self.event = (max([int(n) for n in re.findall(r'on_event\^?\(-(\d+),', text)] + [0]) + 100) // 4 * 4
        self.rooms, self.top, self.initial = [], [], []
        self.start = None                   # lines that take over New Game, if a layout asks
        self.towns, self.safehouse = {}, None
        self.squares = {}                    # map -> the square it is walked into by
        self.late = []                      # writers run after every other one, see add_late
        self.fixed, self.used = {}, {}      # step name -> number: as installed before, and as built now

    def keep_numbers(self, numbers):
        """Give each step the number it had in the last install: a save remembers methods by step number."""
        if numbers and min(numbers.values()) < self.next['phrase']:
            print('WARNING: the quest script under the kit has grown; step numbers change and old saves break')
            return
        self.fixed = dict(numbers)
        if numbers:
            self.next['phrase'] = 1 + max(numbers.values())

    def take(self, kind):
        if kind == 'room':
            return self.room
        if kind in self.next:
            self.next[kind] += 1
            return self.next[kind] - 1
        self.count[kind] += 1
        return self.count[kind] - 1

    def event_id(self):
        self.event += 4
        return self.event

    def phrase(self, name, lines, flag=None, ints=0, objs=0):
        """A new step.  flag: the slot that receives the method's one argument."""
        key, k = name, 1
        while key in self.used:
            k += 1
            key = '%s#%d' % (name, k)
        number = self.fixed[key] if key in self.fixed else self.take('phrase')
        self.used[key] = number
        body = ['    ' + LOG % name] + ['    ' + line for line in lines]
        if flag is not None:
            body += ['', '    internal {', '        Flag^[%d];' % flag, '    }']
        self.top.append('phrase %d "%s" %s {\n%s\n}\n' % (number, name, locals_header(ints, objs), '\n'.join(body)))
        return 'Phrase^[%d:%s]' % (number, name)

    def add_late(self, name, lines, obj=None, method=None):
        """A step numbered after every other one.  A save keeps each object's methods as step numbers, so a step added
        to an old script must not come before any that existed.  Returns the line that calls it: by number, so that it
        also works on a save whose object has no such method."""
        mark = 'LATE<%s>' % name

        def write():
            found = self.phrase(name, lines)
            if obj:
                self.initial.append('%s.add_method("%s", %s);' % (obj, method, found))
            ref = found.split(':')[0] + ']'
            self.top[:] = [t.replace(mark, ref) for t in self.top]
        self.late.append(write)
        return 'call %s();' % mark

    def new_game(self, text):
        """Put our lines where the game's "Start game" step is.  Hard Life already replaces the base game's step
        7708 with one of its own; that one's body is rewritten."""
        found = re.search(r'^replace phrase 7708 -> (\d+);', text, re.M)
        if not found:
            raise SystemExit('the quest script has no New Game step to take over')
        body = ''.join('    %s\n' % line for line in self.start)
        text, done = re.subn(r'(?ms)^(phrase %s [^\n]*\{\n).*?^\}\n' % found[1],
                             lambda m: m[1] + body + '}\n', text, count=1)
        if not done:
            raise SystemExit('could not find the New Game step')
        return text

    def result(self):
        for write in self.late:
            write()
        for key, number in self.fixed.items():          # a step that is gone leaves an empty one, so no number moves
            if key not in self.used:
                self.used[key] = number
                self.top.append('phrase %d "%s" [locals: ints=0, strs=0, objs=0] {\n}\n' % (number, key.split('#')[0]))
        slots = [i for i, x in enumerate(self.top) if x.startswith('phrase ')]
        for i, x in zip(slots, sorted((self.top[i] for i in slots), key=lambda x: int(x.split(None, 2)[1]))):
            self.top[i] = x
        text = self.text if self.start is None else self.new_game(self.text)
        counts = ', '.join('%s=%d' % kv for kv in self.count.items())
        text = re.sub(r'^counts: .*;', 'counts: %s;' % counts, text, count=1, flags=re.M)
        rooms = ''.join('room "%s" id=%d {\n}\n' % r for r in self.rooms)
        at = re.search(r'^room "', text, re.M).start()
        text = text[:at] + rooms + text[at:]
        start = re.search(r'^initial \[', text, re.M).start()
        text = text[:start] + '\n'.join(self.top) + '\n' + text[start:]
        start = re.search(r'^initial \[', text, re.M).start()
        error = re.search(r'^error \[', text, re.M).start()
        close = text.rindex('}', start, error)
        return text[:close] + ''.join('    %s\n' % line for line in self.initial) + text[close:]


def declare(module, obj, base, attrs, methods, after):
    """The start-up lines that create one object: its own fields, its base class, then `after`."""
    for kind, name, value in [(1, 'DISPLAYNAME', q(obj.split(':')[1][:-1]))] + attrs:
        module.initial.append('%s.add_attr(%d, "%s", %s);' % (obj, kind, name, value))
    for name, phrase in methods:
        module.initial.append('%s.add_method("%s", %s);' % (obj, name, phrase))
    module.initial += ['ObjectRef[0] = %s;' % obj, 'inherit(%s, %s);' % (obj, base)]
    module.initial += ['%s.%s' % (obj, call) for call in after]
    module.initial.append('%s = ObjectRef[0];' % obj)


def enemy_groups(quest):
    """[(place, count)] of a quest.  "enemies" is a list of {"place", "count"}, or a number with "enemy_place"."""
    wanted = quest.get('enemies') or []
    if not isinstance(wanted, list):
        wanted = [{'place': quest.get('enemy_place'), 'count': wanted}]
    groups = [(g.get('place'), int(g.get('count', 0))) for g in wanted]
    for place, count in groups:
        if not 1 <= count <= MOST_BANDITS:
            raise SystemExit('quest %s: a group holds 1 to %d enemies, not %d (at %s)'
                             % (quest['id'], MOST_BANDITS, count, place))
    return groups


def group_name(quest, k):
    return '%sFoes%d' % (ident(quest['id']), k + 1)


def make_group(module, name):
    """A squad of its own.  Like the game's extra squads it needs its own lists and its own settings file, or two
    squads would answer to each other's events."""
    obj = 'Object^[%d:%s]' % (module.take('objects'), name)
    module.top.append('%s;\n' % obj)
    attrs = [(2, field, 'ref(List^[%d:%s.%s])' % (module.take('lists'), name, field))
             for field in ('MyFriends', 'MyEnemies', 'LocalIDList')]
    attrs += [(0, 'MaxCount', str(MOST_BANDITS)), (1, 'UsualPlace', q('guard place'))]
    declare(module, obj, BANDITS, attrs, [], ['RegisterMe(%s);' % q(name + '.ini')])
    return obj


def make_enemy(squad):
    """The first half of attack(): an enemy on paper.  Somebody must still have the sector's attitudes worked out again,
    once for all the squads that are told together."""
    listed = [] if squad == ENEMY else ['List[1].add_unique(ref(%s));' % squad]
    return listed + ['%s.BecomeEnemy(%s);' % (squad, PLAYER)]


def attack(module, squad):
    """Turn a squad on the player, the way the game's own ambushes do: make them enemies.  (BecomeHostile only
    announces an attack, and in game the squads stayed neutral.)  Said at once, so the characters are hostile as they
    arrive, and the sector's attitudes are worked out again once they have.

    The rebuild only looks at the sector's own roles and at the game's list of active actors (List[1]).  A squad of
    ours is in neither, so without the first line it is an enemy on paper and stands there neutral.  The shared
    ordinary bandit (ENEMY) is left out: it belongs to the game.

    The two rebuilds wait for game time (T1), which stands still while the game is paused or a menu is open: until
    then the squad is neutral, however long that takes.  population.garrison_steps() rebuilds at once instead."""
    return make_enemy(squad) + [
        'on_event^(-%d, (event_id("T1") + %d), %s.MySector.RebuildAttitudes(), 0);' % (module.event_id(), wait, squad)
        for wait in (2, 10)]


def visit_squads(layout):
    """[(script name, place, count)] of the squads waiting on a walk-in square ("game": "visit_foes")."""
    game = layout['game']
    squads = []
    for k, group in enumerate(game.get('visit_foes', [])):
        count = int(group.get('count', 0))
        if not game.get('visit') or not 1 <= count <= MOST_BANDITS:
            raise SystemExit('%s: visit_foes needs "visit" and squads of 1 to %d' % (layout['name'], MOST_BANDITS))
        squads.append(('%sVisitFoes%d' % (ident(game['id']), k + 1), group.get('place'), count))
    return squads


def character_files(game_dir, layout):
    """The character files the script's people and squads are read from."""
    game = layout['game']
    files = {'Data/ActorsINI/%s.ini' % n['id']: actor_ini(game_dir, n) for n in game.get('npcs', [])}
    if game.get('npcs'):
        files['Data/InventoryINI/MkUnarmed.inv'] = inventory.Stock(game_dir).build({})
    # {squad: (men, loadout)}: what they carry comes from kit/loadouts.py, or "loadout": "game" for the game's own
    squads = {group_name(quest, k): (count, quest.get('loadout', 'bandits')) for quest in game.get('quests', [])
              for k, (_, count) in enumerate(enemy_groups(quest))}
    squads.update({name: (count, game.get('loadout', 'bandits')) for name, _, count in visit_squads(layout)})
    if squads:
        stock = inventory.Stock(game_dir)
        with zipfile.ZipFile(os.path.join(game_dir, 'Data', 'HardLife.zip')) as z:
            names = {n.upper(): n for n in z.namelist()}
            bandit = z.read(names['ACTORSINI/BANDITS/REGULAR.INI'])
        for name, (count, table) in squads.items():
            files['Data/ActorsINI/%s.ini' % name] = bandit
            if table != 'game':
                given = loadouts.assign([(name, count, None, None, None)], table)[name]
                carried, made = loadouts.file(stock, given)
                files['Data/InventoryINI/%s' % carried] = made
                files['Data/ActorsINI/%s.ini' % name], done = re.subn(
                    rb'(?m)^(FromFile\s+)"[^"]*"', lambda m: m[1] + q(carried).encode('cp1251'), bandit, count=1)
                if done != 1:
                    raise SystemExit('the game\'s bandit file names no inventory file')
    story = story_of(layout)
    if story:
        files.update(story.files(game_dir, layout))
    return files


def visit_files(game_dir, layout):
    """The world-map square of a battle map's "visit": [x, y], made from the map's installed sector files.  Its name
    is the fight sector's with " grounds" added."""
    spot, name = layout['game'].get('visit'), layout['name']
    if not spot:
        return {}
    if not layout['game'].get('battle'):
        raise SystemExit('%s: "visit" is for battle maps; a town is on the world map already ("world")' % name)
    source = os.path.join(game_dir, 'Data', 'WorldINI', 'Sectors', sector_stem(name, True) + '.ini')
    if not os.path.exists(source):
        raise SystemExit('%s: run make_map.py --install for it first' % name)
    with open(source, 'rb') as f, open(source + '.places', 'rb') as g:
        ini, places = f.read(), g.read()
    ini = ini.replace(b'Pos Random', b'Pos %g %g' % tuple(spot)).replace(b'Visible 0', b'Visible 1')
    # The square needs a sector name of its own.  The game loads a sector by the event "Loaded Sector <Name>", so
    # with the fight sector's name both script objects load: the fight sector loads second, takes the squad as its
    # own (no guard can then be its enemy) and wipes the square's attitudes at every rebuild.
    ini, named = re.subn(rb'(?m)^(Name[ \t]+"[^"\r\n]*)"', rb'\1 grounds"', ini, count=1)
    if not named:
        raise SystemExit('%s: no Name line in %s' % (name, source))
    stem ='Data/WorldINI/Sectors/Visit_%s.ini' % name
    return {stem: ini, stem + '.places': places}


def story_of(layout):
    """The map's own scripted story, or None: story_<map name>.py beside the layout file, so that your stories stay
    in your own folder; failing that, beside this file.  docs/AGENT-STORY.md."""
    name = 'story_' + layout['name'].lower()
    here = os.path.dirname(os.path.abspath(__file__))
    for folder in (layout.get('_folder'), here):
        path = os.path.join(folder or here, name + '.py')
        if not os.path.isfile(path):
            continue
        loaded = sys.modules.get(name)
        if loaded is not None and os.path.normcase(loaded.__file__) == os.path.normcase(path):
            return loaded
        spec = importlib.util.spec_from_file_location(name, path)
        module = importlib.util.module_from_spec(spec)
        write, sys.dont_write_bytecode = sys.dont_write_bytecode, True      # no __pycache__ beside your layouts
        try:
            spec.loader.exec_module(module)
        finally:
            sys.dont_write_bytecode = write
        sys.modules[name] = module
        return module
    return None


def add_game(module, layout):
    game, name = layout['game'], layout['name']
    places = set(game.get('places', {}))

    town = 'Object^[%d:%s]' % (module.take('objects'), ident(game['id']))
    module.top.append('%s;\n' % town)
    module.towns[name] = town
    register = ['RegisterMe(%s);' % q(sector_stem(name, game.get('battle')) + '.ini'), 'SetOwner(2);']
    methods = []
    walking = [p for p in layout.get('patrols', []) if p.get('walkers')]
    if len(walking) > 1:
        raise SystemExit('%s: only one patrol route per map can be given walkers' % name)
    for patrol in walking:
        # a squad told to stand at a route's name is put on that route and walks it
        route = str(patrol['name'])
        methods.append(('LoadMe', module.phrase('%s::LoadMe' % ident(game['id']), [
            'super.LoadMe();', '%s.BecomeNeutral(%s);' % (ENEMY, PLAYER), '%s.Resurrect();' % ENEMY,
            '%s.Count = %d;' % (ENEMY, int(patrol['walkers'])), '%s.LocationInSector = %s;' % (ENEMY, q(route)),
            '%s.MySector = %s;' % (ENEMY, town), '%s.LoadMe();' % ENEMY] + attack(module, ENEMY))))
    if game.get('battle'):
        if game.get('npcs') or game.get('quests'):
            raise SystemExit('a battle map is chosen by the game in a fight: it cannot hold characters or quests')
        declare(module, town, RANDOM_SECTOR, [], methods, register)
    else:
        declare(module, town, STD_SECTOR, [(0, 'CanBuildPatrol', '0')], methods, register + ['Show();'])

    opening = game.get('new_game')
    if opening:
        # New Game begins on this map instead of the Hard Life camp
        if game.get('battle') or opening.get('place') not in places:
            raise SystemExit('%s: new_game needs a town map and a "place" from game.places' % name)
        if module.start is not None:
            raise SystemExit('only one map can take over New Game')
        module.start = [LOG % ('New Game on %s' % name), 'Flag[4] = Flag[0:EventIntParm1];',
                        'Object[629].SetSector(Object[0], "random");',
                        '%s.SetSector(%s, %s);' % (PLAYER, town, q(opening['place'])),
                        'Object[882].ChangeQuestSet(1);',
                        '%s.AddMoney(%d);' % (PLAYER, int(opening.get('money', 0)))]
        if opening.get('journal'):
            module.start.append('PrintToJournalExact(2, "Thoughts", %s);' % q(opening['journal']))
        if opening.get('open_borders'):
            # what the original game does when its pass is shown: no "restricted zone" checkpoint on the world map
            module.start += ['clear_event(Object[494].EnteringAreaEvent);', 'Object[566].CanExitFromAnywhere = 1;']
        module.start.append('call Phrase[1286](ObjectRef[21] = %s);' % town)

    if game.get('visit'):
        # a second, visible square over the same level, so an ambush map can also be walked into
        square = 'Object^[%d:%sVisit]' % (module.take('objects'), game['id'])
        module.squares[name] = square
        module.top.append('%s;\n' % square)
        waiting = []                                    # squads that are there when the player walks in
        arrive, unlist = ['super.LoadMe();'], []
        for squad_name, place, count in visit_squads(layout):
            squad = make_group(module, squad_name)
            # off the list while the square loads, or the square would load the squad a second time
            unlist.append('List[1].delete(3, ref(%s));' % squad)
            arrive += ['%s.BecomeNeutral(%s);' % (squad, PLAYER), '%s.Resurrect();' % squad,
                       '%s.Count = %d;' % (squad, count), '%s.LocationInSector = %s;' % (squad, q(place)),
                       '%s.MySector = %s;' % (squad, square), '%s.LoadMe();' % squad] + attack(module, squad)
        if len(arrive) > 1:
            waiting.append(('LoadMe', module.phrase('%sVisit::LoadMe' % ident(game['id']), unlist + arrive)))
        declare(module, square, STD_SECTOR, [(0, 'CanBuildPatrol', '0')], waiting,
                ['RegisterMe(%s);' % q('Visit_%s.ini' % name), 'SetOwner(2);', 'Show();'])

    people = {}
    import safehouse
    for npc in game.get('npcs', []):
        key = ident(npc['id'])
        if npc['id'] in safehouse.people(game):
            continue                                    # safehouse.py gives these a conversation
        if npc['place'] not in places:
            raise SystemExit('%s stands at "%s", which is not in game.places' % (key, npc['place']))
        obj = 'Object^[%d:%s]' % (module.take('objects'), key)
        room = key + 'Room'
        people[key] = obj
        module.rooms.append((room, module.take('room')))
        greet = module.phrase('%s::PrintGreetings' % key, ['say(%s);' % q(npc['greeting'])])
        leave = module.phrase('%s::PrintExitUserChoice' % key,
                              ['answer (%s, -11) {' % q(npc.get('goodbye', 'Nothing. (end conversation)')), '', '};'])
        module.top.append(
            '%s;\n\nsection check: (StringFlag[0:CurrentRoom] == "%s") {\n'
            '    conv %d [locals: ints=0, strs=0, objs=0]\n    check: (call Phrase[2]() == 0)\n'
            '    {\n        %s.MainConv();\n    }\n}\n' % (obj, room.upper(), module.take('conv'), obj))
        lists = [(2, field, 'ref(List^[%d:%s.%s])' % (module.take('lists'), key, field))
                 for field in ('Quests', 'QuestRelations', 'MyFriends', 'MyEnemies')]
        declare(module, obj, STD_SUBJECT, lists,
                [('PrintGreetings', greet), ('PrintExitUserChoice', leave)],
                ['RegisterMe(%s);' % q(key + '.ini'), 'SetSector(%s, %s);' % (town, q(npc['place']))])

    enemies_used = False
    for quest in game.get('quests', []):
        key, giver = ident(quest['id']), quest['giver']
        if giver not in people:
            raise SystemExit('quest %s: no npc called %s' % (key, giver))
        obj = 'Object^[%d:%s]' % (module.take('objects'), key)
        module.top.append('%s;\n' % obj)

        def journal(line):
            return 'call Phrase[5](ObjectRef[1] = ObjectRef[0], StringFlag[6] = %s);' % q(quest[line])

        def reply(line, value):
            return ['answer (%s, %s) {' % (q(quest[line]), value), '', '};']

        groups = enemy_groups(quest)
        if groups:
            if enemies_used or any(spot not in places for spot, _ in groups):
                raise SystemExit('quest %s: one quest per map may spawn enemies, each group at a place in '
                                 'game.places' % key)
            enemies_used = True
        reached = module.phrase('%s::GoalReached' % key, [
            'if ((ObjectRef[0].State == -11109)) {', '    ObjectRef[0].State = -11108;',
            '    ' + journal('journal_cleared'), '};'])

        take = ['ObjectRef[0].State = -11109;', journal('journal_taken')]
        down = None
        if groups:
            down = module.phrase('%s::GroupDown' % key, [
                'ObjectRef[0].GroupsLeft--;', 'if (!((ObjectRef[0].GroupsLeft > 0))) {',
                '    ObjectRef[0].GoalReached();', '};'])
            take.append('ObjectRef[0].GroupsLeft = %d;' % len(groups))
            for k, (spot, count) in enumerate(groups):
                squad = make_group(module, group_name(quest, k))
                take += [
                    '%s.BecomeNeutral(%s);' % (squad, PLAYER), '%s.Resurrect();' % squad,
                    '%s.Count = %d;' % (squad, count), '%s.LocationInSector = %s;' % (squad, q(spot)),
                    '%s.MySector = %s;' % (squad, town), '%s.LoadMe();' % squad,
                    'on_event^(-%d, event_expr((("\\"" + ("Killed finally " + %s.ININame)) + "\\"")), '
                    'ObjectRef[0].GroupDown(), 0);' % (module.event_id(), squad)] + attack(module, squad)
        else:
            take.append('ObjectRef[0].GoalReached();')
        taken = module.phrase('%s::TakeQuest' % key, take)

        offer = module.phrase('%s::Offer' % key, ['say(%s);' % q(quest['offer'])] + reply('accept', -3)
                              + reply('decline', -2) + ['if ((wait_choice == -3)) {', '    %s.TakeQuest();' % obj,
                                                        '    say(%s);' % q(quest['go']), '    answer ("Alright. (end conversation)", -3) {', '',
                                                        '    };', '    wait_choice;', '};', 'stop_chat;'])
        remind = module.phrase('%s::Remind' % key, ['say(%s);' % q(quest['remind']),
                                                    'answer ("Understood. (end conversation)", -3) {', '', '};',
                                                    'wait_choice;', 'stop_chat;'])
        pay = ['say(%s);' % q(quest['thanks']), 'answer ("Glad to help. (end conversation)", -3) {', '', '};',
               '%s.State = -11106;' % obj, 'ObjectRef[0] = %s;' % obj, journal('journal_done'),
               '%s.AddMoney(%d);' % (PLAYER, int(quest.get('reward', 0))),
               '%s.ChangeReputation(%d);' % (PLAYER, int(quest.get('reputation', 2))),
               'wait_choice;', 'stop_chat;']
        paid = module.phrase('%s::Reward' % key, pay)

        flags = [module.take('flags') for _ in range(4)]
        who = giver
        methods = [
            ('TakeQuest', taken), ('GoalReached', reached),
            ('CompletedFor_' + who, module.phrase('%s::CompletedFor_%s' % (key, who), [
                'if ((ObjectRef[0].State == -11108)) {', '    return 1;', '} else {', '    return 0;', '};'])),
            ('PrintCompletedUserChoices_' + who, module.phrase(
                '%s::PrintCompletedUserChoices_%s' % (key, who),
                reply('report', '(Flag^[%d] + 8)' % flags[0]), flags[0])),
            ('ResolveQuestFor_' + who, module.phrase('%s::ResolveQuestFor_%s' % (key, who), [
                'switch (Flag^[%d]) {' % flags[1], '    when (8) {', '        ' + call(paid), '    }', '};'], flags[1])),
            ('RelatedTo_' + who, module.phrase('%s::RelatedTo_%s' % (key, who), [
                'if ((ObjectRef[0].State in [-11110, -11109])) {', '    return 1;', '} else {', '    return 0;', '};'])),
            ('PrintRelatedUserChoices_' + who, module.phrase('%s::PrintRelatedUserChoices_%s' % (key, who), [
                'if ((ObjectRef[0].State == -11110)) {'] + ['    ' + l for l in reply('ask', '(Flag^[%d] + 2)' % flags[2])]
                + ['} else {'] + ['    ' + l for l in reply('ask_again', '(Flag^[%d] + 3)' % flags[2])]
                + ['};'], flags[2])),
            ('RelatedConversationFor_' + who, module.phrase('%s::RelatedConversationFor_%s' % (key, who), [
                'switch (Flag^[%d]) {' % flags[3], '    when (2) {', '        ' + call(offer),
                '    }', '    when (3) {', '        ' + call(remind), '    }', '};'],
                flags[3])),
        ]
        if down:
            methods.append(('GroupDown', down))
        declare(module, obj, STD_QUEST, [(0, 'GroupsLeft', '0')] if down else [], methods,
                ['RegisterMe(%s);' % q(quest['title']), 'State = -11110;'])
        module.initial.append('%s.AddQuest(%s, Object[0]);' % (people[giver], obj))

    story = story_of(layout)
    if story:
        story.add(module, layout, town)


def actor_ini(game_dir, npc):
    """The character's settings file, made from one of the game's own in the player's copy."""
    template = 'ACTORSINI/%s.INI' % npc.get('template', 'HoseMendosa').upper()
    with zipfile.ZipFile(os.path.join(game_dir, 'Data', 'HardLife.zip')) as z:
        names = {n.upper(): n for n in z.namelist()}
        text = z.read(names[template]).decode('cp1251')
    # Default_Hint_Name is what the player sees before meeting them: the template's is in its own language
    for field, value in (('Name', q(npc['name'])), ('Default_Hint_Name', q(npc['name'])),
                         ('Room', q(npc['id'] + 'Room'))):
        text, done = re.subn(r'(?m)^(%s\s+)"[^"]*"' % field, lambda m: m[1] + value, text, count=1)
        if not done:
            raise SystemExit('%s has no %s line' % (template, field))
    if npc.get('actor'):
        # one fixed model (see CHARACTERS.md) instead of the template's random pick
        text, done = re.subn(r'(?m)^(Actor\s+)"[^"]*"', lambda m: m[1] + q(npc['actor']), text, count=1)
        if not done:
            raise SystemExit('%s has no Actor line' % template)
        text = re.sub(r'(?m)^OR\b.*\r?\n?', '', text)
    # nothing in their hands: the templates' own inventories hand out sticks and knives
    text = re.sub(r'(?m)^(FromFile\s+)"[^"]*"', lambda m: m[1] + q('MkUnarmed.inv'), text, count=1)
    return text.encode('cp1251')


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    ap = argparse.ArgumentParser()
    ap.add_argument('layout', nargs='+', help='every map that should be in the game: the script is rebuilt whole')
    ap.add_argument('--game', help='default: see kit/settings.py')
    ap.add_argument('--questkit', help='default: see kit/settings.py, else a questkit folder beside the kit')
    ap.add_argument('--fix', action='append', help='your own quest fixes to keep (default: all in questkit/fixes)')
    ap.add_argument('--no-fixes', action='store_true', help='build without any fixes of your own')
    ap.add_argument('--install', action='store_true')
    ap.add_argument('--drop', action='store_true', help='with --install: forget installed maps not named now')
    ap.add_argument('--remove', action='store_true', help='take the quest script and characters out again')
    args = ap.parse_args()
    import settings
    args.game = settings.need(args.game, 'game')
    args.questkit = args.questkit or settings.get('questkit', os.path.join(here, '..', '..', 'questkit'))
    layouts = []
    for path in args.layout:
        with open(path, encoding='utf-8') as f:
            layouts.append(json.load(f))
        layouts[-1]['_folder'] = os.path.dirname(os.path.abspath(path))     # where a story file is looked for
    names = [l['name'] for l in layouts]
    clash = [(a, b) for a in names for b in names if a != b and a.lower() in b.lower()]
    if clash or len(set(names)) != len(names):
        raise SystemExit('map names must differ and not contain one another (the game matches by part of a name): %s' % clash)
    questkit = os.path.abspath(args.questkit)
    if not os.path.isfile(os.path.join(questkit, 'qkfix.py')):
        raise SystemExit('questkit not found at %s: clone 762-Quest-Editor and pass --questkit' % questkit)
    os.environ.setdefault('QK_GAME', args.game)
    sys.path.insert(0, questkit)
    import qkcore, qkfix, qkinstall
    record = os.path.join(args.game, 'mapkit_scripts.json')
    before = []
    if os.path.exists(record):
        with open(record, encoding='utf-8') as f:
            before = json.load(f)

    if args.remove:
        qkinstall.uninstall('HardLife')
        for name in set(before) | set(names):
            Installed(args.game, name + '_game').remove()
        battlelist.apply(args.game, added=[])
        if os.path.exists(record):
            os.remove(record)
        print('removed: the quest script and characters. Any fixes of your own went too - install them again.')
        return

    missing = [n for n in before if n not in names]
    if args.install and missing and not args.drop:
        raise SystemExit('these maps are installed and would lose their script: %s. Name their layouts too, or '
                         'pass --drop.' % ', '.join(missing))
    if args.install and args.fix is None and not args.no_fixes and qkinstall.manifest(qkinstall.module_dir('HardLife')):
        raise SystemExit('quest fixes are already installed and this replaces them. Name the ones to keep with '
                         '--fix (repeatable), or pass --no-fixes.')
    fixes = [] if args.no_fixes else args.fix if args.fix is not None else qkfix.fix_files()
    work = os.path.join(qkfix.OUT, 'mapkit')
    lang = qkcore.connect().execute("SELECT value FROM meta WHERE key='lang'").fetchone()[0]
    mod, text, adjust, exact = qkfix.baseline('HardLife', lang, work)
    if not exact:
        raise SystemExit('the installed quest script does not recompile unchanged; nothing built')
    if fixes:
        report = qkfix.build_fixes('HardLife', files=fixes)
        if not report.get('built'):
            raise SystemExit('your fixes did not build: %s' % report)
        text = qkfix.read(os.path.join(qkfix.OUT, 'HardLife', 'patched', 'HardLife.e1p'))
    base_text = qkcore.Decompiler(qkcore.load_module('e6q', lang)).decompile()

    import safehouse
    module = Module(text, base_text)
    module.game_dir = args.game
    numbers = os.path.join(args.game, 'mapkit_phrases.json')
    if os.path.exists(numbers):
        with open(numbers, encoding='utf-8') as f:
            module.keep_numbers(json.load(f))
    safehouse.reserve(module, layouts)
    for layout in layouts:
        add_game(module, layout)
    safehouse.add(module, layouts)
    import testjumps
    testjumps.add(module, layouts)
    patched = module.result()
    out = qkfix.compile_module('HardLife', patched, os.path.join(work, 'patched'))
    header = qkfix.header_count_offset(mod)
    with open(out + '.gen', 'r+b') as f:
        f.seek(header)
        count = int.from_bytes(f.read(2), 'little')
        f.seek(header)
        f.write((count + adjust).to_bytes(2, 'little'))
    print('built', out + '.gen', '| fixes kept:', ', '.join(os.path.basename(x) for x in fixes) or 'none')

    if args.install:
        for name in missing:
            Installed(args.game, name + '_game').remove()
        for layout in layouts:
            files = character_files(args.game, layout)
            if files:
                Installed(args.game, layout['name'] + '_game').add(files)
        qkinstall.install('HardLife', os.path.dirname(out))       # first: it refuses while the game runs
        battle = [l['name'] for l in layouts if l['game'].get('battle')]
        unbuilt = [n for n in battle if not rename_battle_files(args.game, n)]
        if unbuilt:
            print('not installed yet, run make_map.py --install for: %s' % ', '.join(unbuilt))
        for layout in layouts:                                   # after the battle files have their names
            files = visit_files(args.game, layout)
            if files:
                Installed(args.game, layout['name'] + '_game').add(files)
        try:
            battlelist.apply(args.game, added=battle)
        except ValueError as e:          # no battle map named, and the game's own are switched off
            print('the list of ambush maps was left as it was: %s' % e)
        with open(record, 'w', encoding='utf-8') as f:
            json.dump(names, f)
        with open(numbers, 'w', encoding='utf-8') as f:
            json.dump(module.used, f, indent=1)
        print('installed %d maps. Start a NEW GAME to get them.' % len(names))


if __name__ == '__main__':
    main()
