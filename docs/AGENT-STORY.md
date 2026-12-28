# Agent instructions: people, dialogue, quests and fights

How to put characters on a map, make them talk, give a job, spawn enemies and hire squad members. The worked
example is [`examples/story-town`](../examples/story-town/README.md): copy it and change it. Timers, deaths,
popups, New Game and Lua are in [AGENT-SCRIPTS.md](AGENT-SCRIPTS.md); how to test is in
[AGENT-CHECKING.md](AGENT-CHECKING.md).

## How sure is each claim

| Tag | Meaning |
|---|---|
| **[game]** | Seen working in the running game. |
| **[shipped]** | Written the way the game's own scripts and files do it, and it compiles. **Not tried in the game.** |
| **[unknown]** | Not established. |

## Two ways to do it

| Way | Where | Good for |
|---|---|---|
| Declared in the layout | `game.npcs`, `game.quests` | a character with a greeting, a kill-these-men job |
| A story file | `story_<map name>.py` beside the layout | anything with choices, stages, timing or scripted events |

One map can use both. Keep your own layouts and story files in a folder of your own: every kit command takes a
path, and `quest.py` looks for the story **beside the layout first**, then in `kit/`. The map's `name` decides the
file name (`name` `ex_town` -> `story_ex_town.py`). If the story is not found nothing is said and the map is built
without it: check that your characters' names appear in the installed `Data\ActorsINI`.

## Before anything

1. The map is a **town** (`game.battle` absent). Battle maps cannot hold characters or quests.
2. Every spot a character or squad uses is a name in `game.places`: `"name": [x, z]`, or `[x, z, height]` for a
   roof or deck. The game uses the point as written, so check it: `python kit/check_map.py <layout> <scratch>`.
3. After adding or moving a place, rebuild the map (`make_map.py --install`): places are written into the sector
   file. Then `quest.py --install`, then a **new game**.
4. Text: no double quotes, backslashes or line breaks, and only characters of code page cp1251.
5. Ids (characters, squads, quests, story object) are letters, digits and `_`, and unique across **all** installed
   maps, because they become file names. Give them a prefix of your own.

## A character and a quest, in the layout

```json
"game": {
  "id": "ExTown", "world": [455, 300],
  "places": {"trader": [21, -19], "lot": [-30, -42]},
  "npcs": [{"id": "ExTrader", "name": "Trader", "place": "trader", "greeting": "Good day."}],
  "quests": [{"id": "ExSideJob", "title": "Clear the back lot", "giver": "ExTrader",
    "ask": "Do you have any work?", "ask_again": "What was that work again?",
    "offer": "Two men are sleeping in my back lot.", "accept": "I will see to it.", "decline": "Not now.",
    "go": "Behind the south wall.", "remind": "They are still there.",
    "enemies": [{"place": "lot", "count": 2}],
    "report": "Your lot is empty.", "thanks": "Here is your pay.", "reward": 300, "reputation": 2,
    "journal_taken": "...", "journal_cleared": "...", "journal_done": "..."}]
}
```

- `npcs`: `id`, `name`, `place`, `greeting`; optional `goodbye`, and `template` (which of the game's character
  files to copy, default `HoseMendosa`).
- The quest goes: ask -> offer -> accept -> squads appear -> all dead -> report -> reward. Without `enemies` the
  goal is reached the moment the job is taken.
- One quest per map may spawn enemies; a squad holds 1 to 15.
- One character, one quest, one squad, from arrival to reward: **[game]**. Several squads, and the current way of
  making them hostile (below): **[shipped]**.

## A story file

`quest.py` calls two functions. [`kit/storylib.py`](../kit/storylib.py) does the script writing.

```python
from storylib import Files, Story, answer, say, then, when

def add(module, layout, town):            # script
    s = Story(module, town, 'ExStory', ['Stage', 'Done'])      # state variables, saved with the game
    s.need_places(layout, ['guide'])
    s.reserve('Begin')                                          # name every step first
    guide = s.new('ExGuide')
    s.person(guide, 'ExGuide', 'guide', main=s.talk('ExGuide', [say('Hello.')] + then('Goodbye.')))
    s.write('Begin', ['%s.MainConv();' % guide])
    s.finish(begin='Begin')                                     # needs "new_game" in the layout

def files(game_dir, layout):              # character and inventory files
    f = Files(game_dir)
    f.actor('ExGuide', 'HoseMendosa', 'Guide', 'civilian.inv', '251_barmen_01')
    return f.out
```

