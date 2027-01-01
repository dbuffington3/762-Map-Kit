# Things you can do on a loaded map

What a script can do while a squad is on a map, every way we know to do it, and what is known to go wrong.  Read it
before designing a scene.  [examples/sandbox](../examples/sandbox) is the map these were tried on; add a test there
for anything new and record the result here.

Marks:

- **[game]** tried by us, in the running game.
- **[shipped]** the game's own quests or Lua do it; not tried by us.
- **[name]** only the function's name is known.

In the quest script lines, `who` is a character or squad object and `Object[601:Player]` is your own soldier.
`PLAYER`, `s.` and `popup` are the helpers of [kit/storylib.py](../kit/storylib.py).

For the full lists, see [reference/](reference/): every [quest built-in](reference/QUEST-BUILTINS.md), every
[Lua function in the exe](reference/LUA-BUILTINS.md), the [game's own Lua helpers](reference/LUA-GAME-HELPERS.md) and the
[quest object methods](reference/QUEST-METHODS.md).  This page is about the ones we have used and what goes wrong.

## Which layer does what

| Layer | Decides | Changes during play? |
|---|---|---|
| Blender | shapes of buildings and props | no, used before building |
| Map files (the sector) | walls, doors, lights, walking routes, named places, which objects open as containers | no, build again |
| Quest script | who is where, sides, conversations, story, explosions, deaths | yes |
| Lua | items, right-click actions, placed objects, sound, vehicles, shops | yes |
| World map | travel squares and the map each one loads | Lua can add and hide icons **[shipped]** |

## Who is who

`Object[601:Player]` **is** the main character.  `Object[601:Player].MyTeam` holds the others.  So a companion can be
taken out of the squad and put back; the main character cannot be removed that way, but can be walked by the script.

## People

| Thing | Quest script | Lua |
|---|---|---|
| Say a line | `say(...)` in a conversation **[game]**, `DisplayPhrase(name, text)` **[shipped]** | `monster:Say(text)` on the squad **[shipped]**; on an NPC `GetMonsterByID(id):Say(text)` **[game]** |
| Walk to a named place | `who.GoToPlace("place")` for a character, `group.GotoPlace("place")` or `s.walk(group, place)` for a squad **[game]** | `UserFuncs.GoToPlace(id, 'place')` **[game]** |
| Walk the main character | `GoToPlace(Object[601:Player].LocalID, "place")` **[game]** | the same call, untried |
| Put someone on a place at once | `SetToPlace(who.ININame, "place")` **[game]** | none found |
| Leave the map | `who.ExitFromSector()` **[shipped]** | none found |
| Bring onto the map | `MySector`, `LocationInSector`, `LoadMe()` (`s.place_now`) **[game]** | `CreatePlayerPatrol`, `LoadGlobalMonster` **[name]** |
| Kill | `who.KillMe()`, `ForceKillByID(id)` **[game]** | none found |
| Make hostile, friendly, neutral | `BecomeEnemy`, `BecomeFriend`, `BecomeNeutral` (`attack()` in quest.py) **[game]** | `ClearLocalAttitudes`, `RebuildSides` **[name]** |
| Make someone shoot | no direct order; give them an enemy, see "Shooting" **[game]** | none found |
| Change model | `ChangeModel(ININame, model)` **[shipped]** | none found |
| Gear | `AddItem`, `DelItem` **[game]** | `AddItem`, `DeleteItem`, `HasItem`, `GetHands`, `DropStuff` **[shipped]** |
| Money | `AddMoney`, `DecMoney`, `GetMoney` **[game]** | `Engine.AddMoney`, `Engine.DecMoney` **[shipped]** |
| Skills | | `GetSkill`, `SetSkill`, `UpdateSkill` **[shipped]** |

Walking goes to **named places** only (`game.places` in the layout), so give a route its points when you lay out the
map.  A script can ask `GetCurrentPlace(ININame)`, `DestinationPlace(ININame)` and `HasActiveActions(ININame)` to
see whether someone has arrived **[shipped]**.

## The squad, and turning a companion into an NPC and back

| Thing | Quest script | Lua |
|---|---|---|
| Hire onto the map | `who.MakeContract(days)` (`s.hire`) **[game]** | none found |
| Take a companion out, leaving them on the map | `Object[601:Player].DelFromTeam(who)` **[game]** | none found: ask the script |
| Put them back | `Object[601:Player].AddToTeam(who)` **[game]** | none found: ask the script |
| List or count the squad | `MyTeam.size()`, `MyTeam.get(k)` **[shipped]** | `GetPlayerSquadMembers()` **[game]** |

While out of the squad the companion is an ordinary NPC: walk them, talk to them, then add them back, without leaving
the map.  `who.DelFromTeam()` on the companion (the hired-mercenary version) also ends the contract and moves them
off the map, so use the player's version.

## Explosions

`MakeExplosion("place", "TNT")`, or with a grenade's item name such as `"Offensive Hand Grenade RGD-5"` **[game]**.
Lua has `MineExplode(object)` and `UserFuncs.DropArmedGrenade` **[shipped]**.

One run each, people standing in the open **[game]**:

| Charge | Result |
|---|---|
| one TNT | nobody killed; several people seemed to be unconscious |
| one RGD-5 grenade | everyone close to it killed |
| either, squad behind a 2.8 high concrete wall (`prison_wall`) | squad unhurt |

For a scene where someone must die, use `KillMe()`.

## Placing and destroying objects

- Place: `DoLua("AddSmallCover([[file.obj]],x,y,z)")` from a script **[game]**, or in Lua
  `AddSmallCover(file, transform)` with a `Matrix4x4` **[game]**.  The call returns the object's number.
- Remove one: `RemoveSmallCoverByID(id)` **[shipped]**.
- `x, y, z` are world coordinates, as in the sector's `.places` file, not layout coordinates.
- Notice a destruction: event `smallcover destroy`, the file in `StringFlag[1:EventStrParm1]` **[shipped]**.

| Object | Looks like | One TNT | Five TNT |
|---|---|---|---|
| `Hardlife\Objects\i_locker.obj` | a power box | survives | survives |
| `Hardlife\Objects\fence_small.obj` | concertina wire | survives | survives |
| `Objects\car_willys.obj` | a jeep | survives | **destroyed** |

All **[game]**.  A file's name does not say what the model looks like: place it once and look.

**Two ways this crashes the game [game]:**

- An object file that is not readable text.  Some of the game's own (`Objects\box1.obj`, `box2.obj`) are encrypted.
  The `Hardlife\Objects` files and the vehicle files are text.
- A backslash path in `DoLua` (below).

## Sound

Lua's `Play3dSound` (read from `HLA.exe`; the game's own comments use the second form):

