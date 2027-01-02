# Agent instructions: people, dialogue, quests and fights

How to put characters on a map, make them talk, give a job, spawn enemies and hire squad members. The worked
example is [`examples/story-town`](../examples/story-town/README.md): copy it and change it. Timers, calls, deaths,
popups, exits, New Game, safehouse and Lua are in [AGENT-SCRIPTS.md](AGENT-SCRIPTS.md); how to test is in
[AGENT-CHECKING.md](AGENT-CHECKING.md). Check what a scene needs against [CAPABILITIES.md](CAPABILITIES.md)
before writing it.

## How sure is each claim

| Tag | Meaning |
|---|---|
| **[game]** | Seen working in the game (the village quest, or a long story played from New Game). |
| **[shipped]** | Written the way the game's own scripts and files do it, and it compiles. **Not confirmed in the game.** |
| **[unknown]** | Not established. |

A tag is for the script call. The story-town example itself has **not** been run in the game.

## Two ways to do it

| Way | Where | Good for |
|---|---|---|
| Declared in the layout | `game.npcs`, `game.quests` | a character with a greeting, a kill-these-men job |
| A story file | `story_<map name>.py` beside the layout | anything with choices, stages, timing or scripted events |

One map can use both. Keep your own layouts and story files in a folder of your own: every kit command takes a
path, and `quest.py` looks for the story **beside the layout first**, then in `kit/`. The map's `name` decides the
file name (`ex_town` -> `story_ex_town.py`). If no story is found nothing is said and the map is built without it:
check that your characters' files appear in the installed `Data\ActorsINI`.

## Before anything

1. The map is a **town** (`game.battle` absent). Battle maps cannot hold characters or quests.
2. Every spot a character or squad uses is a name in `game.places`: `"name": [x, z]`, or `[x, z, height]` for a
   roof or deck. The game uses the point as written, so check it: `python kit/check_map.py <layout> <scratch>`.
3. After adding or moving a place, install the map again (places are written into the sector file), then
   `quest.py --install`, then start a **new game**.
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

- `npcs`: `id`, `name`, `place`, `greeting`; optional `goodbye`, `template` (which of the game's character files to
  copy, default `HoseMendosa`) and `actor` (one fixed model instead of the template's pick,
  [CHARACTERS.md](CHARACTERS.md)).
- The quest goes: ask -> offer -> accept -> squads appear -> all dead -> report -> reward. Without `enemies` the
  goal is reached the moment the job is taken.
- One quest per map may spawn enemies; a squad holds 1 to 15.
- One character, one quest, one squad, from arrival to reward: **[game]**.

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
| `s.person(obj, key, None, ...)` | a character on no map: callers, or someone placed later | **[game]** for calls |
| `s.place_now(obj, place)` | puts them on the map | **[shipped]** |
| `s.vanish(obj)` | takes them off the map | **[shipped]** |
| `f.actor(key, template, name, inventory_file, model)` | their `.ini`: **every** key needs one | **[game]** for name and room; model and inventory changes **[shipped]** |

`template` is a file under `ActorsINI` in `HardLife.zip` (`HoseMendosa` for townspeople, `MazzyLiklik` for hired
soldiers, `Bandits/Regular`, `Patrol/Gov/Police/Regular`). `model` is the name on an `Actor` line of any of those
files. `civilian.inv` is one of the game's inventory files.

### Dialogue

A conversation is a list of lines ending in `stop_chat` (added by `s.talk`).

| Line | Does |
|---|---|
| `say('text')` | the character speaks; long text is split at sentence ends into lines of about 80 characters |
| `answer('text', value)` | adds a reply; `value` comes back as `wait_choice` |
| `then('text')` | one reply, waited for |
| `when({1: lines, 2: lines})` | waits and branches on the reply |
| `block('if ((x == 1))', lines)` | a condition or a loop |
| `call(phrase)` | runs another step, such as a sub-dialogue, and returns |

A branching talk, a reply offered only if the player can pay, and a different conversation at each stage are all in
`story_ex_town.py`. The pattern for stages: `MainConv` is a list of `if (stage == n) { call ...; stop_chat; };`
blocks with a fallback line after them.

