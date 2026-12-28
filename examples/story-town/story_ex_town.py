"""The scripted part of ex_town.json: a small made-up job that uses one of everything.  Copy it and change it.

    1. New Game starts on the map; the guide's conversation opens by itself and the exits are locked.
    2. The player picks one of two helpers (one asks for money), who joins the squad.
    3. The clerk hands over a medical kit.  Fifteen seconds later the script kills the foreman.
    4. Two thieves appear and a third walks in.  All three are hostile.
    5. When the first two are dead the guide wants their leader's pistol back, pays, and the exits open.

The layout also has an ordinary quest ("game.quests": the trader's back lot), made by quest.py on its own.
quest.py finds this file because it is beside the layout and named story_<map name>.py.
"""
import inventory as inv
from storylib import (PLAYER, Files, Story, answer, bark, block, call, note, objective, popup, q, say, then, when)

TITLE = 'The stolen pistol'
PROOF = 'Pistol CZ 75B (.40 S&W)'       # what only the thieves' leader carries
PRICE = 100                              # what the second helper asks

# helper: key, name, model, how the guide offers them, what they say on joining
HELPERS = [
    ('ExHelperA', 'First helper', '012_Savage', 'The first one. No charge.', 'Ready when you are.'),
    ('ExHelperB', 'Second helper', '018_Scalpel', 'The second one, for 100.', 'Paid is paid. Lead on.'),
]
# talker or bystander: key, name, model
TALKERS = [('ExGuide', 'Guide', '251_barmen_01'), ('ExClerk', 'Clerk', '281_student_01'),
           ('ExForeman', 'Foreman', '266_father')]
CROWD = [('ExBystander1', 'bystander1', '282_civil_01'), ('ExBystander2', 'bystander2', '284_civil_02'),
         ('ExBystander3', 'bystander3', '281_student_02')]
PLACES = ['guide', 'clerk', 'foreman', 'helper', 'boss', 'thug', 'runner', 'runner_to'] + [c[1] for c in CROWD]


def files(game_dir, layout):
    """Character and inventory files, made from the player's own copy of the game."""
    f = Files(game_dir)
    for key, name, model in TALKERS:
        f.actor(key, 'HoseMendosa', name, 'civilian.inv', model)
    for key, _, model in CROWD:
        f.actor(key, 'HoseMendosa', 'Townsperson', 'civilian.inv', model)

    def pistol():
        clip = 'Pistol clip (Glock 17/17)'
        return f.stock.item('Pistol Glock 17 (9mm)', clip), f.stock.item(clip)

    gun, spare = pistol()
    for key, name, model, *_ in HELPERS:
        f.actor(key, 'MazzyLiklik', name, key + '.inv', model)
        f.gear(key + '.inv', f.kit(gun, spare, [f.stock.item('Field Paramedic Kit')], {33: spare}))

    f.soldier('ExBoss', 'Thief', PROOF, 'Pistol clip (CZ 75/15)')
    f.soldier('ExThug', 'Thief', 'Submachine-gun UZI (9mm)')
    f.soldier('ExRunner', 'Thief', 'Pistol Taurus PT 92 (9mm)')

    clip = 'Pistol clip (Beretta 92FS/15)'
    f.player_kit(f.kit(f.stock.item('Pistol Beretta 92FS (9mm)', clip), f.stock.item(clip),
                       [f.stock.item('Field Paramedic Kit')],
                       {33: f.stock.item(clip), inv.VEST_LEFT: f.stock.item('Cuchillo de Combate')}))
    return f.out


