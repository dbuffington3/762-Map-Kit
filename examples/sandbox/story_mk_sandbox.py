"""The sandbox: one tester who does one thing to the yard for each reply, to see what it looks and sounds like."""
from storylib import PLAYER, Files, Story, answer, call, popup, q, say, then, when

VICTIMS = ('victim_a', 'victim_b', 'victim_c')
MODEL = '282_civil_01'
# name: (object file of the game, x, height, z as in the sector's .places file)
PROPS = {'prop': ('Hardlife\\Objects\\i_locker.obj', -79.0, -8.2, -98.0),       # metal
         'crate': ('Hardlife\\Objects\\fence_small.obj', -79.0, -8.2, -100.5),                  # wooden fence
         'jeep': ('Objects\\car_willys.obj', -85.0, -8.2, -100.5)}             # a vehicle

# A rifle shot.  Read from HLA.exe: Play3dSound(file, x, y, z, full, silent) or Play3dSound(file, number, full,
# silent), where number is a character's and full/silent are the distances at which it is at full volume and at none.
# With exactly four arguments the second is taken as a character's number: a coordinate there CRASHES the game, and
# without the two distances it is silent.  [[ ]] keeps the backslashes.
GUN = r'[[Sounds\\Weapon\\Shoot\\SVD.WAV]]'


def files(game_dir, layout):
    f = Files(game_dir)
    f.actor('SbTester', 'HoseMendosa', 'Tester', 'civilian.inv', '251_barmen_01')
    for k, spot in enumerate(VICTIMS):
        f.actor('SbVictim%d' % k, 'HoseMendosa', 'Victim %s' % 'ABC'[k], 'civilian.inv', MODEL)
    for key, name in (('SbDirector', 'Director'), ('SbWalker', 'Walker'), ('SbMate', 'Mate')):
        f.actor(key, 'HoseMendosa', name, 'civilian.inv', MODEL)
    f.soldier('SbDummy', 'Thief', 'Pistol Taurus PT 92 (9mm)')
    return f.out


def people(s, layout, town):
    """The second person to talk to: what can be done with a companion, a bystander and your own soldier,
    by the quest script and by Lua."""
    s.need_places(layout, ['director', 'walker', 'companion', 'walk_a', 'walk_b'])
    s.reserve('MateIn', 'MateOut', 'MateWalk', 'MateBack', 'QuestWalk', 'LuaWalk', 'HeroWalk', 'Snap', 'LuaSay',
              'Count')
    director, walker, mate = s.new('SbDirector'), s.new('SbWalker'), s.new('SbMate')
    steps = ['MateIn', 'MateOut', 'MateWalk', 'MateBack', 'QuestWalk', 'LuaWalk', 'HeroWalk', 'Snap', 'LuaSay', 'Count']
    labels = ['A companion joins the squad.', 'Companion leaves the squad.',
              'Send the companion to the far left corner.', 'Companion rejoins.',
              'Walker: go to the far right corner (quest script).', 'Walker: go to the far left corner (Lua).',
              'Send my own soldier to the far left corner.', 'Put the walker in the right corner at once.',
              'Lua: make the walker speak.', 'Lua: how many are in my squad?']
    menu = [say('People tests. Pick one, then watch.')]
    for k, label in enumerate(labels):
        menu += answer('%d. %s' % (k + 1, label), k + 1)
    menu += answer('Nothing. (end conversation)', 0)
    cases = {k + 1: [s.later(1, step)] for k, step in enumerate(steps)}
    cases[0] = []
    s.person(director, 'SbDirector', 'director', main=s.talk('SbDirector', menu + when(cases)))
    s.person(walker, 'SbWalker', 'walker', greeting='Just standing here.')
    s.hireable(mate, 'SbMate')

    s.write('MateIn', s.hire(mate, 'companion') + [popup('The companion joined.')])
    s.write('MateOut', ['%s.DelFromTeam(%s);' % (PLAYER, mate), popup('The companion was taken out of the squad.')])
    s.write('MateWalk', ['%s.GoToPlace("walk_a");' % mate])
    s.write('MateBack', ['%s.AddToTeam(%s);' % (PLAYER, mate), popup('The companion was put back.')])
    s.write('QuestWalk', ['%s.GoToPlace("walk_b");' % walker])
    s.write('LuaWalk', [lua('UserFuncs.GoToPlace(', walker, ",'walk_a')")])
    s.write('HeroWalk', ['GoToPlace(%s.LocalID, "walk_a");' % PLAYER])
    s.write('Snap', ['SetToPlace(%s.ININame, "walk_b");' % walker])
    s.write('LuaSay', [lua('GetMonsterByID(', walker, "):Say('Lua is talking through me.')")])
    s.write('Count', ['ShowDialog(("Squad members: " + DoLua("return tostring(#GetPlayerSquadMembers())")), 4);'])