- A conversation can open by itself: call `guide.MainConv();` from a timed step.
- Only the character being talked to can `say`. For another voice use a `popup` or `bark` with the speaker's name
  in the text, or [open a second window](AGENT-SCRIPTS.md#windows-speakers-and-pictures).
- A scene that needs setting works well as one entry between `***`, followed by a reply such as "Talk to <name>";
  speech follows between quotes.

### Enemy squads

```python
boss = s.squad('ExBoss')                                   # in add()
lines = s.spawn(boss, 'boss', count=1, on_dead='FoeDown', friends=[])
f.soldier('ExBoss', 'Gunman', 'Pistol CZ 75B (.40 S&W)', 'Pistol clip (CZ 75/15)')     # in files()
```

- Each squad is its own script object with its own settings file and inventory file. Everyone in a squad carries
  the same file, so make squads of one when fighters must differ. **[shipped]**
- Better than naming a gun: `f.soldier('ExBoss', 'Gunman', loadout='bandits', rich=1)`. He then has spare magazines,
  a sidearm and armour that grow with the game's level ([what enemies carry](PIPELINE.md#what-enemies-carry)). Not
  yet seen in the game.
- `friends`: squads already on the map that this one must not shoot. Name them when you spawn several.
  **[shipped]**
- `s.walk(squad, place)` sends it walking (`GotoPlace`). **[shipped]**
- `on_dead` runs once, when every member is dead.
- On a battle map with a walk-in square, `"visit_foes": [{"place", "count"}]` puts squads there without a story
  ([KIT.md](KIT.md)).

### Hostility

`spawn` puts the squad on the game's list of active actors (`List[1].add_unique(ref(squad));`), says
`BecomeEnemy(player)`, and rebuilds the sector's attitudes 2 and 10 seconds later. Squads added this way turn
hostile and fight. **[game]** Those seconds are game time: while the player is paused or in a menu the squad stays
neutral. Men who must be enemies on arrival need `RebuildAttitudes()` at once, in the step that runs at
`"Sector loading finished"` (as `turn_hostile` in `population.py`).

- Without the list line the squad is an enemy on paper and stands there neutral: the rebuild looks only at the
  sector's own squads and `List[1]`.
- `BecomeHostile` only announces an attack. **[game]**
- A squad that a sector spawns each time it loads must be taken off the list before `super.LoadMe();`, or it
  arrives twice (`quest.py` does this for `visit_foes`).
- Uniforms can suppress hostility in this game ([AI.md](AI.md)).
- A friendly character unloaded and loaded again in the middle of a fight can arrive hostile. **[game]** Deliver
  later news by [a call](AGENT-SCRIPTS.md#windows-speakers-and-pictures) instead, which also works if that person
  is dead.

### Show what the words describe

If a line mentions people (three men at the next table), have them on the map and visible from the start: load them
neutral, move them with `GotoPlace` when the story moves them, and make them enemies when the fight begins. Do not
spawn them at that moment.

### Hiring squad members

```python
pal = s.new('ExHelperA')
s.hireable(pal, 'ExHelperA')                 # registered, on no map, in no bar
lines = s.hire(pal, 'helper', days=30)       # appears at the place and joins
```

No money is taken by `hire`; charge it yourself with `player.DecMoney(n)` behind a `player.GetMoney()` check. The
character is of the game's mercenary class, with every automatic remark turned off. Hiring by script works
**[game]**. Whether the squad limit (the game's `TeamMaxSize`) stops a hire is **[unknown]**: keep the squad under
five.

### Inventories and items

[`kit/inventory.py`](../kit/inventory.py) writes the game's inventory files, copying every item out of the player's
own files, so only names are in your code. `f.stock.item(name, magazine)` gives a loaded weapon or a full magazine;
`f.kit(...)` a belt, pouch and vest; `f.gear(file, {pocket: item})` writes the file; `f.player_kit(worn)` replaces
the starting gear of the preset characters. Pocket numbers are in [PIPELINE.md](PIPELINE.md#inventory-files).
Writing these files: **[shipped]**; that the game reads them as loose files is not confirmed.

- Names are the game's internal item names, as they appear in its `.inv` files. A name no file holds stops the
  build; `f.stock.made(name)` writes one by name anyway.
- A magazine must be one the game really puts in that weapon.
- Give an item in script: `player.AddItem("name");`. Test for it: `player.HasItem("name")`, and loop over
  `player.MyTeam` to include the squad (see the example). **[shipped]**
- A new item with its own name or description needs an entry in the game's item file: not covered by the kit.

## Guards and townspeople from one data file

`kit/population.py` fills the maps the squad can walk into with faction guards and civilians, without a story file
per map. It is `quest.py` with the people added: run it **instead of** `quest.py`, with the same layouts and options.
(`rebuild_all.py` calls `quest.py`, so run this after it, naming every layout.)

```powershell
python kit\population.py --population people.json <every layout> --install     # or set MAPKIT_POPULATION
```

The maps must be installed first: places are picked from each map's walking points and added to its sector file as
`mk_pop_*`. Run it again after rebuilding a map (the rebuild writes the sector file afresh), and start a **new game**
after changing the data. A town gets its people on the town itself, a battle map with `"visit"` on its walk-in
square; a map with `"visit_foes"`, or a battle map with no square, gets none. The run prints the counts per map.
**This has not been recorded as confirmed in the game**: check guards, reinforcements and shop visits on your maps.

### The data file

```json
{
  "factions": {"police": {"side": "government", "name": "Policeman",
                          "models": ["<a name from an Actor line>"],
                          "weapons": [["Pistol CZ 75B (.40 S&W)", "Pistol clip (CZ 75/15)"]],
                          "loadout": "police",
                          "lines": ["Move along."]}},
  "types": {"residential": {"civilians": 6, "posts": 6, "patrol": 2, "spread": 0.45}},
  "civilians": {"people": [["Townsman", "<a model>"]], "lines": ["Good day."]},
  "maps": {"my_town": {"type": "residential", "faction": "police"}},
  "talk_order": ["civilian", "police"]
}
```

- `side`: `government`, `rebels`, `palinero` (the game's three) or `own`, a side of its own, so that attacking one
  guard turns all of them. Guards start neutral.
- A map entry can override its type, and takes `guards` (the whole garrison; default `posts + patrol`), `patrols`
  (routes walked, 0 to 2), `area` (`[x0, z0, x1, z1]`, a walled headquarters: posts stay inside, its openings are the
  gates), `clear` (metres kept from the map's own named places, 8), `reinforce` and `late`.
- `civilians` is multiplied by the type's name: 4 for `residential`; 3 for `commercial`, `market`, `official`,
  `shanty` and `village`; 1.5 otherwise. Limits: 30 guards, 36 civilians, 60 people on a map.
- `talk_order` fixes the order the talk steps are written in, so that a new map does not renumber them. A map added
  after saves exist gets `"late": true` ([why](AGENT-SCRIPTS.md#adding-to-a-script-that-has-saves)).

### What the guards do

- **Garrison:** pairs inside the ways in, at the doors of important buildings, at crossroads, checkpoints and
  lookouts, then on the map's defence positions; the rest walk its patrol routes.
- **Reinforcements:** the first time a whole post or patrol is killed, more men of the faction come on at
  `mk_pop_rein_*` places (at the edge, far from the entries) 20 seconds later, turn on the player and march to where
  the post stood. Once a game for each map. `reinforce` is the total number of fighters including them; the default is
  one and a half times the garrison, never under 12 or over 30, and 0 turns them off.

### What the townspeople do

They are placed the game's own way: one group for a town (`TOWN_GROUP`, 30), scattered at random, each with one of
the models in `civilians.people`; the engine's idle behaviour drifts them about. Do not give each person a group of
their own: with 1,060 groups in all New Game failed to load (802 and 760 loaded), and `MOST_SQUADS` stops the build
at 800. A third of them (2 to 10) **roam**: every other one visits a shop or cafe (a `fit_hall` with
`"use": "shop"` or `"cafe"`), going in, coming out to the street and going home; the others stroll to two places 25
to 70 metres off and back. One person is sent on at a time, the round takes about 90 seconds, and it starts again
each time the squad walks in.

## Order of testing

See [AGENT-CHECKING.md](AGENT-CHECKING.md#in-the-game). Build the story in that order and stop at the first thing
that fails.

## Trying a story quickly

- Compile without installing (`kit\quest.py <layouts>` without `--install`) to find script errors first.
- A temporary line of dialogue can jump to the part under test; mark it and take it out before release.
- After renaming or rebuilding maps, compile the script with every map in one go.