def add(module, layout, town):
    s = Story(module, town, 'ExStory', ['Stage', 'Picked', 'ClerkDone', 'ShotDone', 'FoesLeft', 'RunnerSaid',
                                        'SawBoss', 'BystandersDead', 'Done'])
    s.need_places(layout, PLACES)
    s.reserve('Begin', 'Greet', 'Incident', 'FoeDown', 'RunnerDown', 'BystanderDied', 'Tick', 'End')

    # --- object names first: steps and conversations refer to people declared later ---
    guide, clerk, foreman = (s.new(t[0]) for t in TALKERS)
    helpers = [s.new(h[0]) for h in HELPERS]
    crowd = [s.new(c[0]) for c in CROWD]
    boss, thug, runner = (s.squad(n) for n in ('ExBoss', 'ExThug', 'ExRunner'))

    # --- the guide: a different conversation at each stage ---
    def join(k):
        key, name, _, _, joined = HELPERS[k]
        return s.hire(helpers[k], 'helper') + ['%s = 1;' % s.Picked, bark(name, joined)]

    enough = block('if (!((%s.GetMoney() < %d)))' % (PLAYER, PRICE), answer(HELPERS[1][3], 2))
    choose = s.phrase('ExGuide::Choose', [say('One of them will walk with you. Which?')]
                      + answer(HELPERS[0][3], 1) + enough
                      + when({1: join(0), 2: ['%s.DecMoney(%d);' % (PLAYER, PRICE)] + join(1)}))
    opening = s.phrase('ExGuide::Opening', [say('Good, someone new. Somebody stole my pistol. What do you need?')]
                       + answer('Who is in charge here?', 1) + answer('I need a second pair of hands.', 2)
                       + when({1: [say('The foreman by the fountain. He knows everyone.')]
                               + then('I also need a second pair of hands.'), 2: []})
                       + [call(choose)]
                       + [say('Now go and see the clerk at the kiosk.')] + then('On my way.')
                       + ['%s = 1;' % s.Stage, objective(TITLE, 'See the clerk at the kiosk.')])

    # who has the pistol: the player or anyone in the squad
    has = ['local_int[0] = %s.HasItem(%s);' % (PLAYER, q(PROOF))]
    has += block('for (local_int[1] = 1; !((local_int[1] > %s.MyTeam.size())); local_int[1]++)' % PLAYER,
                 ['local_obj[0] = %s.MyTeam.get(local_int[1]);' % PLAYER]
                 + block('if ((local_obj[0].HasItem(%s) == 1))' % q(PROOF), ['local_int[0] = 1;']))
    paid = block('if ((%s > 0))' % s.BystandersDead, [say('People who had no part in it are dead. Remember that.')]
                 + then('I will.'))
    paid += [say('That is mine. Here is your money, and the roads are yours.')] + then('Thank you.') + [
        '%s.AddMoney(400);' % PLAYER, '%s.ChangeReputation(2);' % PLAYER, '%s = 1;' % s.Done, s.later(2, 'End')]
    report = s.phrase('ExGuide::Report', has + ['if ((local_int[0] == 1)) {'] + ['    ' + line for line in paid]
                      + ['} else {', '    ' + say('Bring me the pistol their leader carries.'),
                         '    answer ("All right. (end conversation)", -3) {', '', '    };', '    wait_choice;', '};'],
                      ints=2, objs=1)

    def run(phrase):
        return [call(phrase), 'stop_chat;']

    main = block('if ((%s == 0))' % s.Stage, run(opening))
    main += block('if (((%s == 2) && (%s == 0)))' % (s.Stage, s.Done), run(report))
    main += [say('Keep your eyes open.')] + then('(end conversation)')

    # --- the clerk: gives an item and starts the clock ---
    errand = block('if (((%s == 1) && (%s == 0)))' % (s.Stage, s.ClerkDone),
                   [say('The guide sent you? Take this, you may want it.')] + then('Thank you.')
                   + ['%s.AddItem(%s);' % (PLAYER, q('Field Paramedic Kit')), '%s = 1;' % s.ClerkDone,
                      s.later(15, 'Incident'), 'stop_chat;'])
    errand += [say('Nice day for it.')] + then('(end conversation)')

    # --- the people ---
    s.person(guide, 'ExGuide', 'guide', main=s.talk('ExGuide', main))
    s.person(clerk, 'ExClerk', 'clerk', main=s.talk('ExClerk', errand))
    s.person(foreman, 'ExForeman', 'foreman', greeting='Busy. Come back later.')
    for obj, (key, place, _) in zip(crowd, CROWD):
        s.person(obj, key, place, greeting='Good day.')
    for obj, helper in zip(helpers, HELPERS):
        s.hireable(obj, helper[0])

    # --- the sequence ---
    begin = ['if ((%s == 1)) {' % s.Done, '    exit;', '};'] + s.lock_exits()
    # if the preset characters' new gear did not reach the player, hand something over
    begin += block('if ((%s.HasItem("Basic Belt") == 0))' % PLAYER,
                   ['%s.AddItem(%s);' % (PLAYER, q(item)) for item in
                    ('Basic Belt', 'Pistol Beretta 92FS (9mm)', 'Pistol clip (Beretta 92FS/15)')])
    begin += [objective(TITLE, 'Talk to the guide.')]
    begin += [s.on_killed(guide, 'End')]                        # without the guide the job cannot go on
    begin += [s.on_killed(obj, 'BystanderDied') for obj in crowd]
    begin += [s.later(1, 'Greet'), s.later(2, 'Tick')]
    s.write('Begin', begin)
    s.write('Greet', block('if ((%s.Live == 1))' % guide, ['%s.MainConv();' % guide]))

    incident = block('if ((%s == 1))' % s.ShotDone, ['exit;']) + ['%s = 1;' % s.ShotDone]
    incident += [popup('FOREMAN: Hey! What are you doing with that?'), s.kill(foreman),
                 popup('A single shot. The foreman falls.'),
                 note(TITLE, 'Somebody shot the foreman.'), '%s = 2;' % s.FoesLeft]
    # each squad names the ones already there as friends, so that they do not shoot each other
    incident += s.spawn(boss, 'boss', on_dead='FoeDown')
    incident += s.spawn(thug, 'thug', on_dead='FoeDown', friends=[boss])
    incident += s.spawn(runner, 'runner', on_dead='RunnerDown', friends=[boss, thug])
    incident += [s.walk(runner, 'runner_to'), objective(TITLE, 'Deal with the thieves.')]
    s.write('Incident', incident)

    s.write('FoeDown', ['%s--;' % s.FoesLeft] + block('if (!((%s > 0)))' % s.FoesLeft, [
        '%s = 2;' % s.Stage, objective(TITLE, "Take the stolen pistol to the guide.")]))
    s.write('BystanderDied', ['%s++;' % s.BystandersDead])
    s.write('RunnerDown', block('if ((%s == 0))' % s.RunnerSaid,
                                ['%s = 1;' % s.RunnerSaid, popup('That one only ran their errands.')]))

    # once a second: the first time the player can see the leader, say so
    look = ['local_int[0] = %s.LocalIDList.get(1);' % boss]
    look += block('if (((GetDistanceFromMonster(%s.LocalID, local_int[0]) < 30) && '
                  '(CanSee(%s.LocalID, local_int[0]) == 1)))' % (PLAYER, PLAYER),
                  ['%s = 1;' % s.SawBoss, bark('Guide', 'That one gives the orders!')])
    tick = block('if ((%s == 1))' % s.Done, ['exit;'])
    tick += block('if (((%s == 1) && (%s == 0)))' % (s.ShotDone, s.SawBoss),
                  block('if ((%s.LocalIDList.size() > 0))' % boss, look))
    s.write('Tick', tick + [s.later(1, 'Tick')], ints=1, log=False)

    s.write('End', ['%s = 1;' % s.Done] + s.unlock_exits()
            + [popup('That is the end of the example. The exits are open.')])

    s.finish(begin='Begin')
