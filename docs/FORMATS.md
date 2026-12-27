# 7.62 Hard Life level compiler: source formats

Research log, kept as written. Where it disagrees with [AGENTS.md](../AGENTS.md), AGENTS.md is current.

Worked out 2026-12-24 from the developer build's symbols and confirmed by compiling a one-floor level
with the retail `HLA.exe`. Items marked *untested* come from reading the code only.

## Running it

```
HLA.exe -levelbuild <source dir>\ <output dir>\
```

- **Both paths need the trailing backslash.** Some names are appended with no separator.
- Run from the game folder. No spaces in the paths (untested with quoting).
- Problems are reported with file and line in `Log\<date>.log`. A missing file can make a parser loop
  and fill the log; `compile.ps1` stops the run if that happens.
- A crash writes a `.dmp` into `Log\`; `dumpstack.py` names the faulting function.

## Text rules

Whitespace separates tokens. `//` and `/* */` are comments. `=` counts as whitespace in `index.s3p`.
Strings are in double quotes. Encoding cp1251. World is left-handed, Y up.

## Source folder

| File | Needed | Content |
|---|---|---|
| `index.s3p` | yes | render meshes, see below |
| `<name>.mesh` | yes | text DirectX `.x`, one top-level `Mesh`, **no `Frame`** |
| `PhysicsGeom\index.s3p` + meshes | yes | collision and walking geometry, same grammar |
| `LevelBuild.cfg` | yes | `ProcessSamples` followed by 16 flags (0/1) |
| `Torch.ini` | yes | `ALIF 2`, `Count n`, then lights |
| `grass` | yes | `Grass` … `EndGrass` |
| `Spots\Spots.dir` | yes | ground decals, ends with `END` |
| `VirtualTris` | yes | ends with `END` |
| `StairEdges` | optional | stair links, ends with `END` |
| `LMInfo` | yes (may be blank) | light-map remapping per object |
| `LMPInfo` | yes (may be empty) | binary light-map data |
| `marks.cp` | yes | binary cover/control points, see below |

`INI\PhysMaterials` is read from the game's own data; textures are looked up by file name there too.

## index.s3p

```
Version 3
<number of records>
<record>
...
```

A record, in this order (all keywords optional):

```
[comp <building> level <floor>] [Building <id> [INNER] [PORTAL]]
[SHARED] [DOOR] [WINDOW] [SELF_ILLUMINATION] [SWITCH x y z]...
[GROUND] [CAMPHYS] [LEVELCAMPHYS] [PASSABLE] [NOPHYS] [VIRTUAL] [NOCP] [ALWAYS_VISIBLE]
[TREE|GRASS] [ONEBIT] [VBACK] [FAR_VBACK] [LOD <distance>] [THROW "name"]
[DO <action> ...] [DESTRUCTIBLE <name> Transforms <n> <n 4x4 matrices>]
[HasAnimation | AnimatedMesh <n>]
<mesh file> [<mesh file> ...]                 1, 2 (HasAnimation) or n files
[Transparent <n> { "texture" GRADIENT | OP <x> | "texture" "opacity" }]
[ForceTransparent] [AlwaysLast] [Ladder | Stair | VerticalStair]
"EO<number><name>" coord=<x> <y> <z>
[ZBias <n>]
```

`GroupStart` / `GroupEnd` nest records (buildings and their floors). The number after `EO` is the
object's id. Shipped levels keep their compiled `index.s3p` in nearly this same grammar, so any
`Data\Media.pack\*.azp` is a source of real examples.

Example: `m0.mesh "EO0Floor" coord=0.0 0.0 0.0`

## Torch.ini

```
ALIF 2
Count 1
Omni <x> <y> <z>  Range 14.0  Color 65021 65535 29812  Intensity 1.5
```

Also read: `Spot`, `Direct`, `Torch`, `Direction`, `Phi`, `Theta`, `Group`, `AlwaysOn` (*untested*).

## marks.cp (little-endian)

```
float -1.0
int   pointCount
pointCount times:
    float pos[3], a[3], b[3]
    float f
    int   link            -1 = none, otherwise: int length, then <length> bytes follow
    byte  flags[4]
int   linkGroupCount      a wrong value here crashes the compiler
...link groups (layout in SLevelBuild::Compress, untested)
```

In shipped levels a link is not only to a neighbour: a typical point has 24 to 33 links, typically 10 to 22 m long,
the longest over 200 m (Sagrada, Santa_Mariya).  E5's grids look the same (Horta: 32 links, 13 m).  That these are
clear straight walks is inferred from the lengths.

## How big can a level be?

Read from the code of the debug build (2026-12-27), not tested at the extremes:

