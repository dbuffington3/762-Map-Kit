# Enemy AI in 7.62 Hard Life

What the AI does, what steers it, and what a modder can change, from static reading of the program and data.
**None of it has been confirmed by an experiment in the game** (section 13 lists the experiments).

## How to read the tags

| Tag | Meaning |
|---|---|
| **[V]** | Read in the code or data. The symbol and address, or the file, is given. It is still a reading of decompiled code, not an observation of the running game. |
| **[I]** | Inferred: follows from names, partial code or data, but not traced end to end. |
| **[U]** | Unknown. |

Addresses are from a debug build of `HLA.exe` that ships with symbols. The retail exe is a different build:
addresses differ there, and behaviour could differ too **[U]**. `<game>` is the game folder.

## Summary

- The AI is **hand-written C++ in the exe**: groups of fighters run a *group plan* (patrol, search, attack,
  defend, retreat), each fighter runs a queue of *personal plans* (go to, shoot, inspect, throw grenade), and
  short *emergency plans* interrupt both. There is no script or data file that describes its decisions. **[V]**
- **Sight is a timer, not a yes/no.** Inside about 1.5 times the observer's sight range a target in the field
  of view is noticed at once. Beyond that it takes 0.5 to 10 seconds, or never happens. **[V]**
- **Walking is silent to the AI.** Normal and crouched walking carry 0.1 m. Running, speed-walking and crawling
  are heard. A gunshot carries 200 m, a suppressed one 10 m. **[V]**
- The AI's hearing does **not** depend on the Hearing skill. **[V]**
- Soldiers break off only when **badly hurt (below 30% health) or unable to fight**. No morale system and no AI
  healing was found. Retreating soldiers leave the sector through the nearest `ExitPlace`. **[V]/[I]**
- **Difficulty changes tactics, not stats**: how groups search and take attack positions. Easy also turns on
  "simple plans", which removes several clever behaviours. **[V]**
- **Level data matters a lot**: cover and corner points drive search, cover, retreat and movement; patrol paths
  make patrols; exit places are escape routes. **[V]**

## 1. Structure

| Layer | What it is | Where |
|---|---|---|
| Per tick | handle warnings and emergency plans, then run each AI side | `AICycle` 5cc750 **[V]** |
| Soldier sides | new sightings become attack plans; bodies are noticed; plans run; idle groups get a search plan; groups are merged and split | `AICycleSoldiers` 5cced0 **[V]** |
| Civilian sides | only the simple reaction plan (stand, look around, panic) | `AICycle` 5cc750 **[V]** |
| Group plans | patrol, search (3 kinds), gather at point, attack, defend, retreat (several) | enum `PlanTypes` **[V]** |
| Attack sub-plans | shoot from here, approach, attack from a point, fire on an area, launcher, hide | enum `SubPlanTypes`, 5f44a0-600cb0 **[V]** |
| Personal plans | move, keep distance, take a pose, inspect, single or burst fire, grenade, step-turn, take object, leave sector, panic | enum `PersonalPlanTypes`, 5e93e0-5f44a0 **[V]** |

Outside combat the soldier plans run at intervals of 3 to 8 seconds, with a cheaper pass in between. In combat
they run every tick. With `FastAI` on, a tick can be skipped for up to 1 s when the frame rate is under 5
(`AICycleDelayed` 5ccdd0). **[V]**

### Which plan a group gets

Each group has a behaviour (no reaction, just stand, patrol, search, defend, sniper, force search, move search).

- A group with no behaviour set becomes **search** (`AGroup::SetBehaviour` 5da9d0). **[V]**
- Fighters placed on a named patrol path form one **patrol** group per path, always at the hardest AI level
  (`MPManager::CreateNeededAIGroups` 6b2090). **[V]**
- Civilians are grouped as **just stand** (same function). **[V]**
- No caller in the engine was found that assigns **defend** or **sniper** behaviour (callers of
  `SetBehaviour` and `AddAIGroup` checked). So the Defend plan may only come from a save, or be unused.
  No route from a `DefendPlace` to it was found either. **[I]**
- A search group that is **mostly inside buildings does not go searching**: it holds where it is
  (`CreateSearchPlan` 5d0ec0, `MostlyInBuilding` 5d5290). **[V]**