- `Play3dSound(file, x, y, z, full, silent)`: at a spot.
- `Play3dSound(file, number, full, silent)`: at a character (`who.LocalID`).

`full` and `silent` are the distances in metres at which it is at full volume and at none.  `file` is relative to
`Data` (`Sounds\Weapon\Shoot\SVD.WAV`); `Sounds\` is added if the file is not found.  Both forms work **[game]**.

- **Leave out the two distances and there is no sound.**
- **Never give exactly four arguments by mistake:** the second is then read as a character's number, so
  `(file, x, y, z)` **crashes the game** **[game]**, as would a number that belongs to nobody.
- **The camera is the listener**, not the squad **[game]**.  A sound the player must hear needs a `full` distance
  at least as large as the map's diagonal.  Use `700, 900`, which covers the kit's largest map (420 across).
- Direction: we could not hear any from a shot 200 m off at full volume **[game]**; do not rely on it.

## Shooting

A scripted shot that works **[game]**: the sound where the shooter would be, about a second later `KillMe()` on the
target, then the reactions.

```
DoLua("Play3dSound([[Sounds\\Weapon\\Shoot\\SVD.WAV]], x, y, z, 700, 900)");
s.later(1, 'TargetFalls')          # the step holds s.kill(target)
```

There is no muzzle flash, bullet or blood.

**A real shot** **[game]**: put a marksman squad and a target squad on the map, then name the target their enemy.
The marksman fires by themselves and the hit is a real one.

```
marksman.BecomeEnemy(target);
marksman.BecomeFriend(Object[601:Player]);      # without this, one run turned the marksman on the player
marksman.MySector.RebuildAttitudes();
```

- Unarmed targets start running.
- The marksman walks closer until in range, goes prone and fires.  With EyeSight 200 and a scoped .50 rifle that was
  about 100 m, which matches the sight rule for aiming, `55 + 25 x EyeSight / 100` metres ([AI.md](AI.md)).  A scope
  with a long `Distance` did not let them fire from 183 m.
- EyeSight 600 made the marksman fire from more than 150 m.  They walk until they can lie down with a clear shot.
- **Open:** whether Camouflage or a ghillie suit (`Sniper camouflage`) changes what the target does.

## Stance and shock

Lua calls, by the character's number, both **[game]**:

| Call | Effect |
|---|---|
| `MonsterSetPose(number, 0, 0)` | lie down |
| `MonsterSetPose(number, 2, 0)` | stand up |
| `MonsterGetShocked(number, 30000, 0)` | the character stays where they are, and kneels |

Call them as `pcall(UserFuncs.X or X, ...)`.  **Open:** the unit of the shock's second number.

## Sight and hearing

The game's own quests ask these **[shipped]**, each giving 1 for yes:

| Question | Quest script |
|---|---|
| Can one character see another? | `who.CanSee(other) == 1` |
| Seen or heard? | `who.CanSeeOrHear(other, 1)` |
| Has it heard someone? | `who.HearedSound(other) == 1` |
| Can it see any of the player's squad? | `who.CanSeePlayerTeam(1) == 1` |

No Lua call for this has been found to work.

## To try next

Sight and hearing in our own scenes, something happening when the squad reaches a spot, disguises, a locked exit,
taking the squad's weapons and giving them back, wounds, reinforcements, sending the squad to another map, what
survives saving and loading.
