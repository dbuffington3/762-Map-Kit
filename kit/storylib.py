"""Building blocks for a map's story file, story_<map name>.py (docs/AGENT-STORY.md, docs/AGENT-SCRIPTS.md).

quest.py calls the story's two functions:

    add(module, layout, town)    script: make a Story, declare people and squads, write its steps
    files(game_dir, layout)      {path in the game folder: bytes}: make a Files, return its .out

Functions that return "lines" give a list of script lines to put inside a step.  Script text may not hold double
quotes, backslashes or line breaks.  examples/story-town is the worked example.
"""
import re
import zipfile

import inventory as inv
import loadouts
from quest import LOG, PLAYER, STD_SUBJECT, attack, call, declare, make_group, q

MERC = 'Object[781]'                # the class of every mercenary that can be hired
MERC_COMMENTS = ('LightWound MediumWound BadWound CannotMove NoEnergy WakeupAfterUnconscious SeeFriendDeath '
                 'MassiveKill SeeTrap SeeEnemy SeeManyEnemies SeeAnotherEnemy AllEnemiesDead NoAmmo CloseImpact '
                 'HitEnemy OneShotKill KilledEnemy KilledCivilian Dying CannotOpenDoor CannotCompleteOrder Attention '
                 'ConfirmOrder').split()
MERC_EVENTS = ['ContractStarted', 'ContractFinished', 'WarnAboutContractHour', 'WarnAboutContractDay',
               'CheckPersonalRelations']

# Before a script opens a conversation window.  A window that opens while the inventory is up leaves the inventory drawn
# over it, and neither its X nor its key works until the talk ends; the number keys still pick replies.  No script
# function closes the inventory itself.  This one, which the game's own scripts use, closes the loot panel beside it.
CLEAR_SCREEN = ['DoLua("pcall(Engine.HideGround)");']


def talk_check(in_fights):
    """The check of a character's conversation.  The usual one (Phrase[2], from the game) refuses while the player has an
    enemy on the map, and the click then does nothing.  in_fights: for people the story needs to be talked to."""
    return '(%s.Live == 1)' % PLAYER if in_fights else '(call Phrase[2]() == 0)'


def steady(text):
    """A character file's text with the side type Soldier, as some of the game's own village heads have.  In a fight the
    engine makes every Civilian run from anyone not a friend, or a shot, within 7 m.  Still neutral and, without a weapon, harmless."""
    text, done = re.subn(r'(?m)^(SideType\s+)Civilian\b', r'\1Soldier', text, count=1)
    if not done:
        raise SystemExit('a character file without the side type Civilian')
    return text


# --- script text -----------------------------------------------------------------------------------------------

def spoken(text, width=80):
    """A speech cut at sentence ends into short pieces.  The chat window runs one say straight into the next."""
    lines = []
    for sentence in re.split(r'(?<=[.!?]) +', text):
        if lines and len(lines[-1]) + len(sentence) < width:
            lines[-1] += ' ' + sentence
        else:
            lines.append(sentence)
    return lines


def say(text):
    """The character being talked to says this."""
    lines = spoken(text)
    return '\n    '.join('say(%s);' % q(line + (' ' if k < len(lines) - 1 else '')) for k, line in enumerate(lines))


def answer(text, value=-3):
    """One reply the player may pick; after wait_choice it is `value`."""
    return ['answer (%s, %d) {' % (q(text), value), '', '};']


def then(text):
    """A single reply, waited for."""
    return answer(text) + ['wait_choice;']


def block(head, lines):
    """head { lines };    head is for example 'if ((x == 1))' or 'while (x < 2)'."""
    return [head + ' {'] + ['    ' + line for line in lines] + ['};']


def when(cases):
    """Wait for a reply and act on it.  cases: {value: lines}."""
    out = []
    for value, lines in cases.items():
        out += ['    when (%d) {' % value] + ['        ' + line for line in lines] + ['    }']
    return ['switch (wait_choice) {'] + out + ['};']


def popup(text):
    """A box the player has to close."""
    return 'ShowDialog(%s, 4);' % q(text)


def bark(name, text):
    """A line in the message log that stops nothing."""
    return 'DisplayPhrase(%s, %s);' % (q(name), q(text))


def objective(title, text):
    """An entry under an open job in the journal."""
    return 'PrintToJournalExact(1, %s, %s);' % (q(title), q(text))


def note(title, text):
    """A journal entry of the kind used for thoughts and finished jobs."""
    return 'PrintToJournalExact(2, %s, %s);' % (q(title), q(text))


# --- the script ------------------------------------------------------------------------------------------------

