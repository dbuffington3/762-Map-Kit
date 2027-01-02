# Map build instructions

Step-by-step orders for an agent that builds or revises one map. Follow them literally and in order. Where this file
and a map's own brief disagree, the brief wins. Where either disagrees with [MAP-FEEDBACK.md](MAP-FEEDBACK.md), the
journal wins: tell the person who gave you the job.

A line marked **working default** is a choice made so that work can go on. The player has not decided it. Follow it, and list it in
your report.

| File | What it gives you |
|---|---|
| [MAP-FEEDBACK.md](MAP-FEEDBACK.md) | what the player said was wrong, and the rule from it |
| `<world>/notes/sector-briefs/<map>.md` (private, outside this repository) | what this one map is, its faults now, its acceptance list |
| [KIT.md](KIT.md) | layout keys |
| [URBAN.md](URBAN.md), [ASSETS-URBAN.md](ASSETS-URBAN.md) | asset names, sizes, options |
| [AGENT-CHECKING.md](AGENT-CHECKING.md) | commands and what their output means |
| [INTERIORS.md](INTERIORS.md) | how the kit plans and furnishes rooms (for whoever builds the kit, not for map authors) |

Contents: [1 rules](#1-eleven-rules-that-are-never-broken) · [2 procedure](#2-procedure) ·
[3 cover and views](#3-cover-and-views) · [4 vehicles](#4-vehicles) · [5 guards and gates](#5-guards-gates-and-fences)
· [6 place types](#6-what-each-kind-of-place-must-have) · [7 self-check](#7-self-check-mandatory) ·
[8 pictures](#8-pictures-to-look-at-before-you-say-done) · [9 checks still to be written](#9-checks-still-to-be-written)
· [10 report](#10-what-to-report)

## 1. Eleven rules that are never broken

1. **Nothing is placed only to block a line of sight.** Every object must answer "who put it here, and what for?" If
   the only answer is "sight line", delete it. This covers `shed`, `kiosk`, lone lorries, lone buses and lone containers.
   Cover that section 3 asks for is not filler, provided the place would have that thing at that spot anyway.
2. **The thing that defines the place is there and can be recognised from the air and from the ground.** An airfield
   has a marked runway. A station has track, platforms and a station building. See section 6.
3. **Every vehicle is parked or in use.** Parked: in a marked bay, in a row, or along a kerb. In use: at a gate, a pump, a
   loading door, a queue. Nothing stands at a random angle unless it is a wreck or a barricade.
4. **Guards, gates and guard houses stand only where somebody would guard.** A shared place guards its military
   entrance and not its civilian one.
5. **At most one row of scenery buildings on any edge.** Some edges may have none.
6. **Walls and fences never cross, never run through each other, and one boundary is one kind.**
7. **Nothing stands in, hangs in or is mounted in a doorway, hangar door, gate opening or stair foot.** That includes lamps.
8. **Nobody can walk through a wall or a window**, beside a window, or through the end of a partition (section 5.1).
9. **One surface on the ground at any point.** Indoors that is the building's own floor, or its roof never lifts (section 5.1).
10. **A long view is never a fault. A long walk with no cover is.** Do not shorten, block or flag a view for its length.
    Put cover along the ways people move (section 3). The one exception is ground declared open by design, such as a runway.
11. **True size.** Compare each large object with a lorry and a man in one picture before you accept it.

## 2. Procedure

Do the steps in order. Do not start a step before the one above it is finished.

**Step 1. Read.** MAP-FEEDBACK.md, the map's brief, this file, then the layout. Write down in one sentence what the
place is, who holds it, and whether it is military, civilian or shared. If the brief does not say, ask.

**If you cannot ask** (a helper agent often cannot), do not stop and do not guess in silence. Choose, in this order: what the journal
says; what this file says for that kind of place; the smallest change that is easy to undo. Write the choice down at once, with the
other option, and report it under "Choices I made" (section 10). Leave undone only what would delete somebody's work, touch the game
folder or publish something.

**Step 2. Find the real layout.** One sector can have a public layout and a private story copy. The brief names both.
Change the one the brief calls *built*, and apply the same scenery changes to the other.

**Generators overwrite.** `python kit/urban_mockup.py <plan>` writes the whole of `layouts/<name>.json`, or the path you give it, and
merges nothing. Scripts that make or publish layouts from a plan do the same. Once a layout has been revised by hand, the layout is the
source: never run its generator over it. If you need the generator, write to a scratch path and carry the wanted pieces across.

**Step 3. Record the kit, copy and measure.** Other people may be changing the kit while you work, and a changed check can turn a pass into a
fail. Write down the output of `git rev-parse --short HEAD`, `git status --short kit` and the time. If `kit` shows changed files, work
from a snapshot: copy `kit`, `scripts`, `layouts`, `models`, `meshes` and `mapkit.ini` to a **new, empty** scratch folder, and run every
command from there. Never copy into a scratch folder that already exists: it may be somebody else's. At the end run the quick checks
once more with the current kit, and report any difference.

Save a copy of the layout outside the repository. Count what is there now, with a command,
never by eye:

```powershell
python -c "import json,collections,sys; j=json.load(open(sys.argv[1],encoding='utf-8')); print(collections.Counter(p['asset'] for p in j['place']).most_common())" layouts\<map>.json
```

**Step 4. Remove the filler.** Delete every `shed`, `kiosk`, lorry, bus and container that the brief lists as filler,
unless the brief says keep. Where the brief has no list, apply this test to each one: it stays only if it touches or
faces a real use (section 3 table). Expect the filler to be most of them. Measured on 2027-01-01 over the 48 town maps
with a street plan, the planner's sight-line pass (`break_sight` in `kit/plan_draw.py`) had placed 477 of 503 sheds, 409 of
448 kiosks, 186 of 306 army lorries and 78 of 137 buses, turned 28 degrees to the road on purpose.

**Step 5. Place the defining things.** From section 6, in this order: the landmark, the ground it needs (runway, apron,
track, quay), the buildings that serve it, the boundary, the entrances, the parking. Use the numbers given.

**Step 6. Place vehicles** by section 4.

**Step 7. Place guards' furniture** by section 5. Skip it for a civilian place.

**Step 8. Cover the ways** by section 3, using only things that belong to that kind of place. Taking the filler out may
leave a way bare. Add cover only where a way is bare, never because a view became long.

**Step 9. Dress it.** Signs that match each building's use, clutter that matches the wealth tier, lamps. Military places
get no random litter.

**Step 10. Run every check in section 7**, quick ones first. Fix and run all of them again: one fix often breaks another rule.

**Step 11. Make and look at the pictures in section 8.** Answer its questions in writing.

**Step 12. Report** by section 10. Do not install, compile the level or commit unless you were told to.

### When you revise and do not build new

- Change only what the brief or the feedback names, plus faults of your own finding as in the table below.
- Keep `name`, `size`, `start`, `entries`, `exits`, `game` and `patrols` unless told otherwise. Scripts and saved games refer to them.
- Keep the number and kind of `battle_places`. **Working default:** you may move one, up to 30 m, for two reasons only: it stands on
  ground that must stay empty (a parade ground, a runway), or it has no cover within 6 m and nothing that belongs there can give it.
  Move it to the nearest edge that has one low and one full piece within 6 m. First search the story file for its position; if the story uses
  it, leave it and report it. List every move as old position, new position, reason.
- Before you move or add anything solid, list every position in `game.places`, `entries`, `exits`, `patrols` and
  `battle_places`. Keep solids 1.5 m away from each of them, and 3 m from `start` and `entries`.
- If you move or remove a building, search for its position in the story file (`story_<map>.py`) first.

**A fault the brief does not name:**

| The fault | Do |
|---|---|
| breaks a rule in section 1 or fails a check in section 7, and the cure touches a few pieces near it | mend it and report it |
| the same, but the cure moves a building, a road, a wall line or an entry | leave it and report it, with the cure you would choose |
| was there before you, fails no rule, only looks poor | leave it and report it |
| appeared because of your own change | always mend it |

Never leave a fault out of the report.

### When you write a new plan with `kit/plan.py`

`plan_draw.py` places nothing by itself. It walks from each entry to each `m.choke` and `m.objective`, prints every stretch
with no cover that is longer than `m.place_type` allows, draws it in red and names places for low cover beside it. You choose
and place the cover. Declare open ground with `m.open(...)`. The longest line that the tool prints is for information only.

## 3. Cover and views

**The rule.** Seeing far is fine. Being shot at with nothing to get behind is not. So measure the cover along the ways
people walk, and leave views alone. No map may be only a duel between snipers: somebody with a short-range
weapon must be able to work up to every enemy position. How far the fights are is set by the map's style (3.1). This section overrides older lines in the other guides that say
long sight lines must be rare or broken.

**What counts as cover.**

| Kind | Height of the top | Does |
|---|---|---|
| Low cover, **the first choice** | 1.0 to 1.3 m (kit pieces: 1.05 m) | protects somebody crouching; the view over it stays open |
| Full cover | 2.1 m or more | protects somebody standing; closes the view |

It must be solid, at least 1 m long, and have clear ground to crouch on beside it.

**Tops between 1.3 and 2.1 m** are neither one nor the other: they shelter somebody crouching, hide much of the view, and leave the head
of somebody standing in sight. Count them as **low cover, never as full**. Use them only where the thing belongs for its own sake, such as
goods at a store, and never as the piece you add to cover a bare way. Tops as built: `crates` 0.85 to 1.45 m (it differs by piece), `boulder` 0.9 to 1.4,
`skip` 1.2, `barricade` 1.15, `crate_row`, `low_wall`, `stone_wall` and `barrier` 1.1, `hedge` and `planter_small` 1.05, `sandbags` 0.96, `drums` 0.92.
`pallets`, `tyres` and `log` can be lower than 0.9 m: then they are not cover. `fit_crate` is as high as its `high` option.

A bare kerb, a thin `railing`, a lamp post, a bush and a bench with nothing beside it are **not** cover. A raised bed or a flight of steps
counts only if its wall is 1 m high or more. Check a prop's real height before you rely on it.

**Ways.** The squad must be able to move, advance and flank under fire. So from each squad entry to each enemy area there are at least
**two covered ways**:

- a **direct advance**: the short way, from cover to cover;
- a **flank**: a way that reaches the enemy from a side at least 45 degrees away from the direct one, and stays 15 m or more from it, or behind
  buildings, for at least half its length.

A **covered way** has no bare stretch over the table's limit, except **smoke crossings**. A smoke crossing is a bare stretch on purpose, up to
20 m, with cover at both ends, that one smoke grenade could hide: a street, a yard gate, a gap between two halls. At most two on each way.
Give most maps at least one, on the direct advance: that is what makes smoke worth carrying.

Write each way down and walk it on the plan. A **bare stretch** is a length of the way where an enemy position can hit the walker and there is no cover within
3 m that shields them from that position.

| Place (section 6) | Longest bare stretch on a way | Planned open shots allowed on the map |
|---|---|---|
| Town street, old town, market, slum (6.6, 6.8, 6.9) | 10 m | 2, up to 25 m each |
| Government, villas, hotels, school, hospital, campus, church, cemetery (6.5, 6.7, 6.13, 6.16) | 12 m | 2, up to 35 m each |
| Bus station, ruins (6.14, 6.17) | 12 m | 2, up to 30 m each |
| Barracks, prison, border, industry, docks, rail (6.2, 6.3, 6.4, 6.10, 6.11, 6.12) | 15 m | 3, up to 50 m each |
| Stadium, rural, coast, dam (6.15, 6.18, 6.19) | 15 m | 3, up to 60 m each |
| Airfield (6.1) | 15 m | 3, up to 80 m each |

These numbers are starting values set by judgement, not yet tested in play. A map's brief may change them. Smoke: in the program a cloud cannot
spread further than 20 m from the grenade, and it blocks sight only where it is thick. So 20 m of crossing is half the widest it could be. How
wide and how long it hides in play is still to be measured.

**Open ground by design.** Some places are defined by ground with no cover: a runway, a parade ground, a wide river, a dam crest. There
the lack of cover is the design. It limits where one can assault from, calls for smoke or a sniper of one's own, and lets a few men
hold off many who have to cross it. Such ground is declared in the layout, never left to be guessed:

```json
"open_ground": [{"name": "runway", "why": "no cover: smoke, a sniper, or another way in", "area": [-210, 100, 210, 150]}]
```

- `area` is `[x0, z0, x1, z1]`; use `"polygon": [[x, z], ...]` for another shape. Declare the feature and its strip, no more.
- Nothing solid stands on it, for cover or for any other reason. A thing that belongs there, such as a flagpole, is named in `"keep": ["flagpole"]`.
- No enemy is posted on it. `cover_check.py` only notes one that is, so look for the note. Move him to the edge (section 2, working default).
- Name the same rectangle in `no_posts`, or the build may stand lamp posts on it.
- Crossing it has no length limit, needs no smoke crossing and never fails a way. The ways up to its edges keep the normal limits.
- Where a way has to cross it, a missing flank is a note and not a fault.
- Declare only a feature that defines the place. An empty yard or street is not open ground by design: give it cover.

A **planned open shot** is a smaller bare stretch left on purpose: a pitch, a bridge, a quay. Each one:

- is named in the report, with its two ends and the reason;
- has cover at both ends, within 3 m;
- is not part of either covered way. If the place has only one way through (one bridge, one crest), put low cover along it at the normal
  spacing, or declare it open ground if being open is what it is for.

**Keys for the whole map** that this work often needs:

| Key | Values | Does |
|---|---|---|
| `"clutter"` | `false`, or a number: 1 is normal, 0.5 half | loose litter and small things strewn by the build. It works on the **whole map**: `false` inside a fort also cleans the street outside. At 0.3 a 260 m fort still got about 900 patches, so a military map takes `false`. `rubbish` pieces placed in the layout are separate: delete those inside the wall yourself |
| `"no_posts"` | `[[x0, z0, x1, z1], ...]` | the build's own lamp posts stay off these rectangles and 1 m round them. Lamps that the layout places are not affected |
| `"tier"` | `affluent`, `ordinary`, `poor`, `derelict`, `industrial`, `none` | wall paint, wear and kind of litter. Without it the kit goes by the map's name, else `ordinary` |
| `"open_ground"` | see above | ground that is bare by design |
| `"style"`, `"marksman"`, `"machine_guns"`, `"gun_spots"` | see 3.1, 3.2 and section 9 | the fighting style and its special places. The checks do not read them yet; write them all the same |
| `"place_type"` | the types in `cover_check.py`, such as `barracks` | picks the limits in the table above. Without it the map's name decides |
| `"bare_limit"` | metres | a limit of the map's own, where the brief gives one |

On a shared map `"clutter": false` is too much for the civilian side. Use 0.5 there, and look at the military side in the pictures.

**Other amounts.** At each squad entry, two pieces of full cover within 12 m. At each position the enemy holds, one low and
one full piece within 6 m. At least one way brings the squad within 30 m of each enemy marksman or machine gun from cover to cover.

**An entry on an empty corner** still needs its two full pieces. Use what that street would have: a yard wall with a gate, a hedge over 2.1 m,
a delivery lorry (`box_truck`) along the kerb, a `bus_shelter`. A `poster_column` is too narrow to count. Each needs an owner you can name ("the yard wall of the house at ...").
That is not filler. A wall on both sides of a road near the map's edge can count as a second boundary row (A1): then use a wall on one
side and a parked lorry on the other.

**To cover a bare stretch, try these in order. Stop at the first that fits.**

1. Move the way: a door, a gate or an alley that leads past cover already there.
2. Line up what the place has anyway: cars at the kerb, planters, garden or yard walls of 1.05 m, benches **with** planters, steps with
   side walls, raised beds, stalls, goods by a loading door. One piece every 8 to 10 m, in line with the kerb, wall or row.
3. Plant: a clipped `hedge`, trees in planters.
4. Add full cover only at corners, at entries and where the squad gathers, or where the view itself is ugly.

Never put a thing across a street or at an odd angle to make cover. Never fill a square, pitch or parade ground: cover its edges.

**What belongs where.** "Never" means never in that place, even if a way is bare.

| Place | Full cover that belongs | Half cover that belongs | Never |
|---|---|---|---|
| Airfield, civilian side | terminal, hedge with trees, parked bus at its stop, baggage shed against the terminal | `planter_small`, `low_wall`, parked cars in bays, benches with planters | sandbags, sheds, army lorries |
| Airfield, military side | hangars, parked lorries in a row, blast walls of concrete, fuel tanks in a walled yard, container row against a wall | `sandbags` at posts, `crates` by hangar doors, `low_wall` round tanks | kiosks, stalls, loose sheds |
| Barracks, prison, fort, dam, border | walls, barrack blocks, lorries in the motor pool, `watch_tower`, `stele` or wall sections | `sandbags`, `low_wall`, `barricade` at gates, training walls in a row | kiosks inside the wire, shop signs, sheds in the open |
| Rich street, villas | garden walls, hedges over 2 m, gate pillars, trees in planters, garden house in a garden corner | `hedge`, `planter_small`, fountain rim, parked civilian cars | army lorries, sheds, containers, crates, drums |
| Town street | shop fronts that step in and out, yard walls with gates, delivery `box_truck` at a shop door, `news_kiosk` at a corner, `poster_column`, `bus_shelter` | `low_wall`, cafe planters, stalls, cars at the kerb, `skip` in alleys | sheds or kiosks in the road, army lorries |
| Market | hall piers, stall rows back to back, delivery trucks at the loading side | stalls, `produce_cart`, `crates` by a stall | isolated stalls, sheds |
| Slum, hill barrio | the houses themselves, `tin_fence`, `plank_fence`, water tank on a stand, lean-to touching a house | `low_wall`, `drums`, `pallets`, woodpile, wreck on blocks by a house | lorries on stairs or paths, kiosks in the open, freestanding sheds |
| Industrial | plant buildings, tanks, container rows, `wagon` on track, boiler house, lorries at loading doors | `pipe_run`, `pipe_stack`, `crates`, pallets by doors, low tank walls | kiosks in yards, lone containers at angles |
| Docks | container stacks in clusters, transit sheds, cranes, lorries under a crane or at a shed door | bollards with crates, `barrier`, boats on chocks, net piles | sheds on the quay edge, kiosks |
| Rail | wagons **on rails**, platform buildings, goods sheds | platform edge, benches with crates, buffer stops | wagons off the track |
| Ruins, war damage | `ruined_block`, a fallen front, `bus` or `burnt_car` in a barricade | `rubble_pile`, `low_wall`, `barricade` | clean parked cars, tidy sheds |
| Rural, jungle, coast | rock, trees in clumps, farm building, bank of earth | `boulder`, `log`, `stone_wall`, `woodpile` | containers and lorries with no road to them |
| School, hospital, university | wings, covered walks, garden walls, `stele` | `low_wall`, planters, benches with planters, cars in the car park | sheds in courts, buses on lawns |

**When a `shed` is allowed.** Only if all four are true: it stands within 1 m of a building or a yard wall; its door faces
a path or a yard; something beside it says what it is for (tools, bins, a tap, firewood); there are no more than two on the map
(five for allotments, a camp or a slum). **When a `kiosk` is allowed.** Only on a pavement or square in a civilian place,
its back to a wall or planter, its front to passers-by, at most three on a map, never two within 40 m unless they form one straight row
at a gate, bus station hall or market edge.

### 3.1 Fighting styles

Every map with a fight has one style. The brief names it. It says **how far away the enemies are who can hit the squad**, never how far one
can see: an empty street 200 m long is right in any style if no enemy is posted to shoot down it. Reach a style by choosing where the enemies stand and
where the ways run. Never add a blocker for it.

**What the distances rest on.** Chance to hit with one aimed shot at somebody standing still in the open, by day, for an ordinary enemy (shooting 50), worked
out from the game's program and the median weapon of each class in the item data. Not measured in play; real hits are fewer, since body size,
wounds and burst spread are left out.

| Weapon | 20 m | 40 m | 60 m | 80 m | 100 m | 150 m | Useful to about |
|---|---|---|---|---|---|---|---|
| Pistol | 91% | 72% | 31% | 5% | 1% | 0 | 50 m |
| Shotgun | 96% | 87% | 64% | 19% | 2% | 0 | 60 m |
| Submachine gun | 93% | 83% | 65% | 38% | 13% | 0 | 70 m |
| Carbine | 91% | 80% | 67% | 52% | 36% | 4% | 80 m |
| Rifle | 93% | 85% | 74% | 62% | 46% | 7% | 95 m |
| Machine gun on its bipod, single shot | 96% | 91% | 85% | 79% | 71% | 37% | 130 m |
| Scoped rifle, lying, trained marksman (60) | 98% | 96% | 93% | 90% | 87% | 77% | 200 m |

Somebody running across the line of fire is far harder to hit, and the more so the further away. **An enemy fires only inside his aiming range:** 55 m + a quarter of his EyeSight,
so about 70 m for an ordinary one, whatever he carries. One test in the game agrees: a marksman with EyeSight 200 and a long scope
did not fire at 183 m and walked up to about 100 m. So a far post works only if its man has the EyeSight for it.

| | **Close** | **Mixed** | **Long approach** |
|---|---|---|---|
| In one line | rooms, yards, lanes, corners | streets and yards with one or two longer lanes | a way in that one gun can lock down |
| Distance to the nearest enemy who can hit the walker, for nine tenths of the metres walked under fire | **40 m or less** | 70 m or less | 110 m or less |
| Lanes (below) | none over 60 m | 1 to 3 of 60 to 110 m | 2 to 4 of 80 to 150 m |
| Longest bare stretch | the place's limit, at most 12 m | the place's limit | the place's limit |
| Way through houses, yards and lanes under 12 m wide | at least a third of each direct advance | at least one of the two ways in part | the flank in part |
| Enemy machine-gun posts | 0 or 1, indoors or across one yard, 20 to 40 m | 1 | 1 or 2 |
| Smoke crossings | 1 | 1 on each direct advance | 1 wherever a way crosses a lane |
| Spots where the squad can set up a machine gun or a scoped rifle | none needed | 1 | 2, facing different ways |
| Weapons that should shine | SMG, shotgun, pistol, grenades | carbine, rifle; SMG on the flank | machine gun, scoped rifle, rifle; SMG by the covered flank |

An enemy **can hit** only out to his reach: 70 m for an ordinary man, his aiming range for a machine gunner or marksman. All ways end near an enemy, so short
distances are common in every style. What sets the styles apart is the nine-tenths distance and the lanes.
A **lane** is the line of fire of one machine gunner or marksman, commanding 15 m or more of a way from the distance given. Bare ground along a lane keeps the normal
limits: a lane is dangerous because one must move from cover to cover in it, not because it has none.
Layouts have more `sniper` and `machinegunner` places than a style allows guns. The extra ones are held by ordinary men with a reach of 70 m: say which, in the report. On a
close map all of them are, except one machine gun at most.
A short map (under 120 m) marked Mixed needs one lane of 50 m or more and no more.

**A machine-gun post** is a low wall or sandbags in front, full cover within 6 m, and walls, windows or a parapet that leave it an arc of **60 degrees or less**. The enemy
turns any way he likes: only solid things limit his arc. It commands one lane, 15 m or more of it, at 40 to 110 m. Two posts never
cover the same stretch of both ways to one area. Its blind side can be reached from cover to cover to within 15 m: a good grenade throw.

**A spot for the squad's own gun** has low cover in front, full cover within 6 m and a covered way to it. It commands 20 m or more of ground that the enemy must
cross, at 60 to 150 m. At least one looks at a place where enemy reinforcements come in, so that the squad can hold as well as attack.

### 3.2 An enemy marksman

Some maps, named in their briefs, have an enemy with a scoped rifle in a strong place. He is a problem to solve: kill him early, or keep out of
his sight until one is near enough. One on a map, two at most. All of these must be true:

1. **A strong place:** 4 m or more above the way, parapet or window in front, one stair or ladder up. Walls or parapets leave him an arc of 90 degrees or less.
2. **A way he cannot see:** to each enemy area at least one of the two covered ways has less than a tenth of its length in his sight.
3. **A way to reach him:** from cover to cover to within 30 m, and to the foot of his stair outside his arc.
4. **A counter spot:** low cover at 80 to 150 m with a clear line to him and full cover within 6 m, reached without crossing his lane.
5. **Smoke crossings** wherever a way crosses his lane, 20 m or less, cover at both ends.
6. **He may see a squad entry when the map loads**, which makes the first move count. Then the entry obeys the spawn rule below.

**The spawn rule.** Seconds until an enemy notices somebody standing still by full daylight, no camouflage, looking that way (read in the program,
fastest case; "-" means never):

| Distance | 70 m | 100 m | 120 m | 150 m | 200 m | 250 m | 300 m | 330 m |
|---|---|---|---|---|---|---|---|---|
| Ordinary enemy, naked eye, squad standing | 0.5 | 1 | 1.5 | 2.5 | 4.5 | 6.5 | 9 | - |
| The same, squad crouching | 1 | 2.5 | 4 | 5.5 | 9 | - | - | - |
| Marksman with EyeSight 400, naked eye, squad standing | 0 | 0 | 0.5 | 0.5 | 1.5 | 2.5 | 3.5 | 4 |
| Through a scope of 350 m, inside its narrow circle | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

Running makes the time six times shorter, walking upright four times. So the noticing gives almost no time. **The time comes from his aiming:** about 3 s lying
and 4 s crouching for a marksman of skill 60, after he has turned. Plan with **3 seconds**. Running is taken as 4 m a second, which is a guess.

- Full cover against the marksman within **8 m on foot** of every place where a squad member appears (2 s, and 1 s to spare).
- Distance from him **120 to 150 m**. Nearer is too quick. Further, he may leave his place to walk into range.
- **Nobody without a scope sees an entry:** no clear line from any other enemy post or patrol point within 200 m. From 200 to 320 m the check notes it.
- At most one entry of a map is in his sight.

An unaware enemy watches with his naked eye, as far as the program shows. He takes up the scope only to search a spot where he heard or
half saw something, and to shoot. So "the scope sees them and the eye does not" cannot be promised by day; the distance, the cover and the other posts do the work.

**Keeping him there.** No setting found in the level or actor files orders a man to hold a post. Once the alarm is raised, groups outdoors search and come to the squad. What helps, by reading the program, not
yet tested in play:

- He is a post of one man. He may share a `"squad"` with riflemen near his tower, and is never sent away to look.
- His place carries a building number (a room, a tower, a deck of a building). A group mostly inside buildings does not go searching.
- His aiming range is longer than his longest lane, so he need not walk to fire: EyeSight = (lane in metres - 55) x 4. That is 380 for 150 m, 260 for 120 m.
  The same holds for a machine gunner. More than needed makes his naked eye too sharp.
- In a hostile fixed garrison the script sends him back every 6 s after an alarm, until he is told to come down (3.5).

The map must also work if he comes down: his stair ends where the squad can watch it.

### 3.3 How many enemies, and for what squad

Between **8 and 40** on a map, garrison and reinforcements together. The player comes with 1 or 2, or with 4 to 6.

| | Close | Mixed | Long approach |
|---|---|---|---|
| Squad of 1 or 2: enemies in all | 8 to 12 | 8 to 14 | 8 to 12 |
| of them as reinforcements | 0 | 0 to 3 | 0 to 3 |
| Squad of 4 to 6: enemies in all | 16 to 28 | 20 to 34 | 24 to 40 |
| of them as reinforcements | a third | a third | a third, by a lane the squad can lock |
| Machine guns / marksmen, small squad | 0 / 0 | 1 in all | 1 in all |
| Machine guns / marksmen, large squad | 1 / 0 | 1 / 1 | 2 / 1, or 1 / 2 |
| How a small squad wins | one room at a time, quietly | the flank; one group at a time | smoke or the hidden way; one scoped rifle |
| How a large squad wins | two groups through different doors | one group fires, one goes round | a gun holds the lane, the rest close in |

- Men stand in squads of 3 to 5 (section 3.4), one man to a post. Not more than 4 enemies can hit the same 10 m of a way; 2 for the small squad's numbers.
- Squads stand 40 m or more apart where the map allows, or behind buildings from each other. A shot is heard at 200 m, so the rest will still come: the gap gives a
  small squad time, not secrecy. A silenced shot is heard at 10 m.
- The layout holds places for the large number. Which are filled is decided when the map loads.
- Cover must stop bullets: stone, concrete, earth, sandbags, a thing with two metal sides. One wooden panel or one sheet of metal does not.

### 3.4 Squads, and what alerts them

For a layout with a `"garrison"`. By reading the program and an offline build; not yet played.

- Give every post a `"squad"` name. 3 to 5 men to a squad, all of one `"set"`. Without the name, posts of one set within 15 m become a squad.
- Each man stands within **15 m** of a squad-mate (the build stops otherwise) and **can see one**. Nobody notices the death of a man who stands alone.
  Only a marksman may stand alone.
- Put posts on walking points of the installed map, or the build moves them. No post but a marksman's sees a way in.
- Enemies are hostile from the first moment, and unaware. Never rely on them being neutral at arrival.

| What the player does | Who learns of it |
|---|---|
| Loud shot | everyone within 100 m, fewer and fewer up to 200 m |
| Suppressed shot | 10 m; for certain within 5 m |
| Man falls, in view of another within 60 m | that man, who sends two of his squad to the post |
| Body, in view within 25 m | the game sends one man to it |
| Silent kill that nobody hears or sees | **nobody** |

- Two riflemen of a squad that hears a shot from more than 40 m go to the squad nearest the shooter. They are told only if within 25 m of the man who heard, or in his
  sight. The others follow as the hunt begins (3.5). Reinforcements come only when a man is lost **and** somebody heard or saw.
- The game has no order to hold a post, to flank or to call on the radio, and men have no morale. Do not promise them in a plan.

### 3.5 After the alarm: the hunt

For a hostile map with a `"garrison"`. By reading the program, an offline build and a simulation of the script; not yet played.

What starts it: a loud shot heard from over 40 m, a man who has the player in view within 35 m for two looks running (2 s apart), a man who
is hit and lives, or a man seen falling. A silent kill that nobody sees starts nothing.

| `"hunt"` setting | Default | Meaning |
|---|---|---|
| `first` | 6 s | from the alarm until the first squad leaves its post |
| `stage` | 18 s | between one squad and the next, nearest first |
| `again` | 6 s | between two rounds of orders |
| `leg` | 24 s | before a man is given another place to look at |
| `quiet` | 60 s | without noticing the player: the squads part and comb the whole map |
| `come_out` | 180 s | without noticing him: those who hold a place come out too |
| `last` | 4 men | when this few are left all come out, and go to the player |
| `spot` | 35 m | how near a man must see the player to raise the alarm |

Times are game time. Example: `"garrison": {"hunt": {"stage": 30, "last": 6}, "posts": [...]}`.

**Rules for posts**

- **A way there and back.** Every post, for every role, can be walked to from a way in and left again. Use stairs for a raised post. The build stops
  otherwise, and prints how far it is from a raised post to open ground.
- **Outdoors.** No post in a house, unless the house is a strongpoint. The build stops otherwise.
- **Strongpoints.** One or two houses on a map, three at most with `"style": "close"`: `"strongpoint": "<name>"` on each of its posts. Take a large, central or
  signed house. At least one of its men stands at a window or door with a view of a way, so that he shows himself by firing. Check his view; the
  build does not. `"strongpoints_most"` changes the limit for one map.
- **Ambush.** Give 1 to 4 men outdoors `"stay": "ambush"`, in cover, with a view of a way the squad may take. Not more than half of the small set may stay put, strongpoints
  included. Gunners and marksmen stay by their role and do not count.
- Everybody else hunts. Two men go to a place together, each pair from another side.
- The player must never have to search house by house.

A man with something else to do (fighting, treating a wound) goes when he is done: an order never interrupts him. The script cannot make men flank or keep a formation.
Maps without a fixed garrison have neutral guards. These do not hunt; their posts are all outdoors and reachable too.

## 4. Vehicles

**Sizes as built** (width x length, metres):

| Vehicle | Size | Lies along |
|---|---|---|
| `chevi` `benz` `ford` `willys` `gaz` `uaz` `car_*` | about 1.9 x 3.6 to 4.6 | z at yaw 0 |
| `hilux` | 2.1 x 5.5 | z |
| `unimog` | 2.5 x 5.8 | z |
| `ural` `ural_tent` `ural_open` `ural_civ` `box_truck` | 2.6 x 7.4 | z |
| `btr` | 3.0 x 7.6 | z |
| `bus` | 2.7 x 10.3 | **x** at yaw 0 |
| `fit_bus` | 2.6 x 10.2 | z |

Yaw 0 points north and 90 points east, for anything that lies along z. For `bus`, turn by 90 more.

**Who drives what.**

| Place | Vehicles |
|---|---|
| Military (type `outpost` or `official` in the population data) | `ural*`, `unimog`, `uaz`, `gaz`, `willys`, `hummer`, `btr`, in the owner's colour; 2 or 3 staff cars by the office |
| Civilian | `chevi`, `benz`, `ford`, `hilux`, `car_*`, `box_truck`, `bus` |
| Rich | `car_limousine`, `car_black`, `car_silver`, `car_navy`, `benz`; no lorries except one delivery |
| Shared | each side its own, never mixed in one row |

`kit/vehicles.py` swaps army vehicles for civilian ones on maps whose type is not military. It does not correct their
position. It works on the whole map, so a **shared** map needs you to place the right ones on each side yourself.

**How to park.**

| Pattern | Numbers |
|---|---|
| Car park | `parking_bays` (bays 2.8 x 5.4 m, 6 to a row); aisle 6 m; fill 20 to 40% of bays; 2 or 3 cars for a small place, 5 to 8 for a large one; every car within 3 degrees of its bay line, nose in or tail in |
| Motor pool | one row, side by side, 3.6 m between centres for cars and 4.5 m for lorries, all noses the same way, 3 to 8 vehicles, line of noses straight to 0.2 m; 10 m of clear apron in front |
| Kerb | along the road, 0.25 m from the kerb, at least 6 m from a crossing, 1.5 to 3 m between cars, 2 to 5 to a block |
| Loading | tail 1 to 2 m from a loading door, square to the wall, with pallets or crates within 4 m |
| Queue at a gate or pump | in lane, 2 m between vehicles, 1 to 3 vehicles |
| Bus stand | bays at one angle for the whole row, 4.5 m between centres, one bay in four empty |
| Wreck | `burnt_car` or `car_stack` only, in ruins or a breaker's yard |
| Barricade | `bus`, `burnt_car` across the street **with `"roadblock": true` on the item** |

**Know what the build does to vehicles.** `kit/road_rules.py` runs on every build. Found on 2027-01-01:

- A vehicle on a road that is not along it by a kerb is moved there, by its own longer side (`bus` lies along x).
- Anything solid on a road is moved off it or **left out**, except items named like a road block and items with
  `"roadblock": true`. Every piece of a barricade, whatever it is (bus, wreck, rubble, tyres), needs `"roadblock": true`.
- Compare the counts before and after: `python kit/road_check.py <layout> --all` prints "N moved, N left out".
  If it leaves out something that matters, move that thing. Do not accept the loss.

## 5. Guards, gates and fences

**A guarded entrance is one set of things.** Build all of it or none of it:

| Part | Asset | Where |
|---|---|---|
| Opening in the wall | gap 7 to 10 m | on the axis of the road |
| Gate | `gate`, `"width"` = gap less 1.1 m (each post is 0.55 m wide), `"open": false` for a shut one | in the gap, square to the wall |
| Boom | `boom_barrier`, `length` = road width | 4 to 8 m outside the gate, across the lane |
| Guard house | `fit_hall`, about `w` 8, `d` 6, one storey, `use` `offices`, no shop sign | inside. First choice: the clear spot the brief names. If there is none: nearest wall within 12 m of the gap's side, 1 m or more from the boundary wall, outside the lane, door towards the lane or the gate. Make it down to 6 x 4 m if it does not fit |
| Cover for the guard | 1 or 2 `sandbags` | outside corner of the guard house, not in the lane |
| Light | one `floodlight` or post | inside, **not** in the opening |
| Tower (only for a fort, prison, barracks) | `watch_tower` | wall corners, 2 to 4 on a map |
| Sign or flag | `flagpole` | inside, beside the guard house |

**Guard house and guard room are two things.** The *guard house* is this small hut at the gate. A *guard room* is a larger building where the
guard rests. It may stand anywhere inside the wall. If the plan has one far from the gate, leave it there and still build the guard house.

One main gate and at most one back gate, which has one guard post and not a full set. A walled place needs at least **two ways in** that can be
walked, or the squad has no flank. **Working default: the back gate stands open.** Where a brief has it shut, and no other way in
is left, open it and report that.

**List every opening in the wall before you start**, with a command, from the wall pieces of the layout. Compare with the gates in the brief.
An opening that no brief line names is closed with a piece of the same wall, unless a road runs into it: then it is a gate the brief
forgot, and you report it. A road that runs into a wall with no opening is a fault of the same kind.

**Who gets a guarded entrance:** barracks, prison, fort, border post, dam, seat of government, military side of an
airfield, fuel depot under army guard, a rich owner's fortress, a company headquarters. **Who does not:** streets, markets,
schools, hospitals (unless the brief says occupied), bus stations, villages, civilian terminals, ruins.

**Fences.** One kind per boundary: `railing` (see through), `compound_wall` (solid), `prison_wall`, `fort_wall`,
`hoarding`, `tin_fence`. A military boundary is unbroken except at its gates. Ends meet other ends or a building corner
within 0.1 m. Any opening that a vehicle or aircraft uses must be as wide as that vehicle plus 2 m: 5 m for a lorry,
32 m for a transport plane, 12 m for a small jet or light aeroplane.

**Worn but orderly.** In a military place: lines are straight, things stand in rows, ground is swept, paint is worn and
stained, kerbs are marked. No heaps, no rubbish bags, no shop signs, no stalls. Set `"clutter": false` (whole map, section 3). In a
civilian place: some things are lined up and some are not.

### 5.1 Roofs that lift and walls that hold

**When a roof lifts** (read from the game's program). The game drops a line from half a metre above the selected fighter's
feet. The first surface it meets decides everything: if that surface is written `comp N level L`, every part of building N
with a higher level is hidden. If it is anything else (paving, a road, bare ground, a loose prop), he counts as
outdoors and every roof stays on. How many storeys there are, and whether anyone can stand on them, plays no part.

So for every building one can enter, **including a tall one with a single real floor, a hall, a tower or a hangar**:

1. The walkable ground floor belongs to the building at level 1 and is the top surface indoors. Never lay paving, a
   road, a pad or a rug of another piece over it. The build cuts paving out from under buildings (`kit/floors.py`); it
   can only do so for level paving within 0.35 m of the floor.
2. Everything above the ground-floor walls is the same building at level 2 or higher: the blind upper walls of a building
   that looks two storeys high, the roof, parapets, chimneys, roof trim. There need not be a floor up there.
3. Each storey one can stand on has its own floor at its own level, and everything over it has a higher one.
4. Nothing loose spans a room: a deck, sheet or canopy that is not part of the building stays when the roof goes.
5. Run `python kit/roof_check.py <layout>`: `0 map(s) fail`.

A ceiling over the ground floor is not needed for this and does not cure a roof that stays on. `fit_hall` with two or more
storeys and roof `flat` or `tile` has none: the room is open to the roof slab (6 m, 9 m, ...). If you add one, it is level 2.

**Stairs.** "If it has a walkable second floor, then we need to put stairs inside it." And: "External stairs are fine
as well but that should really be mostly for gaining access to the roof of a building that we cannot normally enter or
for quest related items."

1. A building one can enter that has a walkable upper floor has its stair **inside**. `fit_hall` with `roof: "upper"`
   does this by itself: a flight along the back wall, a stairwell with a rail, the roof at level 3. It needs 7.1 m of
   back wall between doors and a room at least 2.5 m deep, and refuses to build without them.
2. An outside stair is mainly for the roof of a building nobody enters, or for a quest (a quest
   gallery reached from outside is allowed: say so in the report).
3. Levels: ground floor 1, the stair 1, upper floor and its walls 2, the roof over it 3 (as the shipped levels do).
4. Run `python kit/upper_check.py <layout>`: `0 map(s) fail`.

**When a wall holds.** The game never tests the stored links between walking points against the walls. A link that runs
through a wall is a hole in it, and the drawn path goes straight through. The build cuts every such link, and what can
only be reached through a wall is left out of the walking grid: if that makes a building `cannot be entered`, give it a
door; do not put the link back. The same goes for rails and parapets: where a plank, stair or catwalk goes on, leave the
rail out (`_roof_access(..., onward=True)`). Run `python kit/wall_check.py <layout> --quick`: `0 through something`, no
`DECKS OUT OF REACH`.

### 5.2 Rooms inside a building

"The hallways are tiny, they should be twice this size and while there are rooms, there is literally nothing to them, no
reason they should exist. If we have a room, it should have a purpose and they should not all be the same size."

**State: these are the rules; the kit does not follow them yet.** `fit_hall` still makes narrow hallways and bare, equal rooms until
[INTERIORS.md](INTERIORS.md) is built. Until then give every named building its `sign` and `use` rightly, and say in the report that its rooms are bare.

1. **Every building has a purpose, every room a use.** The purpose comes from the sign, the district and how rich it is. A stranger who sees
   a room without its name can say what it is from its furniture. If a space has no use, take the wall away.
2. **Hallways are 4.4 m wide** (wall middle to wall middle, 4.2 m clear), never under 2.0 m clear between benches and cabinets. A building under 11.4 m
   deep has no hallway: rooms in a row, or a large front room with small ones behind.
3. **Rooms differ in size.** The largest is at least 1.6 times the smallest. Equal rooms only where real ones are equal: guest
   rooms, cells, classrooms, wards, offices. Shops, bars, workshops, mess halls and stores have one great open room.
4. **Neighbours differ.** Two buildings within 60 m never have the same plan inside.
5. **Furniture stands as people would set it:** backs to walls, desks with a chair, beds with the head at the wall, tables in the open, stock in rows.
6. **Nothing blocks a way or a window.** Clear: 1.5 m inside an outer door, 1.1 m at an inner doorway, 0.9 m before a window, 1.0 m round every named
   place, entry and patrol point. Things touch each other or stand at least 0.9 m apart.
7. **Cover.** A room of 20 m2 or more has at least one thing to crouch behind: counter, metal cabinet, crates, drums. Thin wood hides a man
   but does not stop a bullet. A great hall has a piece about every 8 m.
8. **True models only**, from the game's own files. No furniture put together from boxes, except counters and goods shelves.
9. Furniture and carpets belong to the building at level 1. A loose rug or table keeps the roof on (5.1).

| Purpose | Front room | Behind it | Size of the rooms, m2 |
|---|---|---|---|
| house | living room | kitchen, bedroom, bath, second bedroom | living 14-48, kitchen 8-26, bedroom 9-30, bath 4-14 |
| flats, rooming house | lobby with benches | flats; single rooms with bed and stove, a shared washroom | lobby 12-60, single room 14-40 |
| villa | living room | dining room, study, kitchen, bedrooms, bath | dining 14-60, study 9-26 |
| shop | sales room: counter, shelves | stock, office, toilet, the owner's rooms | sales 18-260, stock 8-80 |
| bar, cafe | bar or dining room: counter, tables | kitchen, stock, toilet, card room | 28-260 |
| hotel | reception: counter, sofas | guest rooms, dining room, kitchen, laundry | reception 16-110, guest room 11-34 |
| workshop, factory | work bay or machine hall: benches, parts | parts store, office, lockers | 40-900 |
| warehouse | store hall: goods in rows | office, lockers | 60-900 |
| offices, town hall, bank | reception or counter hall | offices, archive, meeting room; the bank a vault | hall 16-260, office 9-34, vault 6-22 |
| clinic | waiting room | examination, ward, medicine store, surgery | ward 28-200, examination 9-32 |
| school | lobby | classrooms, library, office | classroom 28-120 |
| barracks, mess, headquarters | guard room, mess hall, reception | dormitory, washroom, lockers, arms store; kitchen; briefing and radio room | dormitory 28-220 |
| prison block, guard house | guard room | cells, washroom, dormitory | cell 6-22 |
| cinema, community hall | lobby, meeting hall | seats in rows, projection room; kitchen | 50-900 |

What the map author does: give each **named** building a fitting `sign` and `use` (and `purpose`, once built). Put no named place where
furniture must stand, such as tight against a wall, without need. Check: `python kit/interior_check.py <layout>` once it exists; until then B17.

## 6. What each kind of place must have

Each table: the thing, how many, how arranged. All "must" lines are checked before you report.

### 6.1 Airfield (shared or military)

| Must have | Number | How |
|---|---|---|
| Runway | 1 | `paving` `asphalt_plain` 30 m wide, at least 300 m long, with `runway` markings on top (edge lines, centre dashes, threshold bars, numbers, edge lamps). No pavement strips beside it, no walls, sandbags, containers or vehicles within 10 m of its edges |
| Taxiway | 1 or 2 | 12 to 15 m wide from apron to runway, with `taxi_line`; the fence between them has an opening of at least 32 m, or there is no fence |
| Apron | 1 | paved, in front of hangars and terminal, clear lane 30 m wide to the taxiway |
| Hangars | 2 or 3 | side by side, fronts on one line, doors to the apron; 12 m clear in front of each door |
| Control tower | 1 | sees runway and apron; top of the cab above every roof |
| Terminal (civilian side) | 1 | front to the road, back to the apron |
| Car park (civilian side) | 1 | 12 to 24 bays in front of the terminal, 2 to 5 civilian cars |
| Fire station | 1 | sign says so or none; two garage doors; one lorry inside or in front |
| Fuel dump | 1 | 2 or 3 tanks inside a low wall, one gate, one tanker; 40 m from hangars |
| Aircraft | 3 to 6 | old jet fighters in one row, all at one angle, 14 m between centres, on the military apron; one light aeroplane on the civilian apron; any wreck off to one side with a skid mark, not on the apron's centre |
| Windsock | 1 | beside the runway, in the open |
| Military entrance | 1 | full set from section 5, on its own road, apart from the civilian one |
| Inside fence | 1 | between the civilian and military sides, with one guarded gate |

Never: a runway with a kerb or sidewalk, lorries on the runway, a guard at the terminal's public door, shop signs on
hangars or the fire station. **Cover:** the long runway view is allowed. The apron is crossed from hangar to parked
aircraft, tug, fuel lorry and blast wall, each no more than 15 m apart.

True sizes: transport C-47 19.4 m long, 29 m span. Old MiG fighters about 14 to 17 m long. Light aeroplane 8.3 m long,
11 m span. Ural lorry 7.4 m. Man 1.8 m.

### 6.2 Military base, barracks, fort

| Must have | Number | How |
|---|---|---|
| Wall, unbroken | 1 | with towers at 2 to 4 corners |
| Main gate | 1 | full set, section 5 |
| Parade ground | 1 | 40 x 30 m or more, flat, empty except a flagpole at one end and a saluting base. Declare it as `open_ground` and in `no_posts`. Do not fill it with cover. Edge it with a low wall or planters that can be used as cover, and post the enemy there, not on it |
| Barrack blocks | 3 to 6 | same size, same colour, parallel, equal gaps of 8 to 12 m |
| Headquarters | 1 | faces the parade ground; flag, two staff cars |
| Armoury | 1 | inside its own fence with one gate; no windows to the street |
| Motor pool | 1 | open shed plus a row of 4 to 8 lorries and jeeps, a fuel point, a work bay |
| Mess, wash house, guard room | 1 each | anywhere inside; the guard room is not the guard house at the gate (section 5) |
| Stores | 1 | containers in one row against the wall, all parallel |

Never: kiosks, stalls, civilian cars in the motor pool, a monument where the parade should be, shop signs.

**Things the kit has no asset for.** Use the stand-in, and say in the report that it is one:

| Wanted | Stand-in |
|---|---|
| Saluting base | `fit_crate`, `w` 3, `d` 6, `high` 0.4, `texture` `concrete_plain`, at the end of the parade beside the flagpole |
| Inspection pit | `paving` 3.6 x 7 m, `asphalt_plain`, `lift` 0.06, one jeep over it, `drums` and `crates` beside it. Not under a roof: one surface indoors (rule 9) |
| Military fuel point | `storage_tank` `radius` 1.6, `high` 2.2, in `low_wall`s with one gap, `drums` beside it. **Never `fuel_pumps`**: its canopy carries a fuel company's sign |
| Numbers on barrack blocks | none. Leave them out. Do not use a shop sign |

For any other missing thing: leave it out, or use the plainest piece of the right size. Never use one that carries the wrong sign.

### 6.3 Prison

Outer wall with towers at the corners, a second fence inside it with 6 m of clear ground between, **one** front gate as a
double gate with a guard house, one shut service gate, cell wings off a centre, 2 to 4 exercise yards (each empty except a
bench or a goal), visitors' room with its own door outside the inner fence, kitchen and laundry by the service gate, 1 or 2
prison vans in the forecourt, staff car park outside with 2 to 4 cars. Vendors may stand along the road outside in one
row. Never: anything climbable within 3 m of the wall, kiosks or sheds inside.

### 6.4 Border post

One road, one boom per side, a customs building on each side, an inspection bay with a canopy and one vehicle in it, a
queue of 2 to 4 vehicles in lane on each side, a flag per country, a holding yard with rows of impounded vehicles, a
barracks or guard room, lights at the booms. Fences run from the customs buildings to the river or the map's edge, with
no way round except the one the brief names.

### 6.5 Government quarter

The main building on an axis: gate, forecourt, steps, door. Railing round it. One guarded gate with boom. Flags in a row.
Paved square with a statue at its centre, lamps in rows, benches with planters. Official cars in one row in the forecourt
(3 to 6). Side buildings in two or three pale colours. No army lorries except a guard detachment parked in one row in a
side yard, unless the brief says siege. Never: kiosks or sheds on the axis or in front of any entrance.

### 6.6 Town street, old town, commercial street

| Must have | Number | How |
|---|---|---|
| Street | 7 to 9 m carriageway | pavement 2 m on both sides; lamps every 20 to 25 m |
| Fronts | continuous | sign, awning, door and windows on every ground floor; heights differ by a storey every 2 or 3 houses |
| Shops | about 1 house in 3 | each with its own sign; a trade shows at the door |
| Cars | 6 to 12 a map | at the kerb |
| Side alleys | 1 every 40 to 60 m | 3 to 4 m wide, dressed (`dressed_wall`, bins, washing) |
| A small square or corner with a use | 1 | benches facing something, a planter, a cafe or fountain |
| Bus stop | 0 or 1 | `bus_shelter`, and a `fit_bus` in lane if wanted |

Never: a shed in the street, a kiosk in the carriageway, a front with no door or window, two shops with the same sign.

### 6.7 Rich suburb, villas, hotels

Plots behind one continuous wall each, one colour to a plot, a gate with a paved walk to the front door, clipped hedges,
lawn `ground_mk_lawn` (never `ground_grass_j13`), a pool or fountain on some plots, a garage or carport with one car in it,
2 to 6 good civilian cars at the kerb. Hotels: a forecourt with a turning circle, a canopy at the door, planters, a
car park with 5 to 8 cars, pool court with loungers and umbrellas. Private guards only at the gate of the plots the brief
names. Never: army lorries, sheds, kiosks on lawns or beaches, containers, crates, rubbish, graffiti.

### 6.8 Market

Stalls in straight double rows, back to back, aisles 3 m wide, all facing the aisle. Each row sells one or two kinds of
goods. A hall or roof over the middle. A loading side with 2 or 3 delivery trucks square to it. Carts at the ends of aisles. Bins
by the loading side. 30 to 80 stalls for a market map. Around the edge, shop fronts. Never: single stalls dotted about.

### 6.9 Slum, hill barrio, shanty

Houses touching or 1 to 2 m apart, never on a grid, one storey and a few with a second. Paths 1.5 to 3 m. Washing, water
tanks, drums by doors, wires from poles. One open place everybody uses (pitch, tap, chapel step). One or two shops in
house fronts. 0 to 3 old cars, only where a road reaches. On a hill: terraces with stairs that do not line up, retaining
walls, and no vehicle above the last point a road reaches. Grass is `ground_grass_j04` or bare earth. Never: lorries on paths or
stairs, freestanding sheds, kiosks in the open.

### 6.10 Industrial: factory, mill, brewery, refinery

| Must have | Number | How |
|---|---|---|
| The process, readable | 1 chain | raw material in, plant, store, loading out, joined by pipes, rail, conveyor or road |
| A landmark of the trade | 1 or more | chimney, tanks, vats, silos, headframe, loading rack |
| Works gate | 1 | gap, gate, lodge. Boom only if the brief says guarded |
| Loading bay | 1 or 2 | 1 to 3 lorries, tails to the doors, pallets beside them |
| Storage yard | 1 | one kind of thing, in rows, aisles of 4 to 6 m |
| Workers' car park or bicycle rail | 1 | 2 to 5 cars |
| Office | 1 | by the gate, different colour |
| Tanks | as the trade needs | each or each pair inside a low wall, a way in over steps or through one gap, joined by `pipe_run` |

Never: containers turned at odd angles, lorries in the lanes between tanks, kiosks, shop signs on plant buildings.

### 6.11 Docks, piers, fishing harbour

Quay edge with bollards and a clear 8 m strip for cranes. Cranes in line along the quay. Transit sheds parallel to the
quay. Containers in clusters of 4 to 12 that form lanes with turns, never one straight row longer than 30 m. Lorries under a
crane, at a shed door or in a row by the gate. Ships or boats **in the water alongside**. A customs or harbour office. A
gate with a lodge. Fishing harbour: 6 to 12 boats, nets drying, ice house, fish market with its doors to the quay, a slip.
Nothing stands in the last 2 m before the water except bollards and ladders' heads. Open sea has no wall across it.

### 6.12 Rail station and yard

Station building facing a street, forecourt with a few cars or a bus, platforms with canopies, track in parallel lines
5 m apart, wagons **on** the track in strings with gaps of 3 to 6 m to pass through, one locomotive at the head of a string,
signal cabin, goods sheds with track or road to a loading side, buffer stops at dead ends. Never: a wagon or container
across the rails.

### 6.13 School, hospital, university (institutions)

One main entrance that is obvious: path, steps, name sign. Wings joined by covered walks. Courts with a purpose (play court,
garden, ambulance bay). Fence or wall with 2 or 3 gates, unguarded unless the brief says occupied. Car park with 3 to 8 cars.
Hospital: ambulance bay by the emergency door with 1 or 2 vehicles, a signed door, a garden. School: play court with goals,
bell or flag, low walls. University: lawns, planters, notice boards, bicycle rail. Never: buses on paths or lawns, sheds or
kiosks in courts, shop signs on wings.

### 6.14 Bus station

A hall, 2 or 4 rows of bays at one angle with canopies between, one way in and one way out for buses, 10 to 16 buses with one
bay in four empty, a repair shed with a pit, ticket windows, benches, 1 to 3 `news_kiosk` or food stalls **under the
canopy or against the hall**, a taxi rank with 2 or 3 cars.

### 6.15 Stadium, bullring

A closed ring of stands with named gates and tunnels, an empty field, floodlights at four corners, ticket booths **beside each
gate**, a car park along one side with 8 to 20 cars in rows, food stalls in one row outside the main gate. The open field is a
long sight line on purpose. Break it only with what an event or a prison camp would put there (stage, rows of tents, a
fence), as the brief says.

### 6.16 Cemetery, church, monument

Graves in rows facing one way, with walks that cross, family vaults along the main walk, a chapel at the end, a wall with one
main gate. A church has a forecourt with steps, and nothing within 8 m of its great door. A monument stands at the
centre of its circle on a paved base, with planted beds round it, and traffic goes round it. Never: sheds between graves.

### 6.17 Ruins, earthquake, barricades

Damage has a cause and a direction: shell craters, fire, a fissure, a fallen front with its rubble in front of it. At least
five different ruin shapes (size, height, roof, colour), none in a grid of alike blocks. Something still recognisable: a
theatre front, a fountain. Barricades close a street from wall to wall with one way through or none, and face one way.
Relief camp: tents in straight rows with 2 m walks, a water point, a queue line, a first aid tent. Every vehicle in a
barricade has `"roadblock": true`.

### 6.18 Rural: village, hill, jungle, mine, quarry, farm

Buildings face the path. A well, a yard, a field or plantation in rows. Trees in clumps, not evenly scattered. Rock where the
ground is steep. Tracks 3 to 5 m wide that go somewhere. Vehicles only where a track reaches: 0 to 3. A mine has a headframe,
winding house, ore store, spoil heap and a track joining them. A guarded camp has one lookout that sees the road, and one way
in that is watched. Never: town kerbs, city walls, street lamps, containers with no road.

### 6.19 Coast, lighthouse, dam

The water is flat and runs to the horizon. No wall across it. Cliffs are rock, not masonry, unless it is a quay. A
lighthouse stands at the highest or outermost point with its keeper's yard. A dam has a crest road, railing on both sides,
a control house, a powerhouse below with its transformer yard fenced, and a guard post at **each** end of the crest.

## 7. Self-check (mandatory)

Run all. Paste the last line of each into your report. `<s>` is an empty scratch folder of your own, without spaces in its path. Give each
slow check its own.

**Order and time.**

1. Quick, seconds to a few minutes each: A1, A1a, A2, A3, A4, A5. Run them first and mend what they find.
2. Slow: A3a, A6, A7, A8, A8a. In the first trial A6, A7 and A8 took about **25 minutes each** on a 260 m map while other builds were running. A8a took about 5.
   Start them together, in the background, each with its own log file, and do other work meanwhile. One that prints nothing for a
   long time is not stuck. Do not start more than the machine can carry (processor under 90%).
3. After a mend, run the quick ones at once, and the slow ones again only when no mend is left.

**Paths.** All of the A checks take the path of a layout anywhere. The preview tools do not (section 8).

| # | Command | Must show |
|---|---|---|
| A1 | `python kit/edge_check.py <layout>` | `0 map(s) fail` |
| A1a | `python kit/solids_check.py <layout>` | `0 map(s) fail` |
| A2 | `python kit/floors.py <layout>` | `0 map(s) fail` |
| A3 | `python kit/window_check.py <layout>` | `walk-through 0` on the map's line |
| A3a | `python kit/wall_check.py <layout> --roofs --quick` (slow: it builds the map) | `0 map(s) fail`; report the number of moves through a wall |
| A4 | `python kit/stash_check.py <layout>` | `0 boxes at fault` |
| A5 | `python kit/road_check.py <layout> --all` | nothing in the road but intended road blocks, and **the wall or backdrop that closes the map's edge**: where a road meets the edge, `compound_wall` and `city_backdrop` within about 3 m of the edge or beyond it are listed as "in the road" and are right. Anything listed further in is a fault; read "left out" |
| A6 | `python kit/build.py <layout> <s>` (or `urban_build.py` for town surfaces) | `cannot be entered: none`; working doors `0 of them with no walking link through`; read every "moved" line |
| A7 | `python kit/urban_check.py --layout <layout> <s>` | `0 walking points cannot be got to`; `0 wall corners ... without a turn point` |
| A8 | `python kit/check_map.py <layout> <s>` | `0 bad`. Its list of long sight lines is for information: do not act on it |
| A8a | `python kit/cover_check.py <layout> <s> --picture <out.png>` | `0 map(s) fail`. It answers B9 and B14; look at the picture |
| A9 | after an install by whoever owns the game folder: `python kit/check_links.py <map>` and `python kit/wall_check.py --installed <map>` | `through a shut door the link does not list` 0; `0 through something` |

Maps with cliffs or water may keep a few unreachable points (A7). Write the number before and after: it must not rise.

Then answer these by reading the layout, with a command, and write each answer down:

- [ ] B1. How many `shed`, `kiosk`, lone lorries, buses and containers are left? For each: what is its use?
- [ ] B2. Is every "must have" line of section 6 present? Give asset and position for each.
- [ ] B3. For every vehicle: bay, row, kerb, gate, pump, loading door, queue, wreck or barricade? "None" is a fault.
- [ ] B4. Is every entrance either a full guarded set, a back gate with one post, or plainly open? List **every** opening in the wall. Are there two ways in that can be walked?
- [ ] B5. Does any named building carry a sign for another trade? (an armoury called a bar, a fire station called a petrol company)
- [ ] B6. Is every opening clear: nothing solid within 1.5 m in front of a door, 12 m in front of a hangar door, no lamp inside an opening?
- [ ] B7. Is anything mounted on a wall that is not there?
- [ ] B8. Is the size of every landmark within 10% of the real thing?
- [ ] B9. Does the squad have two pieces of full cover within 12 m of each entry?
- [ ] B10. Are there places for the large squad's number of enemies, by style (section 3.3), and does a set for the small squad make sense on its own?
- [ ] B11. Is `ground_grass_j13` absent?
- [ ] B12. Do all `entries`, `exits`, patrol nodes and named places still stand on clear, reachable ground?
- [ ] B13. Does any story or private name appear in a file that goes in the public repository?
- [ ] B14. For each entry and each enemy area: which is the direct advance, which is the flank? For each way: its length, its longest bare stretch in metres, its smoke crossings? Then every planned open shot with its two ends and reason.
- [ ] B15. Which style is the map? Give the nine-tenths distance, each lane with its post and length, each machine-gun post with its arc and blind side, each spot for the squad's own gun.
- [ ] B16. If there is a marksman: his place and height, his arc, the way he cannot see, the counter spot, and for an entry in his sight the distance and the metres to full cover. Who else sees an entry?
- [ ] B17. What is each enterable building for, and does its sign say the same? Which ones have bare or equal rooms (5.2)?

## 8. Pictures to look at before you say done

A check that passes does not mean it looks right. Every fault in the journal was on a map whose checks had passed.
Keep pictures out of the repository: they hold the game's textures.

| # | Picture | How |
|---|---|---|
| P1 | The whole map from above | `<s>\src\Minimap.tga`, written by A6 |
| P2 | Each defining feature, from above and at eye level | `python kit/grounds_preview.py <game> <work> <out> <map>:<x>:<z>:<radius>:<eyex>:<eyez>:<aimx>:<aimz>`. Radius 30 to 45. Use the `before` pictures, which show the layout as the build makes it unless it sets `"grounds": true` (then `after`). File names hold only the map's name, so give each view its own `<out>` folder |
| P3 | Each squad entry, looking into the map | the same, eye at the entry |
| P4 | Each gate, from 20 m outside | the same |
| P5 | Each car park and motor pool from above | the same |
| P6 | Each new or changed prop alone, and beside a `ural` and a man | `urban_preview_props.py -- <game> <out> --only a,b` |
| P6a | Inside: one building of each purpose, roof off, from above and at eye level (once 5.2 is built) | `urban_preview_props.py`, once it takes `--options` and `--no-roof` (INTERIORS.md, step 2) |
| P7 | Night | `python kit/light_preview.py <work> <out.png> --night`, only after a full bake |

`grounds_preview.py` and `tier_preview.py` take a map's **name** and read `layouts/<name>.json` beside their own `kit` folder. For a layout kept
anywhere else, make the snapshot of section 2, step 3, put the layout into the snapshot's `layouts` folder under the same name, and run
the tool from the snapshot. Never put a trial or private layout into the repository's own `layouts` folder for this.

**P1, from above, answer:**
- [ ] Can a stranger say in five seconds what this place is? Name what told them.
- [ ] Are there small boxes dotted over open ground? Any at all is a fail.
- [ ] Do vehicles form lines? Is any at an angle of its own?
- [ ] Is there only one line of roofs along each edge?
- [ ] Does any wall cross another wall, a fence or a road?
- [ ] Is open ground one flat colour over more than 40 x 40 m with nothing on it that explains it?

**P2 to P5, at eye level, answer:**
- [ ] Standing on each way, where is the next thing to crouch behind? Is it within the distance of section 3?
- [ ] Is the view still open over the low cover, where the place should have a view?
- [ ] Does anything hang in the air, sink in the ground, or flicker where two surfaces meet?
- [ ] Is there a lamp, sign or pipe with no wall behind it?
- [ ] Does every landmark have depth: engines, glass, wheels, legs? A flat picture or a box is a fail.
- [ ] Beside a lorry and a man, is each thing the right size?
- [ ] Do signs face the street, read the right way round, and match the building?
- [ ] Is there something to crouch behind and something to stand behind at the entry?
- [ ] If this is military: straight lines, no litter? If rich: no dirt, no crates?

If any answer is a fail, go back to the step that made it. Do not report it as a known issue and stop.

## 9. Checks still to be written

Each is a script that reads a layout **after** `tiers`, `vehicles` and `road_rules` have been applied in memory, as
`build.py` does, prints one line for each fault with asset and position, and ends `N map(s) fail` with exit code 1 when N is
not 0. `cover_check.py` is written. Until the others exist, answer the section 7 question named.

**Kit fault, mended**

| Where | Fault | Wanted |
|---|---|---|
| `kit/plan_draw.py`, `break_sight` | placed `kiosk`, `shed`, `truck`, `bus`, `container` at 28 degrees to shorten lines over `m.limit` | **done 2027-01-01**: replaced by `cover_report(m)`, described below. Layouts made before then still hold what it placed |

**What `break_sight` became: `cover_report(m)`.** It adds nothing to the plan and never looks at how long a view is.

1. Ways: from each entry to each point in `m.chokes` and each objective, the shortest walk on the planner's own grid, then a
   second walk with the cells within 15 m of the first made four times as dear. Print "no flank" if the two are less than 15 m apart for most of their length.
2. Every 1 m along a way, measure the distance to the nearest cover piece, wall or building face that gives cover.
   More than 3 m is bare. The plan holds no enemy places, so this is the simple test without direction.
3. Print each bare stretch over the map's limit (`m.bare`, from the table in section 3): way, both ends, length. Draw it in red on the SVG.
4. Print up to three places for low cover on it, 8 to 10 m apart, beside the nearest kerb, wall or row, with that line's angle. Print
   the pieces that suit `m.place_type`. **The author chooses and places them.**
5. Stop calling it with `m.limit`. Keep `longest_sight` as a printed number only, never as a problem. Retire `m.limit` and `m.blockers`.

**Checks**

| Name | Exact rule | Answers |
|---|---|---|
| `filler_check.py` | Fail each `shed` that has no wall of a building, `compound_wall` or fence within 1.0 m of one of its sides. Fail each `kiosk` that is not on a paved surface, is inside a guarded area, or is within 40 m of another and not in one straight row with it. Fail if sheds exceed 2 (5 for `shanty`, `village` or tents present) or kiosks exceed 3. Fail each `container` with no other container, wall or building within 3 m | B1 |
| `parked_check.py` | For each vehicle find its long axis from its solids. Pass if (a) within 3 degrees of parallel to a `parking_bays` line and inside a bay; or (b) in a row: two or more vehicles within 6 m, axes within 3 degrees, centres within 0.3 m of one line; or (c) within 1.0 m of a road edge, within 5 degrees of its direction; or (d) within 3 m of a loading door, `boom_barrier`, `fuel_pumps` or `loading_rack`, square or parallel within 5 degrees; or (e) `burnt_car`, `car_stack` or `roadblock`. Everything else fails | B3 |
| `place_check.py` | A table `kit/place_types.json`: for each type of section 6, `{asset or group: [min, max]}` and the `never` list. A layout names its type with `"place_type"`. Fail on a missing, surplus or forbidden asset. Count after the build's own changes, so a barricade whose buses were dropped fails | B2 |
| `gate_check.py` | For each run of wall or fence round an area marked `"guarded": [x0, z0, x1, z1]`, list gaps of 2 m or more. Each needs a `gate` or `boom_barrier` within 8 m and a building within 15 m. Gaps in runs not marked must have neither. Also fail a `boom_barrier` with no road under it | B4 |
| `taxi_check.py` | `"routes": [{"from": [x, z], "to": [x, z], "width": w}]` in the layout. Sweep a strip of that width along straight pieces; fail on any solid higher than 0.3 m inside it. Use 32 for a transport plane, 5 for a lorry | B6 |
| `opening_check.py` | For every door and hangar opening: no lamp, sign or solid whose box meets the opening's box (width x height x 0.6 m either side); nothing solid within 1.5 m in front (12 m for `hangar`). For every lamp with a bracket: a wall face within 0.3 m behind it at its height | B6, B7 |
| `sign_check.py` | Each building may carry `"role"`. A table maps roles to allowed sign words; a role such as armoury, barracks, fire station, library, guard room, plant or ward allows only its own. Fail a mismatch, and any sign used twice except the fuel company | B5 |
| `scale_check.py` | A table of true sizes for aircraft, vehicles, tanks, lighthouses and doors. Fail a piece whose bounds differ by more than 10% | B8 |
| `cover_check.py` | See the full rule below this table | B9, B14 |
| `enemy_check.py` | From the population data: two sets for each map, `small` and `large`, each within the table of section 3.3 for the map's style; never under 8 or over 40. Every man at a lane post has EyeSight of at least (lane - 55) x 4 and a weapon useful at that distance (3.1) | B10 |
| `interior_check.py` | Rooms without purpose or furniture, hallway under 4.1 m clear, equal rooms, equal neighbours, blocked doors and windows, budget: rules R1 to R9 in [INTERIORS.md](INTERIORS.md#7-the-check-to-write-kitinterior_checkpy) | B17 |
| `grass_check.py` | Fail `ground_grass_j13` in any texture key | B11 |
| `name_check.py` | Search public layouts for every word of a private word list | B13 |

**`cover_check.py`, in full** (written; `python kit/cover_check.py --test <scratch>` runs the made-up squares)

`python kit/cover_check.py <layout> <scratch> [--picture out.png]`

1. *World.* Build the solids and walking links in memory as `check_map.py` does (`capture`, `blocked_at`), after `tiers`, `vehicles` and
   `road_rules`. Ground height counts: all heights are above the floor at that point.
2. *Ways.* Use `"ways": [{"name", "points": [[x, z], ...]}]` from the layout if it is there. If not, make them: from each of `entries` to the
   middle of `battle_places.defend`, to `commander`, and to the middle of each group of `guard` places (group those within 25 m). Each
   group is an *enemy area*. The direct advance is the cheapest walk over the links, with each bare metre counted as four. For the flank, search again with
   links within 15 m of the first made four times as dear, except in the last 15 m. It is a flank if at least half of it is 15 m or more from the direct
   way or has a building between, and the two arrive from directions 45 degrees or more apart, measured 30 m before the enemy area.
3. *Enemy positions.* All `guard`, `sniper`, `machinegunner`, `commander` and `defend` places, gun height 1.5 m.
4. *Exposed.* Sample each way every 1 m. A sample is exposed to an enemy position within 150 m if the line to the walker's
   chest, 1.3 m up, is clear.
5. *Covered.* An exposed sample is covered from that position if some walking point within 3 m, reachable in 5 m of walking, has its line at 0.6 m
   up blocked by a solid whose near face is within 1.5 m of that point. Then somebody can crouch there. Note if the line at 1.6 m is
   still clear: that is low cover.
6. *Bare.* A sample is bare if there is at least one position it is exposed to and not covered from. Join neighbouring bare samples; a covered gap
   shorter than 2 m does not end a stretch. With no enemy positions in the layout, use the simple test: bare if no cover within 3 m.
7. *Limits.* From `"place_type"` by the table in section 3, or `"bare_limit"` in the layout. A longer stretch passes only if it lies within 3 m of a
   line in `"open_shots": [{"from": [x, z], "to": [x, z], "why": "...", "max": m}]` (`max` only where the brief allows more than the table), and that line has cover within 3 m of both ends, is no longer than
   the table or `max` allows, and the map has no more of them than the table allows.
   Samples on `"open_ground"` (section 3) are never bare, and it ends a stretch; what stands on it fails.
   A bare stretch up to `SMOKE` metres (one constant, 20 until the game's smoke cloud is measured) with cover within 3 m of both ends passes as a smoke crossing, at most two to a way.
8. *Fail* for: an entry and enemy area without **both** a covered direct advance and a covered flank; a bare stretch over the limit that is neither a smoke crossing nor a planned open shot; a
   planned open shot on either covered way; an entry with fewer than two solids 2.1 m high within
   12 m; an enemy place without one low and one full piece within 6 m; a `sniper` or `machinegunner` that no way approaches to within 30 m without
   breaking the limit.
9. *Never fail or warn* for the length of a view. Only *note* a map with no smoke crossing at all.
10. *Print* for each way: name, direct or flank, length, smoke crossings with both ends, longest bare stretch with its ends and the position that commands it, share of cover that is low. Last line
    `N map(s) fail`. `--picture` draws the ways from above: green covered, yellow bare within the limit, blue smoke crossing, red over the limit.

As written it also settles these. Cover counts from 0.9 m up, since kit sandbags and tombs are 0.94 to 0.96 m, and a piece under 0.95 m long is a post.
A bank of earth counts. `railing`, `wire_coil` and the unseen boxes over water stop no bullet. Market stalls are 0.76 m solid and do not count.
`"ways"` replace the found ways only for the entry and area they join. A layout with no `"place_type"` gets one from its name, and the output says so.

Test it on small made-up layouts first: an empty 60 m square with one guard (must fail), and the same square with a 1.05 m wall 2 m long every
9 m beside the way, square to the guard's line (the way must pass with the view
still open, and the map must still fail for want of a flank); then the same with a second walled way from the side (must pass).

**What `cover_check.py` still needs: judging by style** (not written)

New layout keys: `"style"`: `close`, `mixed` or `long`; `"marksman": [{"at": [x, z], "height": m, "reach": m}]`, each one also in `battle_places.sniper`;
`"gun_spots": [{"at": [x, z], "watches": [x, z]}]` for the squad's own guns. Without `"style"` nothing below runs, and the output says so.

1. *Distances.* Give each position a reach: 70 m, or the `"reach"` of an entry in `"marksman"` or in a like list `"machine_guns"` (150 and 110 if not given). A `sniper` or `machinegunner`
   place in neither list is an ordinary man. For every sample of every way that some
   position within its reach can hit (step 4, before cover is asked about), take the distance to the nearest such position.
   Print the half and nine-tenths values over the map. Fail if the nine-tenths value is over the style's row in section 3.1. Leave out samples on `open_ground`.
   Keep `RANGE` at 150 m for the bare stretches until a test in the game shows that ordinary enemies never fire beyond their reach.
   **Never measure the length of a view**, and never fail a line that no enemy position looks along.
2. *Lanes.* For each listed machine gun and marksman, join its exposed samples that lie at the style's lane distance or more. 15 m of them together is a lane. Fail on a number or length
   outside the row.
3. *Limit.* For `close` use the smaller of 12 m and the place's limit.
4. *Arc.* For each listed machine gun and marksman, test 72 directions at gun height: open if the line is clear for 25 m. Fail if open directions span more than 60 (90)
   degrees. An indoor post of a close map is measured at 10 m.
5. *Blind side.* A machine gunner needs a covered way to within 15 m whose last 30 m he cannot hit. Two machine gunners fail if each can hit both ways to one area.
6. *Marksman.* Use his real height, not 1.5 m above the ground, as the gun for `marksman` and for posts on decks. Then fail each of the points 1 to 5 of section 3.2 that is not met:
   height; share of the better way in his sight, a tenth at most; a covered way to within 30 m; a counter spot, which is a walking point 80 to 150 m away with a clear line at
   1.1 m, low cover and full cover by it, reached on a way he cannot hit for more than a smoke crossing.
7. *Entries.* Take all walking points within 4 m of each entry. For each position without a scope, patrol nodes included, and a clear line to chest height: fail within
   200 m, note to 320 m. For each marksman with a clear line: fail if the distance is under 120 m or over 150 m, or if from any of those points the shortest walk to a point where his
   line at 1.6 m is blocked is over 8 m. Fail a second entry in his sight. Constants: `AIM_TIME` 3.0 s, `RUN` 4.0 m/s, `SPARE` 1.0 s; reach = (AIM_TIME - SPARE) x RUN.
8. *Gun spots.* Each has low cover in front, full cover within 6 m, and commands 20 m of walking ground at 60 to 150 m. Fail if there are fewer than the style asks.
9. *Crowding.* Fail 10 m of a way that more than 4 positions can hit.
10. *Cover that stops bullets.* A table of thin assets (single wooden panel, single sheet) that count as hiding but not as cover. Start: `tin_fence`, `plank_fence`, `hoarding`.
11. Last line adds: style, nine-tenths distance, number of lanes, longest lane.

Test squares: two guards 30 m apart round a yard (passes close, fails long); one post down a 120 m lane with walls every 9 m and a walled flank (passes long, fails close); the same
lane with the post taken away (must give no lane, however long the view); a marksman 130 m from an entry with a wall 6 m away (passes), 12 m away (fails), and with an ordinary guard beside him (fails).

**What the population script needs** (`kit/population.py`, not written)

| Now | Wanted |
|---|---|
| `FEWEST_FIGHTERS, MOST_FIGHTERS = 12, 30`, `MOST_GUARDS = 30` | 8, 40, 40. Two numbers for each map, `small` and `large`; on loading, the script counts the player's squad: 1 to 3 gives `small`, 4 or more `large` |
| every post draws any weapon of its faction; no faction has a scoped rifle or a machine gun | roles `marksman` and `machinegunner` for each faction, with weapon, sight, EyeSight by lane, prone-shooting skill 60. Rifles and carbines at posts that look 50 m or more; SMG, shotgun and pistol indoors |
| lookouts are filled by height | the `marksman` and `machinegunner` places of the layout first, as squads of one |
| reinforcements 60 m or more from the entries | the same, and on long maps by the lane a gun spot watches |

The whole set should run from one command, `python kit/check_all.py <layout> ...`, that prints a table of maps by checks.

## 10. What to report

1. The map, the layout file changed, and where your copy of the old one is.
2. What was removed, with counts before and after from a command.
3. What was added, by the "must have" lines, each with a position.
4. The last line of A1 to A9, and the answers B1 to B16.
5. Which pictures you made, their full paths, and the answers to section 8.
6. **Choices I made**: each one, the other option, and why. Name the working defaults you used.
7. Every `battle_places` entry you moved: old position, new position, reason.
8. Faults the brief did not name: mended or left.
9. The kit version from step 3, and whether the quick checks say the same with the kit as it is now.
10. Stand-ins used for missing assets.
11. What you did not do, could not check, or think is still wrong.

Say "built and checked offline" if that is what happened. Only a person or agent who has played the map may say it works in the
game. If the player says something new about maps, add it to [MAP-FEEDBACK.md](MAP-FEEDBACK.md) the same day, with the
rule it becomes.