- Search groups only start searching once the side is in combat; before that they use the simple reaction
  plan (same function). **[V]**

Small search groups with the same behaviour are merged, and a search group larger than five is split in two
(`ManageGroups` 5d16b0). **[V]**

## 2. Sight

Each observer and target pair has a *time to discover*. It counts down while the target stays visible; the
target is seen when it reaches zero. An entry is dropped after about 1 s out of sight.
(`CalculateDiscoverMeTime` 572ce0, `SetDiscoverMeTime` 575950, `UpdateDiscoverMeTime` 5764d0.) **[V]**

### Field of view

Half-angles (`InFOV` 5754c0, `GetFOV` 575030). Outside them a target is never noticed. **[V]**

| Observer is | Full view | "Focus" cone |
|---|---|---|
| idle or snap aiming | 81° | 27° |
| rough aiming | 63° | 18° |
| aiming | 45° | 13.5° |
| optic aim, iron sights | about 3° | 3° |
| optic aim, collimator | 45° | 13.5° |
| optic aim, scope | half the scope's view angle | the same |

Night vision goggles replace the field of view when idle or rough aiming. **[V]**

### Range

`e` = EyeSight / 100. Range in metres, before the observer's current vision factor (which drops after a flash)
**[V]**:

| Observer is | Range R |
|---|---|
| idle or snap aiming | 40 + 10e |
| rough aiming | 40 + 25e |
| aiming | 55 + 25e |
| optic aim, bare | 200 |
| optic aim, collimator or other sight | 55 + 25e |
| optic aim, scope | the larger of the scope's effective distance and 55 + 25e |

With optics, range falls back toward 55 + 25e when the light is poor for that sight. A head-damaged observer
has a range of 10 m. **[V]**

### How far away a target "looks"

The real distance is stretched by darkness, camouflage and pose **[V]**:

1. Light on the target `L` = baked map light plus dynamic lights, at most 1.
2. `L' = L × (1 − 0.7 × camouflage)`.
3. `D = distance × (1 + 0.25 (1 − L')) × (2 − L')²`. Full light, no camouflage: D is the real distance. Pitch
   black: five times the distance.
4. D is multiplied by a pose factor that also depends on the time of day: lying 2 to 3.5, crouched 1.5 to 2.5,
   standing 1 to 1.5.
5. With night vision the light rules change: very bright targets cannot be seen at all.

### From distance to time

- D within R, or anything up to 1.5 R: **noticed at once**. **[V]**
- Otherwise `x = (D − R) / R`, raised to the power 1.3 when above 1, and raised again toward the edge of the
  view. The time is x seconds rounded down to half seconds; above 10 s means never. **[V]**
- Then multiplied by `2^(1.5 × Stealth / 100)` of the target (up to 2.8 times). Since zero stays zero,
  **Stealth only matters beyond 1.5 R**. **[V]**
- A target that was seen before and has moved less than 3 m is re-acquired five times faster. **[V]**

While time is counting, the target's activity speeds it up (`GetDiscoverCoef` 574e60, table at 8ebe98):
standing and speed-walking counts 4x, running 6x, side steps 2x, shooting or reloading 1.1x, throwing or
looting 2x. Lying movement is mostly 1x. **[V]**

Example: a guard with EyeSight 60, idle, in good light, has R = 46 m and notices a standing man without
camouflage at once out to about 69 m, and a lying one out to about half that. **[I]** (arithmetic on the
above).

### Line of sight and first contact

- Rays go from the observer's head to several body points of the target; smoke blocks them. Between two AI
  sides more than 20 m apart only one ray is used (`CanSeeObjectFullInfo` 573bf0). **[V]**
- A side that has not seen someone for 20 s treats them as a new enemy (`CheckVisibility` 557fa0). **[V]**

### Camouflage

(`ZMonster` camouflage at 441b00, `<game>\Data\HardLife.zip` → `HARDLIFE\camouflage.xml`) **[V]**

```
camouflage = uniform part (0.35, x condition) + head item (0.1) + paint (0.05)
             + min(Camouflage skill / 100 x 0.5, 0.5),          at most 1
```