class Story:
    """The state and the steps of one story, on a script object of their own, so that saves keep them.

    name: the script object's name, unique in the game.  state: the names of the whole-number variables (all start
    at 0).  story.Name in script text is story.Name here: s.Talked -> Object^[n:name].Talked
    """

    def __init__(self, module, town, name, state):
        self.module, self.town, self.name, self.state = module, town, name, tuple(state)
        self.obj = 'Object^[%d:%s]' % (module.take('objects'), name)
        module.top.append('%s;\n' % self.obj)
        self.steps = {}

    def __getattr__(self, name):
        if name in self.__dict__.get('state', ()):
            return '%s.%s' % (self.obj, name)
        raise AttributeError(name)

    # steps: reserve them all first, so that any step can call any other, then write each
    def reserve(self, *names):
        for name in names:
            number = self.module.take('phrase')
            self.steps[name] = 'Phrase^[%d:%s::%s]' % (number, self.name, name)

    def write(self, name, lines, ints=0, objs=0, log=True):
        """ints, objs: how many local_int[] and local_obj[] the lines use.  log=False for a step run every second."""
        number, title = re.match(r'Phrase\^\[(\d+):(.*)\]', self.steps[name]).groups()
        self._phrase(number, title, lines, ints, objs, log)

    def phrase(self, name, lines, ints=0, objs=0, log=True):
        """A step that is not on the story object (a conversation, a greeting).  Returns its reference."""
        number = self.module.take('phrase')
        self._phrase(number, name, lines, ints, objs, log)
        return 'Phrase^[%d:%s]' % (number, name)

    def _phrase(self, number, name, lines, ints, objs, log):
        body = ([LOG % name] if log else []) + list(lines)
        self.module.top.append('phrase %s "%s" [locals: ints=0, strs=%d, objs=%d] {\n%s\n}\n'
                               % (number, name, ints, objs, '\n'.join('    ' + line for line in body)))

    def do(self, name):
        """A line that runs a step now."""
        return '%s.%s();' % (self.obj, name)

    def later(self, seconds, step):
        """A line that runs a step this many seconds of play from now."""
        return 'on_event^(-%d, (event_id("T1") + %d), %s.%s(), 0);' % (self.module.event_id(), seconds, self.obj, step)

    def soon(self, step):
        """Like later(1, ...) but in real seconds (T0), so that it also fires while the game is paused.  For opening
        the next speaker's window: a script-opened window leaves the game paused when it closes."""
        return 'on_event^(-%d, (event_id("T0") + 1), %s.%s(), 0);' % (self.module.event_id(), self.obj, step)

    def on_killed(self, who, step):
        """A line that runs a step once, when this character or squad is dead."""
        return ('on_event^(-%d, event_expr((("\\"" + ("Killed finally " + %s.ININame)) + "\\"")), %s.%s(), 0);'
                % (self.module.event_id(), who, self.obj, step))

    # --- people ---
    def new(self, key):
        """The script object name for a character, so that steps can refer to it before it is declared."""
        obj = 'Object^[%d:%s]' % (self.module.take('objects'), key)
        return obj

    def _room(self, obj, key, in_fights=False):
        """The conversation room: its name is the Room line of the character's .ini, <key>Room."""
        self.module.rooms.append((key + 'Room', self.module.take('room')))
        self.module.top.append(
            '%s;\n\nsection check: (StringFlag[0:CurrentRoom] == "%s") {\n'
            '    conv %d [locals: ints=0, strs=0, objs=0]\n    check: %s\n'
            '    {\n        %s.MainConv();\n    }\n}\n'
            % (obj, (key + 'Room').upper(), self.module.take('conv'), talk_check(in_fights), obj))

    def _lists(self, key, names=('Quests', 'QuestRelations', 'MyFriends', 'MyEnemies')):
        return [(2, field, 'ref(List^[%d:%s.%s])' % (self.module.take('lists'), key, field)) for field in names]

    def talk(self, key, lines, ints=0):
        """A character's whole conversation; give the result to person(main=...)."""
        return self.phrase(key + '::MainConv', ['SetTalkingWithInCode(ObjectRef[0].ININame);', 'ObjectRef[0].Show();']
                           + list(lines) + ['stop_chat;'], ints=ints)

    def person(self, obj, key, place=None, main=None, greeting=None):
        """A character standing at a place of game.places.  place None: registered but on no map (see place_now).
        main: a talk() reference.  greeting: one line and an end, instead of a conversation."""
        self._room(obj, key, in_fights=bool(main))
        methods = [('MainConv', main)] if main else []
        if greeting:
            methods.append(('PrintGreetings', self.phrase('%s::PrintGreetings' % key, [say(greeting)])))
            methods.append(('PrintExitUserChoice', self.phrase('%s::PrintExitUserChoice' % key,
                                                               answer('Nothing. (end conversation)', -11))))
        where = 'SetSector(%s, %s);' % (self.town, q(place)) if place else 'SetSector(Object[0:NULL], "random");'
        declare(self.module, obj, STD_SUBJECT, self._lists(key), methods, ['RegisterMe(%s);' % q(key + '.ini'), where])

    def hireable(self, obj, key):
        """A mercenary of the story's own: on no map and in no bar until hired, and with no lines but these."""
        self._room(obj, key)
        quiet = self.phrase('%s::Quiet' % key, [], log=False)
        chat = self.talk(key, [say('I am with you.')] + then('(end conversation)'))
        attrs = self._lists(key) + [(2, 'UsualSector', 'ref(Object[0:NULL])'), (1, 'UsualLocation', q('bar')),
                                    (0, 'MyPrice', '100'), (0, 'SelfPrice', '100')]
        declare(self.module, obj, MERC, attrs,
                [(m, quiet) for m in ['Comment' + c for c in MERC_COMMENTS] + MERC_EVENTS]
                + [('MainConv', chat), ('HiredConv', chat)],
                ['RegisterMe(%s);' % q(key + '.ini'), 'SetSector(Object[0:NULL], "random");'])

    def place_now(self, obj, place):
        """Lines that put a character on the story's map at a place, at once."""
        return ['%s.MySector = %s;' % (obj, self.town), '%s.LocationInSector = %s;' % (obj, q(place)),
                '%s.LoadMe();' % obj]

    def hire(self, obj, place, days=30):
        """Lines that bring a hireable mercenary onto the map and into the squad.  No money is taken."""
        return self.place_now(obj, place) + ['%s.MakeContract(%d);' % (obj, days)]

    def vanish(self, obj):
        """Lines that take a character off the map."""
        return block('if ((%s.Live == 1))' % obj, ['%s.UnloadMe();' % obj, '%s.MySector = Object[0:NULL];' % obj])

    def kill(self, obj):
        """A line that kills a character, on the map or off it."""
        return '%s.KillMe();' % obj

    # --- enemies ---
    def squad(self, name):
        """A hostile squad of the story's own.  Files.soldier(name, ...) must write its .ini."""
        return make_group(self.module, name)

    def spawn(self, squad, place, count=1, on_dead=None, friends=()):
        """Lines that put a squad on the map and turn it on the player.  friends: squads it must not shoot.
        on_dead: a step run once when the whole squad is dead."""
        lines = ['%s.BecomeNeutral(%s);' % (squad, PLAYER), '%s.Resurrect();' % squad,
                 '%s.Count = %d;' % (squad, count), '%s.LocationInSector = %s;' % (squad, q(place)),
                 '%s.MySector = %s;' % (squad, self.town), '%s.LoadMe();' % squad]
        if on_dead:
            lines.append(self.on_killed(squad, on_dead))
        lines += ['%s.BecomeFriend(%s);' % (squad, other) for other in friends]
        return lines + attack(self.module, squad)

    def walk(self, who, place):
        """A line that sends a character or squad walking to a place."""
        return '%s.GotoPlace(%s);' % (who, q(place))

    # --- the map, the start and the end ---
    def lock_exits(self):
        return ['SetMayExitFromSector(0);']

    def unlock_exits(self):
        return ['SetMayExitFromSector(1);', '%s.CanExitFromAnywhere = 1;' % self.town]

    def need_places(self, layout, places):
        have = layout['game'].get('places', {})
        missing = sorted(set(places) - set(have))
        if missing:
            raise SystemExit('%s: the story needs these in game.places: %s' % (layout['name'], ', '.join(missing)))

    def finish(self, begin=None):
        """Declare the story object with its variables and steps.  begin: the step to run once the map has loaded
        in a New Game (the layout needs game.new_game)."""
        module = self.module
        module.initial.append('%s.add_attr(1, "DISPLAYNAME", "%s");' % (self.obj, self.name))
        module.initial += ['%s.add_attr(0, "%s", 0);' % (self.obj, n) for n in self.state]
        module.initial += ['%s.add_method("%s", %s);' % (self.obj, n, p) for n, p in self.steps.items()]
        if begin:
            if module.start is None:
                raise SystemExit('%s: this story starts from New Game: add "new_game" to the layout' % self.name)
            module.start.insert(-1, 'on_event^(-%d, then_event(event_expr((("\\"" + ("Sector loading finished " + '
                                '%s.Name)) + "\\"")), (event_id("T1") + 1)), %s.%s(), 0);'
                                % (module.event_id(), self.town, self.obj, begin))
            module.initial.append('%s.add_attr(0, "CanExitFromAnywhere", 0);' % self.town)