Script text is the quest module's own language (see the
[quest editor](https://github.com/dbuffington3/762-Quest-Editor) to read the game's scripts). The helpers return
lists of lines; concatenate them.

### Characters

| Call | Makes | Tag |
|---|---|---|
| `s.person(obj, key, place, greeting='...')` | a bystander with one line | **[game]** (same as `game.npcs`) |
| `s.person(obj, key, place, main=talk)` | a character with a conversation of your own | **[shipped]** |
| `s.person(obj, key, None, ...)` then `s.place_now(obj, place)` | someone who arrives later | **[shipped]** |
| `s.vanish(obj)` | takes them off the map | **[shipped]** |
| `f.actor(key, template, name, inventory_file, model)` | their `.ini`: **every** key needs one | **[game]** for name and room; model and inventory changes **[shipped]** |

`template` is a file under `ActorsINI` in `HardLife.zip` (`HoseMendosa` for townspeople, `MazzyLiklik` for hired
soldiers, `Bandits/Regular`, `Patrol/Gov/Police/Regular`). `model` is the name on an `Actor` line of any of those
files. `civilian.inv` is one of the game's inventory files.

### Dialogue

A conversation is a list of lines ending in `stop_chat` (added by `s.talk`).

| Line | Does |
|---|---|
| `say('text')` | the character speaks |
| `answer('text', value)` | adds a reply; `value` comes back as `wait_choice` |
| `then('text')` | one reply, waited for |
| `when({1: lines, 2: lines})` | waits and branches on the reply |
| `block('if ((x == 1))', lines)` | a condition or a loop |
| `call(phrase)` | runs another step, such as a sub-dialogue, and returns |

A branching talk, a reply that is only offered if the player can pay, and a different conversation at each stage
are all in `story_ex_town.py`. The pattern for stages: `MainConv` is a list of
`if (stage == n) { call ...; stop_chat; };` blocks with a fallback line after them.

- A conversation can open by itself: call `guide.MainConv();` from a timed step. **[shipped]**
- Only the character being talked to can `say`. For another voice use a `popup` or `bark` and put the speaker's
  name in the text.
- Keep lines short; how long text wraps in the dialogue window is **[unknown]**.

### Enemy squads

```python
boss = s.squad('ExBoss')                                   # in add()
lines = s.spawn(boss, 'boss', count=1, on_dead='FoeDown', friends=[])
f.soldier('ExBoss', 'Gunman', 'Pistol CZ 75B (.40 S&W)', 'Pistol clip (CZ 75/15)')     # in files()
```

- Each squad is its own script object with its own settings file and inventory file. Everyone in a squad carries
  the same file, so make squads of one when fighters must differ. **[shipped]**
- `friends`: squads already on the map that this one must not shoot. Name them when you spawn several. **[shipped]**
- `s.walk(squad, place)` sends it walking (`GotoPlace`). **[shipped]**
- `on_dead` runs once, when every member is dead.

### Hostility

- `BecomeEnemy(player)` is what makes a squad attack. **[shipped]**
- `BecomeHostile` only announces an attack: squads stayed neutral. **[game]**
- A character hears it is under attack only once it has arrived, so `spawn` says it at once and again 2 and 10
  seconds later and rebuilds the sector's attitudes. **[shipped]**
- Uniforms can suppress hostility in this game ([AI.md](AI.md)).

### Hiring squad members

```python
pal = s.new('ExHelperA')
s.hireable(pal, 'ExHelperA')                 # registered, on no map, in no bar
lines = s.hire(pal, 'helper', days=30)       # appears at the place and joins
```

No money is taken by `hire`; charge it yourself with `player.DecMoney(n)` behind a `player.GetMoney()` check.
The character is of the game's mercenary class, with every automatic remark turned off. **[shipped]** Whether the
squad limit (the game's `TeamMaxSize`) stops a hire is **[unknown]**: keep the squad under five.

### Inventories and items

[`kit/inventory.py`](../kit/inventory.py) writes the game's inventory files, copying every item out of the
player's own files, so only names are in your code. `f.stock.item(name, magazine)` gives a loaded weapon or a full
magazine; `f.kit(...)` a belt, pouch and vest; `f.gear(file, {pocket: item})` writes the file;
`f.player_kit(worn)` replaces the starting gear of the preset characters. Pocket numbers are in
[PIPELINE.md](PIPELINE.md#inventory-files). Writing these files: **[shipped]**; whether the game reads them as
loose files is **[unknown]** until you have tried it.

- Names are the game's internal item names, as they appear in its `.inv` files. A name no file holds stops the
  build; `f.stock.made(name)` writes one by name anyway.
- A magazine must be one the game really puts in that weapon.
- Give an item in script: `player.AddItem("name");`. Test for it: `player.HasItem("name")`, and loop over
  `player.MyTeam` to include the squad (see the example). **[shipped]**
- A new item with its own name or description needs an entry in the game's item file: not covered by the kit.

### Show what the words describe

If a line mentions people (three men at the next table), they are on the map and visible from the start: load them
neutral, move them with `GotoPlace` when the story moves them, and make them enemies when the fight begins.  Do not
spawn them at that moment.

### Scene setting and speech

A scene's setup is one entry, the whole paragraph between `***`, followed by a reply such as "Talk to <name>" (or
"Listen" for a call).  Speech follows that reply, between double quotes.  Do not mark each sentence separately.

## Order of testing

See [AGENT-CHECKING.md](AGENT-CHECKING.md#in-the-game). Build the story in that order and stop at the first
thing that fails.

## Trying a story quickly

- Compile without installing (`kit\quest.py <layouts>` without `--install`) to find script errors first.
- A temporary line of dialogue or a jump can skip to the part under test; mark it in the layout and take it out
  before release.
- A campaign on a new world needs `"open_borders": true` in `new_game`, or the original army checkpoint stops
  the squad.
- After renaming or rebuilding maps, recompile the script with every map in one go (`kit\rebuild_all.py`).

## A spawned squad must be on the active list

`BecomeEnemy` only writes the names down.  Characters turn hostile when the sector rebuilds attitudes, and that
looks only at the sector's own squads and at `List[1]`.  A squad made by the kit needs
`List[1].add_unique(ref(squad));` before `BecomeEnemy` (`quest.attack` does this).  In a sector that spawns the
squad each time it loads, take it off the list before `super.LoadMe();` or it arrives twice.  Read in the game's
scripts; **confirmed in game**: squads added this way turned hostile and fought.

## Do not load a friendly person in the middle of a fight story

In play, a civilian unloaded and then loaded again after a fight arrived hostile.  The likely reason (not verified) is that
the game keeps hostility by the character number and nothing works it out again on arrival.  Deliver later news with
messages from a named caller instead, which also works if that person is dead.

## A conversation window for someone who is not on the map

The method is the shipped incoming phone call.  Declare an ordinary subject, give it a room and a character file, and
put it nowhere (`SetSector(Object[0:NULL], "random");`).  Its method does `SetTalkingWithInCode(ObjectRef[0].ININame);`,
`ObjectRef[0].Show();`, then `say`, `answer`, `wait_choice`, `stop_chat`.  A timer step or a fight event can call it.
**Confirmed in game**: conversations and warnings from callers who are not on the map.

- The window pauses the game while it is open.  To leave the game paused afterwards, ask for a step one second later
  that does `HardPauseGame();`, and ask for it before the call.
- Make the call the last thing a step does.  Whether lines after it run is not proven.
- No shipped script changes speaker inside a window.  To pass to another speaker, ask on a timer (from the reply) for
  a step that opens the other window.
- Keep the node number in an attribute of a script object and loop `while` it is above 0: one method then holds a whole
  tree with replies that go back, and another script opens it anywhere by setting the number first.  Timer steps have
  no local variables.

## A picture in the window

`SetDisplayImage("bmp\\Quest\\Name.jpg");` and `ClearDisplayImage();`, with the file in `Data/BMP/Quest`.  The
shipped `.jpg` files there are really DDS (DXT1), about 130 by 140 pixels.  The call is ignored until the window is up,
so have the player answer once before it.

## Following one window with another

A script-opened window pauses the game and leaves it paused, so a `T1` (game time) timer for the next speaker waits
until the player unpauses.  Use `T0` (real time) for that step.  Read in `HLA.exe`; **confirmed in game**: the next speaker's
window opens without unpausing.