- `WorldGeometryData::CalculateWorldSize` takes the farthest vertex from zero as the half-size.  No cap.
- `PhysControllerData::BuildCollMatrices` makes a fixed 64 x 64 grid over it, and `World::AddToCPHash` sorts
  walking points into a 64 x 64 grid.  Cells grow with the map (312 m half-size: 9.75 m cells), so a bigger,
  equally dense map puts more into each cell.
- A half-size of 312 m has been seen running (a kit map's camera box).

So no 600 m limit was found in these parts.  The renderer, the level compiler and line of sight were not read.

## Output

Written to the output folder: `MeshBase.dat`, `PhysicsGeom\MeshBase.dat`, `Index.s3p`, `CollideTri`,
`MARKS.CP`, `VertexPool`, `VertexLight`, `TransparencyInfo`, `PhysMaterialsIDs`, `grass`,
`LMPInfo`, `CompressLog`.

A shipped level is `<Name>.azp` + `<Name>_geom.mesh` (= `MeshBase.dat`) + `<Name>_phys.mesh`
(= `PhysicsGeom\MeshBase.dat`). Its archive also holds files the compiler did **not** produce here:
`PHYSICSGEOM\INDEX.S3P`, `TORCH.INI`, `SPOTS\*`, `DIM`, `MINIMAP.TGA`, `SOUNDMUSIC`,
`PARTEFFECTS`, `SMINFO.0`, `*.GROUND`, `*.WAT`, `*.BLEND`.

## The .places file and patrol routes (2026-12-25)

Loose `Data\WorldINI\Sectors\<sector>.ini.places` text, ending in `END  `. Blocks: `ExitPlace`, `DefendPlace`,
`GuardPlace`, `SniperPlace`, `CommanderPlace`, `MachinegunnerPlace`, `CarPlace`, `SkirmishPlace`,
`Place "name"`, each `x y z` with optional `Radius` and `LookAt x y z`; `//` comments may follow a number
directly. And:

    PatrolPath
    Name  "way-1"
    NodeCount  3
    x y z          (one line per point)

A fighter whose place is a route's name is added to that route and walks it (`PlacerData::PlaceMonster`;
seen in game). `kit/places.py` reads all 70 shipped files and writes untouched blocks back byte for byte.

## Not yet known

- Whether the game loads the compiled test level (not packed or tried).
- Which of the extra archive files the game requires, and how a new sector is added to the world map.
- Control points: what fills the four flag bytes and the link groups, which drive AI cover and movement.
- `VirtualTris`, `Spots`, `grass` and `LMPInfo` entries beyond the empty forms.

## Loading a compiled level (tested 2026-12-24, retail HLA.exe)

`python pack_level.py testlevel\out <dest>\mapkit_floor <game>\Data\Media.pack\Test_level.azp`, then
`run.ps1 -Level mapkit_floor`.

- The compiled floor loads: "Loading world", then "Entering main program loop". Only error:
  `Sector.cpp(1184) failed to load minimap` (no MINIMAP.TGA packed).