# --- character and inventory files -------------------------------------------------------------------------------

class Files:
    """The files a story needs, made from the player's own copy of the game.  .out: {path in game: bytes}."""

    def __init__(self, game_dir):
        self.stock = inv.Stock(game_dir)
        self.zip_path = game_dir + '/Data/HardLife.zip'
        self.out = {}

    def _read(self, path):
        with zipfile.ZipFile(self.zip_path) as z:
            names = {n.upper(): n for n in z.namelist()}
            if path.upper() not in names:
                raise SystemExit('the game has no %s' % path)
            return z.read(names[path.upper()]).decode('cp1251')

    def actor(self, key, template, name, inventory_file, model=None, calm=False):
        """Data/ActorsINI/<key>.ini: a game character file with our name, inventory, room and (if given) model.
        calm: see steady(); for unarmed people the story needs to be talked to.
        template: a path under ActorsINI without .INI, for example 'HoseMendosa' or 'Bandits/Regular'."""
        text = self._read('ActorsINI/%s.INI' % template)
        changes = [(r'(?m)^(Name\s+)"[^"]*"', q(name)), (r'(?m)^(Default_Hint_Name\s+)"[^"]*"', q(name)),
                   (r'(?m)^(FromFile\s+)"[^"]*"', q(inventory_file)), (r'(?m)^(Room\s+)"[^"]*"', q(key + 'Room'))]
        for pattern, value in changes:
            text, done = re.subn(pattern, lambda m: m[1] + value, text, count=1)
            if not done and 'Room' not in pattern and 'Hint' not in pattern:
                raise SystemExit('%s: nothing matches %s' % (template, pattern))
        if model:
            text, done = re.subn(r'(?m)^Actor\s+"[^"]*"[ \t\r]*\n(OR\s+"[^"]*"[ \t\r]*\n)*',
                                 lambda m: 'Actor  "%s"\r\n' % model, text, count=1)
            if not done:
                raise SystemExit('%s has no Actor line' % template)
        self.out['Data/ActorsINI/%s.ini' % key] = (steady(text) if calm else text).encode('cp1251')

    def gear(self, inventory_file, worn, keep=None):
        """Data/InventoryINI/<inventory_file>: worn is {pocket or pin: item or [items]} (kit/inventory.py)."""
        self.out['Data/InventoryINI/%s' % inventory_file] = self.stock.build(worn, keep=keep)

    def kit(self, holster=None, clip=None, pouch=(), vest=None, extra=None):
        """A belt, pouch and vest with things in them, ready for gear()."""
        stock = self.stock
        belt = stock.container('Basic Belt', {inv.BELT_HOLSTER: [holster] if holster else [],
                                              inv.BELT_CLIP: [clip] if clip else []},
                               {inv.BELT_POUCH: stock.container('Ammo Cartouche6',
                                                                {p: [i] for p, i in zip(inv.POUCH, pouch)})})
        worn = {inv.WAIST: belt,
                inv.VEST: stock.container('VestNew', {p: [i] for p, i in (vest or {}).items()})}
        worn.update(extra or {})
        return worn

    def player_kit(self, worn):
        """Replace the starting gear of all eight preset characters (their dog tag is kept).  It affects every New
        Game while installed."""
        for k in range(8):
            self.gear('Preset/Player%d_Inv.inv' % k, worn,
                      keep=self.stock.kept_items('INVENTORYINI/PRESET/PLAYER%d_INV.INV' % k))

    def soldier(self, key, name, weapon=None, magazine=None, template='Bandits/Regular', model=None, extra=None,
                loadout=None, rich=0.0, role=None):
        """A squad's character file and what it carries.  loadout: a table of kit/loadouts.py ('police', 'security'...),
        which gives guns, spare magazines, armour and sidearms that grow with the game's level; rich: the share of the
        squad's men with the best gear (1 for a squad of one who is to have it).  Without it: the weapon and a spare
        magazine."""
        if loadout:
            if weapon or magazine or extra:
                raise SystemExit('%s: a loadout already says what he carries' % key)
            carried, made = loadouts.file(self.stock, loadouts.Kit(loadout, float(rich), role))
            self.actor(key, template, name, carried, model)
            self.out['Data/InventoryINI/%s' % carried] = made
            return
        self.actor(key, template, name, key + '.inv', model)
        worn = {inv.HANDS: self.stock.item(weapon, magazine)}
        if magazine:
            worn[inv.LEG_LEFT] = self.stock.item(magazine)
        worn.update(extra or {})
        self.gear(key + '.inv', worn)