def told(what, code):
    """Run Lua and show what it answered: whether the call failed, and the number of the new object."""
    return 'ShowDialog(("Lua, %s: " + DoLua("%s")), 4);' % (what, code)


def lua(before, who, after):
    """A line that runs Lua with a character's number in the middle."""
    return 'DoLua((("%s" + %s.LocalID) + "%s"));' % (before, who, after)


def add(module, layout, town):
    s = Story(module, town, 'SbStory', ['Prop'])
    s.need_places(layout, ['tester', 'victim_d'] + list(PROPS) + list(VICTIMS))
    s.reserve('Begin', 'Script', 'BlastA', 'BlastB', 'Dummy', 'ForceDummy', 'PropGone',
              *['Place_' + n for n in PROPS], *['Blast_' + n for n in PROPS], 'Grenade_crate', 'PlaceMatrix', *['Big_' + n for n in PROPS], 'ShotA', 'ShotB', 'ShotC', 'Script_b', 'ShotMe', 'ShotNear', 'ShotFar')
    tester = s.new('SbTester')
    victims = [s.new('SbVictim%d' % k) for k in range(3)]
    dummy = s.squad('SbDummy')

    menu = ([say('What shall I try? Watch the yard.')]
            + answer('1. Kill Victim A by script, nothing else.', 1)
            + answer('2. Set off TNT beside Victim B.', 2)
            + answer('3. Set off a hand grenade beside Victim C.', 3)
            + answer('4. Bring in a dummy, then force-kill it.', 4)
            + answer('5. Put a power box in the yard.', 5)
            + answer('6. TNT on the power box.', 6)
            + answer('7. Put concertina wire in the yard.', 7)
            + answer('8. Hand grenade on the wire.', 8)
            + answer('9. TNT on the wire.', 9)
            + answer('10. Put a jeep in the yard.', 10)
            + answer('11. TNT on the jeep.', 11)
            + answer('12. Put a power box by the Lua way (position matrix).', 13)
            + answer('13. Five TNT at once on the jeep.', 14)
            + answer('14. Five TNT at once on the power box.', 15)
            + answer('15. Five TNT at once on the wire.', 16)
            + answer('16. Rifle shot, at Victim B\'s spot.', 17)
            + answer('17. Rifle shot, at Victim B himself.', 18)
            + answer('18. Rifle shot, and Victim B falls.', 19)
            + answer('19. Rifle shot, heard at my own soldier.', 20)
            + answer('20. Rifle shot from 200 metres off, short carry.', 21)
            + answer('21. Rifle shot from 200 metres off, long carry.', 22)
            + answer('Nothing. (end conversation)', 12)
            + when({1: [s.later(2, 'Script')], 2: [s.later(2, 'BlastA')], 3: [s.later(2, 'BlastB')],
                    4: [s.later(2, 'Dummy')], 5: [s.later(1, 'Place_prop')], 6: [s.later(2, 'Blast_prop')],
                    7: [s.later(1, 'Place_crate')], 8: [s.later(2, 'Grenade_crate')], 9: [s.later(2, 'Blast_crate')],
                    10: [s.later(1, 'Place_jeep')], 11: [s.later(2, 'Blast_jeep')], 12: [],
                    13: [s.later(2, 'PlaceMatrix')],
                    14: [s.later(2, 'Big_jeep')], 15: [s.later(2, 'Big_prop')], 16: [s.later(2, 'Big_crate')],
                    17: [s.later(2, 'ShotA')], 18: [s.later(2, 'ShotB')], 19: [s.later(2, 'ShotC')],
                    20: [s.later(2, 'ShotMe')], 21: [s.later(2, 'ShotNear')], 22: [s.later(2, 'ShotFar')]}))
    s.person(tester, 'SbTester', 'tester', main=s.talk('SbTester', menu))
    for obj, k, spot in zip(victims, range(3), VICTIMS):
        s.person(obj, 'SbVictim%d' % k, spot, greeting='I have a bad feeling about this yard.')

    people(s, layout, town)

    s.write('Script', [s.kill(victims[0]), popup('Victim A was killed by script.')])
    s.write('BlastA', ['MakeExplosion("victim_b", "TNT");'])
    s.write('BlastB', ['MakeExplosion("victim_c", "Offensive Hand Grenade RGD-5");'])
    s.write('Dummy', ['%s.BecomeNeutral(%s);' % (dummy, PLAYER), '%s.Resurrect();' % dummy, '%s.Count = 1;' % dummy,
                      '%s.LocationInSector = "victim_d";' % dummy, '%s.MySector = %s;' % (dummy, town),
                      '%s.LoadMe();' % dummy, s.later(4, 'ForceDummy')])
    s.write('ForceDummy', ['ForceKillByID(%s.LocalIDList.get(1));' % dummy, popup('The dummy was force-killed.')])
    listen = 'on_event^(-%d, event_id("\\"smallcover destroy\\""), %s.PropGone(), 0);' % (module.event_id(), s.obj)
    s.write('PropGone', ['ShowDialog(("The script was told this was destroyed: " + StringFlag[1:EventStrParm1]), 4);',
                         listen])
    for name, (mesh, px, py, pz) in PROPS.items():
        # [[ ]]: the quest script halves backslashes, and Lua reads the one left over as an escape.  Encrypted
        # object files (the game's Objects\box1.obj) crash the game; only the readable ones work.
        place = "local ok, a = pcall(AddSmallCover, [[%s]], %g, %g, %g)" % (mesh.replace('\\', '\\\\'), px, py, pz)
        s.write('Place_' + name, [told(name, place + " return tostring(ok) .. ' ' .. tostring(a)")])
        s.write('Blast_' + name, ['MakeExplosion("%s", "TNT");' % name])
    for name in PROPS:
        s.write('Big_' + name, ['MakeExplosion("%s", "TNT");' % name] * 5)
    shot = 'DoLua("Play3dSound(%s, -82, -8.2, -95, 20, 200)");' % GUN
    s.write('ShotA', [shot])
    s.write('ShotB', [lua('Play3dSound(%s, ' % GUN, victims[1], ', 20, 200)')])
    s.write('ShotC', [shot, s.later(1, 'Script_b')])
    s.write('Script_b', [s.kill(victims[1])])
    s.write('ShotMe', [lua('Play3dSound(%s, ' % GUN, PLAYER, ', 20, 200)')])
    for name, carry in (('ShotNear', '20, 200'), ('ShotFar', '500, 700')):
        s.write(name, ['DoLua("Play3dSound(%s, -82, -8.2, 105, %s)");' % (GUN, carry)])
    s.write('Grenade_crate', ['MakeExplosion("crate", "Offensive Hand Grenade RGD-5");'])
    s.write('PlaceMatrix', [told('locker (matrix)', "local t = Matrix4x4.Copy(Matrix4x4.Ident) Matrix4x4.SetPos(t, {-81, -8.2, -99}) local ok, a = pcall(AddSmallCover, [[Hardlife\\\\Objects\\\\i_locker.obj]], t) return tostring(ok) .. ' ' .. tostring(a)")])
    s.write('Begin', [listen, '%s.MainConv();' % tester])
    s.finish(begin='Begin')