The uniform and head parts use the better of `jungle value × sector jungle` and `urban value × sector urban`.
A "full cover" suit uses a larger uniform part and ignores head and paint. **A sector not listed in the file
counts as jungle 1.0, urban 0.0.** The map kit adds no entry, so on a kit town urban patterns do nothing until you
add one. GEG Redux ships its own version of this file.

## 3. Hearing

### How far sounds carry

| Sound | Radius | Source |
|---|---|---|
| gunshot | 200 m | `DrawFlashEffect` 5b9150 **[V]** |
| suppressed gunshot | 10 m | same **[V]** |
| launcher | 200 m | `DoLaunch` 58d090 **[V]** |
| reload, working the bolt | 15 m | 58e6d0, 58b2f0 **[V]** |
| removing an attachment | 5 m | 544d40 **[V]** |
| steps: standing run or speed-walk | 25 to 35 m by ground, × (load/max load + 0.5) | `PlayStepSound` 6fff90, `INI\SOUNDS` **[V]** |
| steps: fast crouch | 10 to 20 m, × the same | **[V]** |
| steps: lying | 3 to 8 m, × the same | **[V]** |
| steps: normal, back, side or creeping walk, standing or crouched | **0.1 m** | 6fff90 **[V]** |
| explosions | the explosion sound carries no hearing radius; AI reacts by other paths | 5ae260, 5af450 **[I]** |

Step values are percentages of 100 m in the `STEP_SOUNDS` block of `INI\SOUNDS`; metal and gravel are loudest.

### Who hears

`SoundSideEffect` 64c670 → `AIListenSound` 5dc460 **[V]**: every AI side that is not friendly to the source and
does not already see it passes the sound to each of its groups. Each fighter hears it for certain within half
the radius, with a chance falling to zero at the full radius. **The Hearing skill is not used for this.** It
affects only what your own side hears (the question marks).

### What they do about it

(`ListenSound` of each plan) **[V]**

- **Idle or reacting:** turn to look and inspect the point.
- **Patrol:** the nearest hearer goes to check; if there is no straight walk there and it is within 25 m, he
  moves in with safe corner turns. Others who heard it look that way.
- **Search:** the same, but a sound 25 m or more away with no straight walk **redirects the whole group's
  search** to that area.
- **Attack and retreat:** members who are free and cannot see an enemy look at the point.

*Inspecting* means turning, choosing the eye or aim mode that would discover a target there fastest, and waiting
that long. Above Easy, if the unit cannot see the spot it may replace it with the position of an enemy within
15 m, even one it has not seen (`HandleInspectPointPPlan` 5ebd20). **[I]**

In practice a loud shot across open ground makes most groups only **turn and look**; they walk there when there is
no straight walk. **[V]** A man remembers a sound for 3 s (`CanHear(listener, source)` in scripts). A script gets no event
for a shot; it can only ask `CanHear`. Loud and suppressed are told apart by distance: nothing but an unsuppressed
shot is heard from more than 40 m. **[V]**

A near miss makes a "bullet nearby" sound only for your selected fighter. **[V]**

## 4. Alert and group reaction

`AIEvent` 5cd9e0 **[V]**:

- **First contact:** the observer drops what he is doing and takes a 6 s *encountered* emergency plan (shoot at
  once, no grenade). Friends within 5 m who can see the enemy join at once.
- On the **first** sighting the function returns before it tells the other groups; later sightings are passed on. **[V]**
- The sighting is passed to **all other groups of the side**, and to allied AI sides that are hostile to the
  target.
- **Shot at or hit by someone unseen:** an *alert* emergency plan, spread to the same side within about 31 m
  who are searching or idle. Only a man who is **alive after the hit** raises it: a clean kill alarms nobody
  (`BulletHitFinally` 5aa8a0). **[V]**
- **Bodies:** a dead or unconscious friend is noticed by a living soldier within 25 m who has a line of sight,
  checked once a second. The group gathers: one runs to the body, waits 1 to 3 s and the others keep station
  (`AICycleSoldiers` 5cced0, `GatherAtPointPlan::Execute` 5e1870).

Sharing goes by **side**, not by script squad: all men with the same enemies are one side (`ReBuildSides` 6b5ab0).
**[V]** Each `RebuildAttitudes` makes the sides and groups anew and wipes their plans, so call it seldom.

