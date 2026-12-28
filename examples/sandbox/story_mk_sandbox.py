"""The sandbox: one tester who does one thing to the yard for each reply, to see what it looks and sounds like."""
from storylib import PLAYER, Files, Story, answer, call, popup, q, say, then, when

VICTIMS = ('victim_a', 'victim_b', 'victim_c')
MODEL = '282_civil_01'
# name: (object file of the game, x, height, z as in the sector's .places file)
PROPS = {'prop': ('Hardlife\\Objects\\i_locker.obj', -79.0, -8.2, -98.0),       # metal
         'crate': ('Objects\\box1.obj', -79.0, -8.2, -100.5),                  # wood
         'jeep': ('Objects\\car_willys.obj', -85.0, -8.2, -100.5)}             # a vehicle


def files(game_dir, layout):
    f = Files(game_dir)
    f.actor('SbTester', 'HoseMendosa', 'Tester', 'civilian.inv', '251_barmen_01')
    for k, spot in enumerate(VICTIMS):
        f.actor('SbVictim%d' % k, 'HoseMendosa', 'Victim %s' % 'ABC'[k], 'civilian.inv', MODEL)
    f.soldier('SbDummy', 'Thief', 'Pistol Taurus PT 92 (9mm)')
    return f.out


def add(module, layout, town):
    s = Story(module, town, 'SbStory', ['Prop'])
    s.need_places(layout, ['tester', 'victim_d'] + list(PROPS) + list(VICTIMS))
    s.reserve('Begin', 'Script', 'BlastA', 'BlastB', 'Dummy', 'ForceDummy', 'PropGone',
              *['Place_' + n for n in PROPS], *['Blast_' + n for n in PROPS], 'Grenade_crate')
    tester = s.new('SbTester')
    victims = [s.new('SbVictim%d' % k) for k in range(3)]
    dummy = s.squad('SbDummy')

    menu = ([say('What shall I try? Watch the yard.')]
            + answer('1. Kill Victim A by script, nothing else.', 1)
            + answer('2. Set off TNT beside Victim B.', 2)
            + answer('3. Set off a hand grenade beside Victim C.', 3)
            + answer('4. Bring in a dummy, then force-kill it.', 4)
            + answer('5. Put a metal locker in the yard.', 5)
            + answer('6. TNT on the locker.', 6)
            + answer('7. Put a wooden crate in the yard.', 7)
            + answer('8. Hand grenade on the crate.', 8)
            + answer('9. TNT on the crate.', 9)
            + answer('10. Put a jeep in the yard.', 10)
            + answer('11. TNT on the jeep.', 11)
            + answer('Nothing. (end conversation)', 12)
            + when({1: [s.later(2, 'Script')], 2: [s.later(2, 'BlastA')], 3: [s.later(2, 'BlastB')],
                    4: [s.later(2, 'Dummy')], 5: [s.later(1, 'Place_prop')], 6: [s.later(2, 'Blast_prop')],
                    7: [s.later(1, 'Place_crate')], 8: [s.later(2, 'Grenade_crate')], 9: [s.later(2, 'Blast_crate')],
                    10: [s.later(1, 'Place_jeep')], 11: [s.later(2, 'Blast_jeep')], 12: []}))
    s.person(tester, 'SbTester', 'tester', main=s.talk('SbTester', menu))
    for obj, k, spot in zip(victims, range(3), VICTIMS):
        s.person(obj, 'SbVictim%d' % k, spot, greeting='I have a bad feeling about this yard.')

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
        s.write('Place_' + name, ['DoLua("AddSmallCover(\'%s\',%g,%g,%g)");'
                                  % (mesh.replace('\\', '\\\\'), px, py, pz)])
        s.write('Blast_' + name, ['MakeExplosion("%s", "TNT");' % name])
    s.write('Grenade_crate', ['MakeExplosion("crate", "Offensive Hand Grenade RGD-5");'])
    s.write('Begin', [listen, '%s.MainConv();' % tester])
    s.finish(begin='Begin')