- `-levelview` needs the three files in BOTH `<game>\Media.pack\` (archive lookup) and
  `<game>\Data\Media.pack\` (the sector loader; "Sector package ... not found" without it).
  Delete both afterwards.
- The game inflates every .azp entry, including those where stored == size. An entry stored raw
  reads as empty ("Error parsing index.s3p: '' found, int expected").
- `PHYSICSGEOM\INDEX.S3P` is read first by the level loader; the source text file works there.
- DIM and SOUNDMUSIC were copied from Test_level; whether they are required was not tested.
- NOT verified: that anything renders. The level viewer's window is black for the shipped
  Test_level as well (its F8 screenshot too), so the viewer cannot tell us. Only Test_level got
  input and a screenshot; mapkit_floor showed a brief loading screen, then black.

## In a normal game (2026-12-24)

Add `SectorToLoad mapkit_floor` to `<game>\Autoexec`, then load a save and enter a sector: that sector loads our geometry, original level files untouched. A 512x512 floor centred on the origin renders, with the squad standing on it. It is very dark to black (probably no baked light; not confirmed). Walking and pathfinding not verified. Do not save while redirected.

### Why nobody could walk on the first floor (2026-12-24)

- Forest Camp's control points (compiled MARKS.CP, 1322 found by their unit normals) have
  y -10.0..0.6, median -8.2, and x/z within about +-90. The test floor was at y=0, so the squad
  was very likely underneath it (inferred; squad positions were not read).
- Local movement (`ZMonster::CreatePathTo`) uses the control-point graph in MARKS.CP for longer
  moves and a direct check for short ones. The floor had one unlinked point.
- Compiled point (ControlPoint::Load): vec3 pos, vec3 n1, vec3 n2, bool safe, bool physSafe,
  short buildingId, linked list ending "EndCPList", parent (recursive).
- Next test: floor at y=-8.2 with Forest Camp's own MARKS.CP (local only, never in a repo);
  then generate our own linked grid.

### Walking works (2026-12-24)

A generated 512x512 floor at y=-8.2 with our own control-point grid (61x61, 4 units apart, 8
links each; `make_test_level.py <src> <texture> 512 -8.2`) was entered in a normal game. A walk
order showed a timer and a footstep path, and the merc walked there.

Source `marks.cp`: float -1, int count; per point vec3 pos, vec3 n1, vec3 n2, float building,
int name (-1 = none), 4 cover-flag bytes; int groups; per group int point, int neighbours, then
per neighbour int point, byte named, int blockers (pairs of ints), int visibility records
(3 floats each), byte flag. Verified by reading the compiled file back with `cpfile.py`.

Still wrong: the floor is textured until the camera moves, then draws black. Adding
`SELF_ILLUMINATION` to the record made the first view bright but did not stop it; adding
Test_level's SMINFO.0 and *.BLEND files made no difference. Suspect, unconfirmed: light maps
rebuilt on view change (`LightMapManagerData::RebuildLightMap`).
The black screen is not fixed; walking was tested without moving the camera.

## Black screen after the first camera move: fixed (2026-12-24)

Cause: no `LEVELCAMPHYS` mesh. The camera is clamped to `PhysControllerData::LevelCamPhys_Min/Max`
(`CheckCamPos`); in a level without that mesh the first move put it near (-1e6, -1e6, -1e6), so
all 1,024 visibility cells tested outside the view. This replaces the earlier guesses about
lighting, light maps and culling of large meshes.

Fix, in `PhysicsGeom\index.s3p` only: `CAMPHYS LEVELCAMPHYS NOCP m<n>.mesh "EO<n>CamBox" coord=0.0 0.0 0.0`,
a closed box with inward faces around the whole level (`camera_box` in `make_test_level.py`).
`PointInLevelBoundaries` casts six rays and needs each one to hit it. 43 of 49 shipped levels
scanned use the flag.

Tested in game: move, rotate, tilt, raise, walk order. Black past the floor's edge is just the
void beyond the map. No "building" mesh is needed for the floor to draw.

## Camera jumps do nothing: fixed (2026-12-26)

Symptom: double-clicking a portrait, or clicking the "heard a noise" icon, leaves the camera where it is.

`ZMonster::CAM_LookAtMe` tries camera spots; `TryLookPosition` accepts one only if `PointInLevelBoundaries`
hits level-camera geometry with all six rays. Traced in the running game: one of the four level rays always
missed. `PhysControllerData::RayTestCollisionWithCheck` clips every ray to a square of 99% of the collision
grid's half-size (seen: half-size 312.0, clip 308.88, cell 9.75 = 312 / 32), and the half-size follows the
farthest vertex from the world's zero. With the box wall as that vertex, the wall lies outside the clip.
(That the half-size is the farthest vertex is inferred from two builds, not read from the code.)

Fix: a tiny `NOCP` triangle in `PhysicsGeom` about 4% beyond the box's farthest wall. The box also carries
`CAMPHYS`, as shipped levels tag their camera geometry; on its own the tag did not cure it, and whether it is
needed has not been tested separately. Confirmed in the game on `mk_ravine`: both jumps work.

Tools: `rtti.py` (vftable addresses in the installed exe), `peek.py <pid>` / `cam.py <pid>` (read the
live visibility grid and camera). The Ghidra project `hla_named` does NOT have the same code
addresses as the installed `HLA.exe`: find addresses in the running build before reading memory.

## Copying the game's models into a new level (2026-12-25, tested in game)

`gamemodels.py`; `make_test_level.py <src> ground_sand_j03.tga 512 -8.2 -82 -98 <...>\Media.pack\ForestCamp`.
Huts, tent camp, palms, bare trees, rocks and logs render, and a merc walked to a hut. The output is
game content: local only, never in a repo.

- The k-th mesh file named in `INDEX.S3P` is the k-th `AMF 3` mesh of `_geom.mesh`; the same holds for
  `PHYSICSGEOM\INDEX.S3P` and `_phys.mesh`. Records sharing an `EO<number>` are one object.
- Vertex declaration: position first; texture coordinate is usage 5 index 0. No normals stored.
- `comp <building> level <floor>` records go in nested `GroupStart`/`GroupEnd` blocks.
- Doors, breakables and scripted records are left out.
- A `SELF_ILLUMINATION` mesh is never marked transparent by the compiler (white edges on leaves);
  `pack_level.py` sets the flag in `TransparencyInfo`.
- Tree leaves (user confirmed they render, 2026-12-25): the compiler merges every `TREE` mesh of a map
  cell into a `TREE LeavesMesh<n>` record (`ConvertLeavesGeometryToStaticGeometry`). A batch is plain
  triangles, one material per face subset (the material count is the header's first number, not the
  later `nm`). Each leaf cluster is given to the trunk it touches and written back as a
  `SELF_ILLUMINATION TREE` mesh in `index.s3p` only.
- Not tried: going inside a hut, cover, line of sight.

## Objects on the test map (2026-12-24, tested in game)

`make_test_level.py <src> ground_sand_j03.tga 512 -8.2 -82 -98` adds an open brick shed, crates,
barrels, a concrete wall and a container around that point (in view when the sector opens).
Each is its own mesh, listed like a floor tile, in both index files. `marks.cp` (2-unit grid)
leaves out points inside an object and links crossing one; a merc walked through the shed's
doorway to a spot inside. Not tried: cover flags, line of sight and shooting against the objects.
Always build from an empty source folder: stale files once hid that the generator had lost the
lines writing `marks.cp` and the config files.

## Buildings you can enter, and corners (2026-12-25)

Santa Maria's hotel (object 1200) was copied onto the test floor: it loads, a fighter gets upstairs, and the roof
hides to show the rooms. What that needed:

- Keep `Building n INNER` on the copied index lines. The same number n goes in the 4 bytes after the two
  normals of every indoor walking point (0 outdoors).
- Copy the shipped walking points around the object, with their normals (which walls they stand against),
  flags and links (`gamemodels.graft`), and stitch their edge to the generated grid. Stairs need nothing else.
- Shipped `MARKS.CP` links have no "named" byte (ours, from the current compiler, do):
  u16 neighbour, u8 door count, 2 x u16 per door, u16 visibility count, 5 bytes each, u8 flag.
- Doors and destructible furniture are still left out.

Confirmed in game by the user: quick turns at corners work with the copied points.

Usage: `make_test_level.py <src> <floor tga> 512 -8.2 -82 -98 <ForestCamp> <Santa_Mariya>`

## The level viewer works (2026-12-25)

`pwsh -File run.ps1 -Level mapkit_floor -Keep` (`HLA.exe -levelview mapkit_floor`) now renders the test map and the
camera moves. The black screen noted on 2026-12-24 is gone, so it was evidently the missing `LEVELCAMPHYS` box.
No save or Autoexec change is needed; the main loop starts about 1 s after launch. No squad was seen in it, so
walking and corners still need the normal-game route. `-test` and `-editor` have not been tried.

## `-test` is a dead end (tried 2026-12-25)

It loads `Media.pack\Test_level.azp.azp` (doubled extension, so it crashes unless such files exist), needs
`actors/test_cam.x` (shipped), and then exits: `WinMain` only calls `ZApp::Run` for game, editor and level-view
modes. `-editor` opens the inventory editor screen (from the code; not run), not a map editor.

## An original building with new textures works (2026-12-25)

`outpost.py` builds a two-room house from scratch (geometry, five textures, walking and corner points).
Seen in the viewer and in a normal game: a merc walked in, the roof hid and both rooms showed. Quick turns on
its new corner points are not yet tried.

- New textures: uncompressed 32-bit DDS with mipmaps in `<game>\Data\Media\` (new folder, loose files). Meshes
  name them `<name>.tga`; the compiled level stores `MEDIA\<NAME>.DDS`. The part before `@` is the material.
- Corner points, measured on shipped Santa Maria buildings: n1 = away from the wall, n2 = along the wall toward
  the edge one leans out from; the point is about 0.1 short of that edge; flags 01010101 (01000100 in the open).

## Corners and interiors, confirmed by the user (2026-12-25)

- Turn position at doorways is right with points 0.14 off the face, 0.02 short of the edge. `corners.py
  testlevel/src/marks.cp` checks that every corner face of our building has a linked point; corners need a
  little room (a jamb 5 cm from a wall, or a crate 25 cm from one, got no usable point).
- "Building n INNER" parts are drawn only with the camera or a merc inside. Leave the shell untagged; copied
  buildings are untagged too (`gamemodels.draw_always`), keeping one small part tagged.
- Clicking through a roof does nothing unless there is a walk path to it: normal game behaviour. Del/Insert
  slice floors of multi-storey buildings only.

2026-12-25: the user rates the generated building's corners "absolutely perfect". `autocorners.py` adds turn
points to copied buildings from their triangles (used on the hotel: 75 added, about 7 indoor corners still
without a walking point in reach). Not yet tried in game.