"Battle start" is thrown as soon as a side at war with the player is on the map, without anybody having seen anybody
(`SAutoSaveManager::Tick` 6e8090, `GetEnemyCount`); the game also saves by itself then. **[V]** Nothing turns a
neutral man hostile by distance. **[I]**

The *alert* plan (`CreateEnemyAlertEmergencyPlan` 5d66c0) **[V]**: the unit takes the shooter's position with an
error of up to about 10% of the distance. Against a working suppressor it may fail to work out where the fire
came from and pick a random dangerous spot within 50 m. It often drops prone (80%), may fire into the area,
may run to cover, and may throw one of at most two "reaction" grenades per tick. It starts 0.5 to 1.5 s late
(1 to 3 s when passed on by a friend) and lasts 8 to 15 s.

Other interrupts (`HandleGlobalWarnings` 5cfec0) **[V]**:

- **Grenade** within 9 m and visible: run to cover. A player's grenade gets a reaction delay, longer when it is
  not in view.
- **Flash grenade** within 30 m and visible: look away and wait.
- **Burst fire** passing close: a soldier without a sniper rifle or machine gun, more than 20 m from the
  shooter, goes prone and is held down for a few seconds.

## 5. Attack

A sighting turns a search or patrol group into an **attack plan** (`CreateAttackPlan` 5d0d20). Groups set to no
reaction ignore it; defend groups use the defend plan. **[V]**

- The attack is remembered. An enemy who is out of sight but still within 10 m of where he was last seen is
  kept indefinitely; otherwise the group gives up 30 to 50 s after the last sighting and searches
  (`SimpleAttackPlan::Execute` 5e6b20). **[V]**
- Each fighter is given a sub-plan by comparing hit chances from where he stands and from candidate attack
  points: shoot from here, move up, join a group attacking from one point, or use a launcher
  (`CreateSubPlans` 5e5e00). The exact scoring is only partly read. **[I]**

### Attack from a point: the four styles

(`AttackFromPointSubPlan::Execute` 5fb420) **[V]**

| Situation | Style |
|---|---|
| two or more bodies at the spot (not on Easy) | stand back and aim |
| one man, mostly indoors, or Easy's simple plans | queue (take turns) |
| AI level 0 without simple plans | 70% queue, 30% upper firing point |
| AI level 1 (Normal) | about half upper point, half cover |
| AI level 2 (Hard) | cover; with exactly two men, half upper point |

What each style does movement by movement is named in the code but not traced **[I]**.

### Choosing a target

(`CreateOptimalFirePPlan` 5ee6a0, `HandleSingleFirePPlan` 5f0750) **[V]**

- Cheapest target wins, where cost is **time needed to fire**, increased for each friend already shooting it
  (so fire is spread), ×0.3 if already aimed there, ×0.5 within 4 m, and much higher for a shocked target.
- For that target it tries stance × aim mode × burst, computing its own hit chance and time, and also the
  enemy's chance against it, and picks a quick option with a good enough chance. It aims at the head when that
  is as good. Aiming below 25 to 40% is avoided.
- **Stance:** it will not go prone under 25 m or crouch under 8 m for this.
- **Melee:** when it cannot shoot and is within about 2 m: bayonet, knife or fists.
- **Bursts:** used against several targets, two close ones, very close range or with a machine gun. The burst
  sweeps across the targets (arc 15° to 90°, wider the better the hit chance); 3 to 5 rounds at one man, long
  strings or the whole magazine at several (`HandleBurstFirePPlan` 5efe90). Far off, it may crouch or lie.

No accuracy bonus or penalty for the AI was found: it shoots with the same weapon and skill maths as the
player. **[I]**

### Grenades

**[V]** (`CreateOptimalFirePPlan` 5ee6a0, `GetThrowVariation` 5ef8e0, `ThrowingPointIsOKForUs` 5f2480,
`ImplementThrowGrenadeBeforeAttack` 5fe920)

- Thrown when its own hit chance is under 70% and it is either unseen or not under a good return shot; it
  looks for enemies bunched within 6 m, and for targets inside buildings.
