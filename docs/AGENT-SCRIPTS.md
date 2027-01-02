# Agent instructions: scripted events, endings, New Game and Lua

Read [AGENT-STORY.md](AGENT-STORY.md) first. Tags: **[game]** seen working in the game (in the village quest or in
a long story played from New Game); **[shipped]** written as the game's own scripts do it and compiles, not
confirmed in the game; **[unknown]** not established. A tag is for the script call; the helper around it may not
have run.

## Where the script runs

The kit adds text to the game's `HardLife` quest module and compiles the whole module. A **step** (phrase) is a
function; a story keeps its variables and steps on one script object, so saves hold the variables and pending
events. Saves hold no script code: a changed step takes effect in an existing save the next time it runs (read from
the engine's save code), but new objects, characters and start-up registrations need a **new game**.

## Timed and event-driven steps

| Line (helper) | Runs the step |
|---|---|
| `s.later(seconds, 'Name')` | after that much play time (`T1`) **[game]** |
| `s.soon('Name')` | after one real second (`T0`), also while the game is paused **[game]** |
| `s.on_killed(obj, 'Name')` | when a character or squad is dead **[shipped]**; the same event ends the layout's quests **[game]** |
| `s.finish(begin='Name')` | one second after the map has loaded in a New Game **[game]** |
| `s.do('Name')` | now |

To watch for something (distance, an item, a line of sight), let a step schedule itself again every second and
`write` it with `log=False`. Stop it with a variable, and set the next timer first, so nothing later in the step can
end the chain:

```python
tick = block('if ((%s == 1))' % s.Done, ['exit;']) + [s.later(1, 'Tick')] + checks
s.write('Tick', tick, log=False)
```

`write(name, lines, ints=, objs=)` declares how many `local_int[]` and `local_obj[]` the lines use, at most 31 and 7. Steps
run by a timer have them too. They do not start at 0: set each before you read it.

**In the script text the number of integers goes in the field called `strs`:** `[locals: ints=0, strs=3, objs=1]` makes
`local_int[0]` to `[2]` and one `local_obj`. The compiler's two names are swapped; the game reads them so, and all the steps
it ships fit. With the count in `ints`, every `local_int` is one and the same number and the log in `<game>/Log` fills with
`Local variable ID is out of range` **[game]**. The kit's writers do it right (`quest.locals_header`).

To send a man somewhere use `GoToPlace(who.LocalIDList.get(1), "place")`. He goes when he has nothing else to do, so it never
breaks off a fight. He keeps one such order; a new one replaces it. Give it again every few seconds if it matters.

Useful tests the game's scripts use: `GetDistanceFromMonster(a.LocalID, b) < 30`, `CanSee(a.LocalID, b) == 1`,
`who.Live == 1`, `who.Loaded == 1` (on the map now), `squad.LocalIDList.get(1)` (its first member).

Run-once steps need their own flag: `if ((done == 1)) { exit; };` then set it. Two events can call the same step.

### The number on a timer (read this before writing one)

In `on_event^(-N, condition, action, 0)` the number `N` is not just a name (read in the engine's code):

| part of N | meaning |
|---|---|
| bit 0 | the timer **repeats for ever** |
| bit 1 | the action's arguments are read when it fires, not when it is set |
| bits 2-15 | the id that `clear_event` matches |

So use only **multiples of 4** for a one-shot (`module.event_id()` does), unique in the module. A repeating timer
whose action also sets the timer again doubles the number of copies every second: the game slows to a crawl and any
window it opens comes back for ever. Pending timers are stored in save games, so test a timer fix with a new game.
`T1` counts seconds of game time and stops while the game is paused or a menu is open (never delay hostility with it); `T2` game hours; `T0` real seconds; `T3` every
frame. Besides `event_id("T1") + seconds`, a condition can be a named event, such as
`"Killed finally " + who.ININame`, `"Sector loading finished " + sector.Name` or `who.ININame + " reached " + place`.
**[shipped]** How `T1` behaves under time compression is **[unknown]**.

A step that sets a timer for **itself** must use the number it will really get: `module.fixed.get(title)` if an earlier
install had it, else the next free one. Taking the next free one always made the strolls of every map call a step of
another quest.

### Adding to a script that has saves

A save holds no script code, but it does hold **step numbers**: each object's methods and each pending event. Steps
are numbered in the order they are written, so a step inserted in the middle makes an old save call the wrong one.

- `module.add_late(name, lines, obj=None, method=None)` writes the step after all the steps written in the normal
  way, and returns the `call Phrase[n]();` line to put in an existing step. Because the call is by number, it also
  works on a save whose object has no such method. With `obj` and `method`, New Game also adds it as a method.
- `kit/population.py` writes its reinforcement steps after every `add_late` step, and a map marked `"late": true` has
  its roaming steps written before them. So **a new `add_late` step or late map still renumbers reinforcements** (and a
  late map renumbers `add_late` steps too): start a new game if a save may hold one of those events or methods.

## Windows, speakers and pictures

**A conversation with someone who is not on the map** (a phone or radio call): declare them with
`s.person(obj, key, None, main=s.talk(key, lines))` and run `obj.MainConv();` from a timed step or a fight event.
**[game]** (the method is the game's own incoming phone call).

- The window pauses the game while it is open, and leaves it paused. To open the next speaker's window, use
  `s.soon` (a `T1` timer would wait until the player unpauses). **[game]**
- To leave the game paused after a window, schedule, before opening it, a step that does `HardPauseGame();`.
- Make the call the last thing a step does. Whether lines after it run is not proven.
- No shipped script changes speaker inside a window: open a second window from a timer set by the reply.
- For a whole tree with replies that go back, keep the node number in an attribute of a script object and loop
  `while` it is above 0; another script opens it anywhere by setting the number first.

**A picture in the window:** `SetDisplayImage("bmp\\Quest\\Name.jpg");` and `ClearDisplayImage();`, with the file in
`Data\BMP\Quest`. The shipped `.jpg` files there are really DDS (DXT1), about 130 by 140 pixels. The call is
ignored until the window is up, so have the player answer once before it. **[shipped]**

## Popups, messages and the journal

**Journal kinds:** `PrintToJournalExact(1, title, text)` adds to a job that is open; kind `2` files the whole title under
Completed. Write everything with kind 1 until the job is over: one kind-2 line at accept time and the job never shows
under Current. **[game]**

| Helper | Shows | Tag |
|---|---|---|
| `popup(text)` | a box the player closes (`ShowDialog(text, 4)`; type 3 is yes/no, returning 1 for yes) | **[shipped]** |
| `bark(name, text)` | a line in the message log, stops nothing | **[shipped]** |
| `objective(title, text)` | a journal entry under an open job (`PrintToJournalExact` type 1) | **[game]** |
| `note(title, text)` | type 2: finished jobs and thoughts (3 is failed, 4 a note on a person) | **[game]** for type 2 |

Whether timers run while a popup is open is **[unknown]**. Do not start a short countdown right before one.

## Killing a character by script

```python
s.kill(clerk)             # clerk.KillMe();
```

`KillMe` on a living character who is on the map kills them on the spot; off the map it marks them dead and raises
the same "Killed" events. It does nothing to someone already dead. **[shipped]** (read from the base script's
`StdSubject::KillMe`). There is no shooter and no shot; what it looks and sounds like is **[unknown]**. To stage a
sudden death in front of the player:

1. Have the victim stand where the player can see, with a one-line greeting.
2. Trigger from a conversation: `s.later(15, 'Incident')`.
3. In the step: set the run-once flag; a popup to hold attention; `s.kill(victim)`; a popup or journal note saying
   what was seen; take any "killer" off the map with `s.vanish`; then spawn the squads.

The victim must have been declared with `s.person`, be on the map, and not be needed later.

## Exit locks and endings

- `s.lock_exits()` and `s.unlock_exits()`: `SetMayExitFromSector(0|1)` and the town's `CanExitFromAnywhere`.
  **[shipped]** Test that the player is not trapped: unlock on **every** way the story can end, including the death
  of whoever hands out the next step.
- An ending is a step: set `Done`, unlock, pay (`player.AddMoney(n)`, `player.ChangeReputation(n)`), journal note,
  popup.
- To move the campaign on, the game's scripts use `Object[11:StratAI].SetCurrentGameLevel(n)`; it raises enemy gear
  and quality ([AI.md](AI.md)). **[shipped]**
- Movies and ending the game (`ShowMovie`, `EndGame`) exist in the game's scripts; the kit does not use them.
  **[unknown]**

## Taking over New Game

```json
"new_game": {"place": "start", "money": 500, "journal": "I have arrived.", "open_borders": false}
```

The kit rewrites the step Hard Life runs on "Start game": the squad is put at that place of your town, the quest
set is switched on, the money is added, the journal line written and the map loaded. **[game]**

- One installed map only. It must be a town.
- The normal opening is **gone** while installed: its movie, its first camp, its first fight and everything that
  step set up. How the rest of the campaign then behaves is **[unknown]**.
- `"open_borders": true` removes the original army checkpoint on the world map, for a campaign on
  [your own map](WORLDMAP.md). **[game]**
- `s.finish(begin='Begin')` hooks your first step to the map having loaded.
- If you replace the preset characters' gear, check `player.HasItem(...)` in `Begin` and hand the items over if it
  did not arrive.

## A shared safehouse, shop and containers

Built by `kit/safehouse.py` (its docstring lists the keys) and the `stash_crate` asset. **Compiled and installed;
not tried in the game.**

- **Container:** `{"asset": "stash_crate", "at": [x, z], "options": {"box": "MYSTASH"}}`. The solid copy of the
  crate carries `DO OPEN MYSTASH 0`, as the game's own lockers do, and `make_map.py` installs an empty
  `Data\SHOPINI\MYSTASH.INI`. The game keeps the contents in the save. A box belongs to its map.
- **One safehouse for every door:** the safehouse layout has `"game": {"safehouse": {"arrive": ..., "keeper": ...,
  "keeper_place": ..., "ask": ..., "yes": ..., "no": ...}}` and the keeper in `game.npcs`. A town with a way in has
  `"game": {"safehouse_doors": {"<door id>": "<place outside it>"}}`, and its story adds the lines
  `safehouse.enter(module, "<door id>")` to a reply. The keeper sends the squad back to the door it used.
- **Reading a reply:** every reading of `wait_choice` waits for a pick of its own. After the `answer` lines use
  one `switch (wait_choice) { when (n) {...} };` (`storylib.when`). Writing `wait_choice;` and then testing
  `wait_choice` again waits twice: the player's pick seems to do nothing.
- **Moving the squad:** `PLAYER.SetSector(town, place)` then `call Phrase[1286](ObjectRef[21] = town);`, from a
  timed event so that the conversation window has closed first. The game's own quests do the same.
- **Shop:** `"shop"` and `"sellers"` under `"safehouse"` give the keeper and other named people a trade screen. The
  script registers the shop file once (`RegisterShop`), keeps its name in the save, tops up the listed counts
  (`SetNumberOfItemInShop`) and opens it (`CallShop`).
  - Each line of the shop file has a game level; the game shows lines up to the player's level.
  - `"like"` borrows the whole list of one of the game's traders, with its levels and prices. Check that each
    borrowed gun has a magazine or box that fits: a trader's own list may leave one out. Prices under 1 are raised
    to `floor_price`. How many of a borrowed item appear is left to the game.
  - **Order desk:** `"orders"` maps a supplier's name to patterns of item names. Those lines stay at a count of
    zero until the story adds `safehouse.meet(module, "<supplier>")`, and cost `"markup"` times more.

## Test jumps

`kit/testjumps.py` adds "[TEST]" replies that send the squad straight to the next map in a quest chain.  One switch,
the environment variable `MAPKIT_TEST_JUMPS` (1 on, 0 or unset off), and a layout table `game.test_jumps`; the
module's docstring gives the format.  Start a New Game after switching.  A jump with `"every": <place>` instead of
`"map"` offers a menu of all the battle maps, eight names to a page.

**The map menu item.**  With the switch on, the player also holds "[TEST] Map menu" in the quest pocket.  Right-click
it and choose "[TEST] Jump to a map": every battle map (eight names to a page), the safehouse (the first door of
`safehouse_doors`), "open the way to the world map" (the exits are unlocked; leave the map the usual way) and "Never
mind".  It saves starting a New Game for each map.  Both tools must run with `MAPKIT_TEST_JUMPS=1`:
`questitems.py --install` adds the item to the game, and `quest.py` adds the menu and hands the item over a few seconds
into a New Game.  With the switch off, neither adds it; run both again, then start a New Game.  A save made with the
switch on still holds the item, so do not carry it over to an install without it **[unknown]**.  The item is built like
the dog tag: a `KEYITEMS` entry with a `UseString` line, and a repeating timer on `"USE Item"` whose step checks
`StringFlag[1:EventStrParm1]` for the item's id.  The dog tag's half is the game's own **[shipped]**; ours compiles but
has not been tried in game **[unknown]**.

For a trace of every script step in the log, set `<debug_mode enabled="1" />` in the game's `settings.xml`.

## Quest items

`python kit/questitems.py items.json --install` adds items of your own that go to the quest pocket, beside the dog
tag.  It writes a small mod, `Mods/mapkit-items`, loaded last.  Run it again after changing the mod list or saving in
an item editor.

## Lua

**Before designing a scene, read [CAPABILITIES.md](CAPABILITIES.md)**: what a script and Lua can do on a loaded map,
which of it has been tried, and the calls that crash the game.

The kit's map and story tools add no Lua files.  Story scripts run Lua in a line with `DoLua`:

- `DoLua("...")` runs a string, `DoLua("return ...")` returns a value. **[game]**
- Backslashes are halved on the way, so write paths in Lua's long brackets: `[[Sounds\\...]]`. **[game]**
- A wrong argument to a game function can crash the game. Try a new call in
  [examples/sandbox](../examples/sandbox) first, inside `pcall`, and show what it returned.

Also known:

- The game runs `HARDLIFE\lua\main.lua`: the one in `Data\HardLife.zip`, or the active mod's copy if a mod has one.
  It loads other files with `require`. **[shipped]**
- Script functions are in the table `UserFuncs` (`UserFuncs.GoToPlace(id, place)`). The plain globals
  `RegisterSector`, `ForceLoadSector`, `LoadGlobalMonster` are a second, online-game set. **[game]**
- `RegisterSector` puts a map on the world map of an existing save, and
  `UserFuncs.LoadGlobalMonster("ActorsINI\\player.ini", "exit place")` moves squad members there, but **no squad
  interface appears**, so it cannot be played. **[game]** Use `quest.py` and a new game.
- `WriteToLog("text")` writes to the log. **[shipped]**
- Names only, arguments not traced: `CreateNewPatrol`, `FollowPatrol`, `AttackPatrol`, `SetPatrolSpeed`,
  `SetLocalRelations`, `SetCurrentGameLevel`, `MonsterSetPose`. **[unknown]**

A minimal hook, in a copy of the active `main.lua` (back it up; it may belong to a mod; not tried):

```lua
local ok, err = pcall(require, 'mymod')       -- HARDLIFE\lua\mymod.lua
if not ok and WriteToLog ~= nil then WriteToLog('mymod: ' .. tostring(err)) end
```

More in [AGENTS.md](../AGENTS.md), "Lua and registering maps".

## Old saves and step numbers

A save remembers each object method by the number of its step. `quest.py` records the numbers it installed in
`<game>/mapkit_phrases.json` and reuses them: new steps go at the end, and a removed step leaves an empty one.
Deleting that file lets numbers move, which breaks existing saves. Object numbers are not held this way.
