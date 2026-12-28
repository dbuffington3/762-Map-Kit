# Agent instructions: scripted events, endings, New Game and Lua

Read [AGENT-STORY.md](AGENT-STORY.md) first. Tags: **[game]** seen working in the game, **[shipped]** written as
the game's own scripts do it and compiles but not tried, **[unknown]** not established.

## Where the script runs

The kit adds text to the game's `HardLife` quest module and compiles the whole module. A **step** (phrase) is a
function; a story keeps its variables and steps on one script object, so saves hold the variables and pending
events. Saves hold no script code: a changed step takes effect in an existing save the next time it runs
(read from the engine's save code), but new objects, characters and start-up registrations need a **new game**.

## Timed and event-driven steps

| Line (helper) | Runs the step |
|---|---|
| `s.later(seconds, 'Name')` | after that much play time **[shipped]** |
| `s.on_killed(obj, 'Name')` | when a character or squad is dead **[shipped]**; the same mechanism ends the layout's quests **[game]** |
| `s.finish(begin='Name')` | once the map has loaded in a New Game **[shipped]** |
| `s.do('Name')` | now |

To watch for something (distance, an item, a line of sight), let a step schedule itself again every second and
`write` it with `log=False`. Stop it with a variable:

```python
tick = block('if ((%s == 1))' % s.Done, ['exit;']) + checks + [s.later(1, 'Tick')]
s.write('Tick', tick, ints=1, log=False)          # ints/objs: how many local_int[]/local_obj[] you use
```

Useful tests the game's scripts use: `GetDistanceFromMonster(a.LocalID, b) < 30`, `CanSee(a.LocalID, b) == 1`,
`who.Live == 1`, `who.Loaded == 1` (on the map now), `squad.LocalIDList.get(1)` (its first member).

Run-once steps need their own flag: `if ((done == 1)) { exit; };` then set it. Two events can call the same step.

### The number on a timer (read this before writing one)

In `on_event^(-N, condition, action, 0)` the number `N` is not just a name. **[read in the engine's code]**

| part of N | meaning |
|---|---|
| bit 0 | the timer **repeats for ever** |
| bit 1 | the action's arguments are read when it fires, not when it is set |
| bits 2-15 | the id that `clear_event` matches |

So use only **multiples of 4** for a one-shot (`Module.event_id()` does).  A repeating timer whose action also sets
the timer again doubles the number of copies every second: the game slows to a crawl and any window it opens comes
back for ever.  Pending timers are stored in save games, so test a timer fix with a new game.  `T1` counts seconds
of game time and stops while the game is paused; `T2` game hours; `T0` real seconds; `T3` every frame.
A step run by a timer has no temporary variables (`local_int`, `local_obj`): use values on your own object.
In a repeating check, set the next timer first, so nothing later in the step can end the chain.

Writing events by hand: `on_event^(-N, condition, action, 0);` where `N` is unique in the module
(`module.event_id()`). Conditions are a time, `event_id("T1") + seconds`, or a named event, such as
`"Killed finally " + who.ININame`, `"Sector loading finished " + sector.Name` or
`who.ININame + " reached " + place`. **[shipped]** How `T1` seconds relate to pause and time compression is
**[unknown]**.

## Killing a character by script

```python
s.kill(clerk)             # clerk.KillMe();
```

`KillMe` on a living character who is on the map kills them on the spot; off the map it marks them dead and
raises the same "Killed" events. It does nothing to someone already dead. **[shipped]** (read from the base
script's `StdSubject::KillMe`, which the game's own scripts call). What it looks and sounds like is
**[unknown]**: there is no shooter and no shot. To stage a sudden death in front of the player:

1. Have the victim stand where the player can see, with a one-line greeting.
2. Trigger from a conversation: `s.later(15, 'Incident')`.
3. In the step: set the run-once flag; a popup to hold attention; `s.kill(victim)`; a popup or journal note saying
   what was seen; take any "killer" off the map with `s.vanish`; then spawn the squads.

The victim must have been declared with `s.person` and be on the map, and must not be needed later.

## Popups, messages and the journal

| Helper | Shows | Tag |
|---|---|---|
| `popup(text)` | a box the player closes (`ShowDialog(text, 4)`; type 3 is yes/no, returning 1 for yes) | **[shipped]** |
| `bark(name, text)` | a line in the message log, stops nothing | **[shipped]** |
| `objective(title, text)` | a journal entry under an open job (`PrintToJournalExact` type 1) | **[game]** through quests |
| `note(title, text)` | type 2: finished jobs and thoughts (3 is failed, 4 a note on a person) | **[shipped]** |

A popup pauses nothing you can rely on: whether timers run while it is open is **[unknown]**. Do not start a
short countdown right before one.

## Exit locks and endings

- `s.lock_exits()` and `s.unlock_exits()`: `SetMayExitFromSector(0|1)` and the town's `CanExitFromAnywhere`.
  **[shipped]** Test that the player is not trapped: unlock on **every** way the story can end, including the death
  of whoever hands out the next step.
- An ending is a step: set `Done`, unlock, pay (`player.AddMoney(n)`, `player.ChangeReputation(n)`), journal note,
  popup.
- To move the campaign on, the game's scripts use `Object[11:StratAI].SetCurrentGameLevel(n)`; it raises enemy
  gear and quality ([AI.md](AI.md)). **[shipped]**
- Playing a movie or ending the game (`ShowMovie`, `EndGame`) exists in the game's scripts; the kit does not use
  them. **[unknown]**

## Taking over New Game

```json
"new_game": {"place": "start", "money": 500, "journal": "I have arrived."}
```

The kit rewrites the body of the step Hard Life runs on "Start game": the squad is put at that place, the quest
set is switched on, money and a journal line are given, the map is loaded. **[shipped]**

- One installed map only. It must be a town.
- The normal opening is **gone** while installed: its movie, its first camp, its first fight and everything that
  step set up. The rest of the campaign then behaves in ways that are **[unknown]**.
- `s.finish(begin='Begin')` hooks your first step to "Sector loading finished", one second later.
- If you replace the preset characters' gear, check `player.HasItem(...)` in `Begin` and hand the items over if it
  did not arrive.

## Lua

The quest module does not need Lua, and the kit's compile removes no Lua the game has. What is known:

- The game runs `HARDLIFE\lua\main.lua`: the one in `Data\HardLife.zip`, or the active mod's copy if a mod has
  one. It loads other files with `require`. **[shipped]**
- Script can run a Lua string: `DoLua("...")`, and `DoLua("return ...")` returns a value. **[shipped]**
- Script functions are in the table `UserFuncs` (`UserFuncs.LoadGlobalMonster(ini, place)`). The plain globals
  `RegisterSector`, `ForceLoadSector`, `LoadGlobalMonster` are a second, online-game set. **[game]**
- `RegisterSector` puts a map on the world map of an existing save, and
  `UserFuncs.LoadGlobalMonster("ActorsINI\\player.ini", "exit place")` moves squad members there, but **no squad
  interface appears**, so it cannot be played. **[game]**
- `WriteToLog("text")` writes to the log. **[shipped]**
- Names only, arguments not traced: `CreateNewPatrol`, `FollowPatrol`, `AttackPatrol`, `SetPatrolSpeed`,
  `SetLocalRelations`, `SetCurrentGameLevel`, `MonsterSetPose`. **[unknown]**

A minimal hook, in a copy of the active `main.lua` (back it up; it may belong to a mod):

```lua
local ok, err = pcall(require, 'mymod')       -- HARDLIFE\lua\mymod.lua
if not ok and WriteToLog ~= nil then WriteToLog('mymod: ' .. tostring(err)) end
```

More in [AGENTS.md](../AGENTS.md), "Lua and registering maps".

## A shared safehouse, and containers

Built by `kit/safehouse.py` and the `stash_crate` asset. Compiled and installed; not yet tried in the game.

- **Container:** `{"asset": "stash_crate", "at": [x, z], "options": {"box": "MYSTASH"}}`. The solid copy of the
  crate carries `DO OPEN MYSTASH 0`, as the game's own lockers do, and `make_map.py` installs an empty
  `Data\SHOPINI\MYSTASH.INI`. The game keeps the contents in the save. A box belongs to its map.
- **One safehouse for every door:** the safehouse layout has `"game": {"safehouse": {"arrive": ..., "keeper": ...,
  "keeper_place": ..., "ask": ..., "yes": ..., "no": ...}}` and the keeper in `game.npcs`. A town with a way in has
  `"game": {"safehouse_doors": {"<door id>": "<place outside it>"}}`, and its story adds the lines
  `safehouse.enter(module, "<door id>")` to a reply. The keeper sends the squad back to the door it used.
- **Moving the squad:** `PLAYER.SetSector(town, place)` then `call Phrase[1286](ObjectRef[21] = town);`, from a
  timed event so that the conversation window has closed first. The game's own quests do the same.

### A shop in the safehouse

`"shop"` and `"sellers"` under `"safehouse"` give the keeper and any other named people a trade screen
(`kit/safehouse.py` documents the keys). The script registers the shop file once (`RegisterShop`), keeps its
name in the save, tops up the listed counts (`SetNumberOfItemInShop`) and opens it (`CallShop`).

- Each line of the shop file has a game level; the game only shows lines up to the player's level.
- `"like"` borrows the whole list of one of the game's own traders, with its levels and prices, so the shelves
  grow as the game goes on. Then check that each borrowed gun has a magazine or box that fits: a trader's own
  list may leave one out.
- Lines priced under 1 in the game's files would be free; `floor_price` raises them.
- How many of a borrowed item appear is left to the game.
- **Order desk:** `"orders"` maps a supplier's name to patterns of item names. Those lines stay at a count of zero
  until the story adds `safehouse.meet(module, "<supplier>")`, and cost `"markup"` times more. Use it so a small
  shop can grow with who the player knows instead of selling everything itself. Hiding by a zero count is compiled
  but not yet tried in the game.