- Cancelled if a friend within 12 m of the landing point could be hurt.
- Error is 5 to 25% of the distance, less with higher **Throwing**.
- A group assaulting a point may throw first. Simple plans (Easy) turns that off.

### Weapons and ammunition

Every 3 to 11 s a fighter checks his equipment (`IdleCheck` 5db100) **[V]**: switches to the best weapon he has
for the range and role; in combat picks up a better weapon or ammunition from the ground; defend groups get
their ammunition refilled for free.

## 6. Retreat, panic, healing

`ManageGroup` 5d13c0 **[V]**, only for sides in combat:

| Condition | Result |
|---|---|
| health below 30% of starting health, or legs too damaged | moves to the side's **retreat group** |
| blinded, or no usable ammunition, no knife and no unarmed enemy nearby | moves to the **no-weapon retreat group** |

Retreating (`RetreatPlan::Execute` 5e2f50, `GetBestRetreatCP` 5e3500): in single player a fighter heads for the
**nearest `ExitPlace` and leaves the sector**. Without one he runs to a cover point away from the enemy, keeping
10 m clear of them, and shoots if cornered. **[V]**

- **Panic** is for civilians and animals only (`SimpleReactionPlan::Execute` 5e7d50). **[V]**
- **No morale** value or surrender was found. **[I]**
- **No AI healing** was found: no personal plan heals, and the cure check is called only from the player's
  cursor. **[I]**
- **"Last enemy help"** (on for Easy and Normal): the last survivor is made to run at your fighter; if no path
  exists it is moved, or killed (`CreateHelpPlayerWhenLastEnemyEmergencyPlan` 5d7a20). **[V]**

## 7. Search and patrol

- **Patrol** (`SimplePatrolPlan` 5e73b0-5e7bb0): members walk the path's points standing, setting off one at a
  time, and loop. **[V]**
- **Search** (`SimpleSearchPlan` 5e82a0-5e9010): the map's cover points are sorted into a quad-tree of areas
  (`CollectCoveredPoints` 5d5910; **outdoor points only**). A leader walks from area to area, sometimes
  skipping one to three, and the others keep near him. **[V]**
- The search style follows the AI level **[V]**:

| AI level | Search style |
|---|---|
| 0 | plain |
| 1 | with safe turns at corners |
| 2 | covering each other in pairs or more; a lone man uses safe turns |

When fighting ends, a side is told to check the last enemy position (`AIEvent` code 5). **[V]**

## 8. Movement, corners, doors, ladders

- Characters walk the map's **control points and their links**; short moves are checked directly
  (`CreatePathTo` 579ba0). **[V]**
- **Turn points** (cover points with two normals) are used for safe corner turns and leaning, and as cover.
  See [AGENTS.md](../AGENTS.md) and [FORMATS.md](FORMATS.md). Missing turn points mean poor cover use. **[V]/[I]**
- Attack and retreat paths weigh exposure to the enemy through an "attack graph" built over the points
  (`CreateAttackGraph` 5e4ff0). **[I]**
- Doors and ladders are part of path finding (`ModifyStepWithDoors` 581fc0, ladder handling in the motion
  code), so the AI should use them like the player. Stairs are just linked points. **[I]** (The kit's design guides advise
stairs over ladders; how well the computer uses ladders is untested.)

## 9. Skills and difficulty

| Skill | Effect on the AI |
|---|---|
| EyeSight | sight range (section 2) **[V]** |
| Stealth | as a target: slower discovery beyond 1.5 R **[V]** |
| Camouflage | as a target: up to +0.5 camouflage **[V]** |
| Throwing | grenade accuracy **[V]** |
| Hearing | none for AI hearing **[V]** |
| Shooting, Reaction and the rest | through the general weapon and action maths **[I]** |

| Difficulty | AI level | Simple plans | Last enemy help |
|---|---|---|---|
| Easy | 0 | on | on |
| Normal | 1 | off | on |
| Hard | 2 | off | off |
| Custom | 2 | from the file | from the file |

(`GetDefaultAILevel` 5d3af0, `SetGameComplexity` 70dcc0) **[V]**. **Simple plans** removes, among other things:
the extra personal alert, passing a first contact to friends who can see, the grenade before an assault,
some timing between fighters approaching, and the close-range correction when inspecting. **[V]** that these
check the flag; the list may be incomplete.

Enemy *stats* rise with the story's **game level (CGL)**, not with difficulty: see section 10.

## 10. Strategic AI (world map)

This part lives in the **quest script** (`HardLife.e1p`), so it can be changed without touching the exe.
**[V]** unless marked.

- Once per game hour-type tick the script processes sector loyalty, the government, the player, the rebels, two
  named factions and random attacks (`StratAI::Process`).
- **Random bandit raids** (`HandleRandomAttack`): on an unloaded sector, on a timer of 24+2·CGL to 72+4·CGL,
  halved at CGL 0-5, two thirds at 6-11, one and a half times above; 3 to 7+CGL guards.
- **Faction attacks** (`GlobalSide::StandardProcessAI`): roughly a 1 in 24 chance per tick to schedule one when
  none is pending, needing a near-full source garrison; the attack type follows the game phase.
- **Patrols** (`HandlePatrolFound`, `PlayerClickedPatrol`): hostile patrols attack each other; clicking a
  hostile one attacks, otherwise follows.
- **Game level:** advances by kills. Kills per level 1 to 11: 30, 40, 50, 60, 70, 80, 100, 120, 150, 190,
  240, then 300. Levels 7, 9, 15 and 16 are set by the story instead.
- **Enemy gear and quality by level:** government patrols are police and soldiers at 1-6, carabineers and
  soldiers at 7-9, soldiers at 10-13, special forces after. Level 10 opens more targets.
- **Hostility:** a side attitude matrix plus per-person settings. A uniform disguise or a sector's special
  entry rule suppresses hostility unless the sector ignores uniforms.

How the engine resolves patrol meetings and unattended battles (`SquadData`, 6aa000-6ac800) was not analysed.
**[U]**

## 11. What level data steers the AI

| Data | Used for | Tag |
|---|---|---|
| control points and links (`MARKS.CP`) | movement, search areas, cover, retreat, corners | **[V]** |
| `PatrolPath` in `.places` | a patrol group for fighters placed on it | **[V]** |
| `ExitPlace` | where retreating fighters leave; also used by the hardest search | **[V]** |
| `DefendPlace`, `GuardPlace`, `SniperPlace`, `CommanderPlace`, `MachinegunnerPlace`, `SkirmishPlace` | where quest scripts put people; no tactical code reading them was found | **[I]** |
| building numbers on points | indoor groups hold; search ignores indoor points | **[V]** |
| baked light and lamps | discovery range | **[V]** |
| sector entry in `camouflage.xml` | how well uniforms hide | **[V]** |

## 12. Tunable parameters

Paths are inside `<game>\Data\HardLife.zip` unless noted. A mod folder can override them (GEG Redux does).

| File | Key | Meaning | Shipped value |
|---|---|---|---|
| `ActorsINI\*` (441 files) | `EYE` | EyeSight: sight range | bandit regular 60 |
| `ActorsINI\*` | `STH` | Stealth: harder to discover far off | bandit regular 20 |
| `ActorsINI\*` | `CAM` | Camouflage | per file |
| `ActorsINI\*` | `THR`, `SHT`, `REA` … | throwing, shooting, reaction | bandit regular SHT 50, REA 40 |
| `ActorsINI\*` | inventory file | weapons decide role (sniper, machine gunner), grenades, optics, night vision, suppressor | per file |
| `INI\SOUNDS` | `STEP_SOUNDS` items | step loudness, percent of 100 m, per ground | walk .15-.25, run .25-.35, crouch .10-.20, crawl .03-.08 (the walk row is not used when walking normally) |
| `HARDLIFE\camouflage.xml` | influences | head, uniform, paint, skill weights | 0.1, 0.35, 0.05, 0.5 |
| `HARDLIFE\camouflage.xml` | sector `jungle` / `urban` | which pattern works there | default 1.0 / 0.0 |
| `<game>\GameComplexity.e6c` | type, then 12 flags; 10th is simple plans | custom difficulty | seen: custom, simple plans 0 |
| `<game>\Config.e6c` | `FastAICoeff` | **share of map points randomly skipped** when the AI plans attack positions (`CreateAttackGraph` 5e4ff0, `CreateAttackPoints` 5f8340) | 0.8 (also the built-in default) |
| `<game>\Config.e6c` | `FastAI` | skips AI ticks at very low frame rate; also changes path handling | true |
| `HARDLIFE\HLA.xml` | `AIEventExtension`, `DetectFoldedFix` | extra AI events for scripts; a detection fix | 1, 1 (effects not traced) |
| `HardLife.e1p` | strategic phrases | raids, patrols, attacks, game level, hostility | section 10 |
| `.places` | patrol paths, exit places | patrols and escape | per sector |
| exe, 8ebe98 | pose × movement table | how activity speeds discovery | section 2 |
| exe, 8ebef8 | pose × movement table | a second table, apparently for the camouflage indicator | **[I]** |
| exe, 8eb248 | 35, 700, 200 | shot sound distances; 200 is what the AI hears | section 3 |

`FastAICoeff` **[V]** is the most interesting switch: at 0.8 the AI looks at only about one point in five.
Lowering it should give better attack positions at a processing cost **[I]**.

### What can be changed, and how

| Change | How | Effort |
|---|---|---|
| Sharper or duller enemies | ActorsINI skills and equipment | easy |
| Smarter attack positions | `FastAICoeff` | easy (try it) |
| Harder or easier tactics | difficulty / custom flags | easy |
| Louder or quieter steps | `INI\SOUNDS` | easy |
| Patrols, escape routes, cover | `.places` and control points | easy to moderate |
| Raids, attacks, patrol strength, level curve | quest script (questkit) | moderate |
| Scripted behaviour | Lua: `CreateNewPatrol`, `FollowPatrol`, `AttackPatrol`, `SetPatrolSpeed`, `SetLocalRelations`, `SetHLASkill`, `SetCurrentGameLevel`, `MonsterSetPose` (names only, arguments not traced) | moderate |
| Sight ranges, view angles, retreat threshold, sound radii, tactics choice | patch constants in the retail exe (find them again there first) | hard |
| New behaviour (healing, morale, flanking) | code injection | very hard |

## 13. Experiments to run in game

In order of value. Keep a save; change one thing at a time.

1. **Silent walking.** Walk, then run, behind a guard facing away at 15 m. Expected: only running turns him.
2. **Suppressor.** Fire one shot at 30 m and at 120 m from unaware enemies, with and without a suppressor.
3. **`FastAICoeff` 0.8 vs 0.0** on the same save and fight. Watch where attackers go, and the frame rate.
4. **Instant-sight distance.** With a fighter of known camouflage, step toward a guard in daylight, standing
   and then prone; note the distance where detection stops being delayed. Compare with section 2.
5. **Exit places.** Wound an enemy badly and see whether he leaves by an exit; repeat on a map with none.
6. **Difficulty.** Same fight on Easy and Hard: grenades before an assault, pairs covering each other, friends
   joining on first contact.
7. **Indoor garrison.** Start a fight far from a building full of soldiers; they should not come out to search.
8. **Defend behaviour.** Shoot near guards at a `DefendPlace`: do they stay or go hunting?
9. **Healing.** Wound an enemy carrying a medikit, hide, and watch.

## 14. Ideas for making it better

| Idea | Difficulty |
|---|---|
| Try a lower `FastAICoeff` | easy |
| Give elite units higher EyeSight and Stealth, grenades, optics and suppressors | easy |
| Make walking audible at a few metres (needs the 0.1 m rule patched; the data file alone cannot) | moderate |
| Give each map good patrol paths (the kit already writes exit places and turn points) | easy to moderate |
| Scripted reinforcements on alarm, using Lua patrols or quest events | moderate |
| Stronger raids and smarter attack timing in the quest script | moderate |
| Raise or vary the retreat threshold by unit type | hard |
| Use the Hearing skill in AI hearing | hard |
| Let soldiers go prone and use stealth approaches when they hear something | hard |
| Healing, morale, real flanking | very hard |

## Still unknown

- How a fighter gets defend or sniper behaviour, if at all.
- The full scoring of attack points and what each attack style does step by step.
- Whether the retail build matches the debug build used here.
- The engine's patrol and auto-battle rules on the world map.
- What `DetectFoldedFix` and `AIEventExtension` change in detail.
