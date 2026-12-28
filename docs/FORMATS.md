# 7.62 Hard Life level formats

The files the game's level compiler reads and writes, and the files that put a level in the game. The kit writes
all of them ([KIT.md](KIT.md)); this is the reference for changing it. Rules and order of work are in
[AGENTS.md](../AGENTS.md).

Worked out from a developer build's symbols and from shipped levels, and confirmed with the retail `HLA.exe` where
the kit uses them. **(untested)** marks what comes from reading code only.

## Running the compiler

```
HLA.exe -levelbuild <source dir>\ <output dir>\
```

- **Both paths need the trailing backslash.** Some names are appended with no separator.
- Run it from the game folder, with no spaces in the paths. The output folder must exist.
- Problems are reported with file and line in `Log\`. A missing file can make a parser loop and fill the log.
  A crash writes a `.dmp` into `Log\`.

`scripts\compile_level.ps1` does all of this and stops a runaway.

## Text rules

Whitespace separates tokens. `//` and `/* */` are comments. `=` counts as whitespace in `index.s3p`.
Strings are in double quotes. Encoding cp1251, CRLF. The world is left-handed, **Y up**.

## Source folder

| File | Needed | Content |
|---|---|---|
| `index.s3p` | yes | render meshes, see below |
| `<name>.mesh` | yes | text DirectX `.x`, one top-level `Mesh`, **no `Frame`** |
| `PhysicsGeom\index.s3p` + meshes | yes | collision geometry, same grammar |
| `LevelBuild.cfg` | yes | `ProcessSamples` followed by 16 flags (0/1) |
| `Torch.ini` | yes | `ALIF 2`, `Count n`, then lights |
| `grass` | yes | `Grass` ... `EndGrass` |
| `Spots\Spots.dir` | yes | ground decals, ends with `END` |
| `VirtualTris` | yes | ends with `END` |
| `StairEdges` | optional | stair links, ends with `END` |
| `LMInfo` | yes, may be blank | which light-map page and place each triangle gets ([LIGHTING.md](LIGHTING.md)) |
| `LMPInfo` | yes, may be empty | binary light-map data |
| `marks.cp` | yes | binary walking and cover points |

`INI\PhysMaterials` is read from the game's own data; textures are looked up by file name in the game's data too.
Non-empty forms of `VirtualTris`, `Spots`, `grass`, `StairEdges` and `LMPInfo` are not documented here.

Always build from an empty source folder: stale files hide a generator that has stopped writing one.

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

Example: `m0.mesh "EO0Floor" coord=0.0 0.0 0.0`

`GroupStart` / `GroupEnd` nest buildings and their floors. The number after `EO` is the object's id; records that
share it are one object. Shipped levels keep their compiled `index.s3p` in nearly this grammar, so any
`Data\Media.pack\*.azp` is a source of real examples.

Forms the kit writes for things that do something (the same in both index files):

| Thing | Record |
|---|---|
| Door | `SHARED DOOR AnimatedMesh 2`, two mesh files: shut and open |
| Breakable window | `SHARED WINDOW`, `Transparent 1 "<tex>.tga"` followed by `OP 178` in the render index and `""` in the physics one |
| Container | `DO OPEN <box file> <number>` on the solid copy |
| See-through surface | `Transparent 1 "<tex>.tga" "<tex>.tga"` |

`SHARED` pairs the drawn and solid copies of a record.

## Buildings

- `Building n INNER` parts are drawn only with the camera or a merc inside. Leave the outer shell untagged.
- Every indoor walking point carries the same number n (0 outdoors).

## Camera box

In `PhysicsGeom\index.s3p` only:

```
CAMPHYS LEVELCAMPHYS NOCP m<n>.mesh "EO<n>CamBox" coord=0.0 0.0 0.0
```

a closed box around the level with its faces turned inward. Without a `LEVELCAMPHYS` mesh the screen goes black at
the first camera move. The engine casts six rays from a camera spot and each must hit the box. Whether `CAMPHYS`
is needed as well has not been tested; shipped levels tag their camera geometry with it.

**The grid speck (required with the box).** The game sizes its collision grid from the farthest vertex from the
world's zero (x or z; inferred from two builds) and clips every ray to 99% of that. If the box wall is that
farthest vertex, no ray can reach it, every camera spot counts as outside the level, and jumping to a character or
a noise does nothing. Add one tiny `NOCP` triangle in `PhysicsGeom` about 4% beyond the box's farthest wall
(`grid_marker` in `kit/build.py`).

## Torch.ini

```
ALIF 2
Count 1
Omni <x> <y> <z>  Range 14.0  Color 65021 65535 29812  Intensity 1.5
```

The compiler also reads `Spot`, `Direct`, `Torch`, `Direction`, `Phi`, `Theta`, `Group`, `AlwaysOn`
**(untested)**.

## Textures

Uncompressed 32-bit DDS with mipmaps. A mesh names `<name>.tga`; the compiled level stores `MEDIA\<NAME>.DDS`.
The part of the name before `@` selects the physical material.

**Ground blending:** `<RECORD NAME>.GROUND`, packed into the level, names a blend picture and the layer textures:

```
Version  1

KMap  "<level>\ground_blend.tga"
Layer1  "<texture>.tga"
Tiling  <n>
...
```

## Minimap

`Minimap.tga`: 512x512, uncompressed 24-bit TGA, BGR, bottom row first, north up, x to the right.
`Minimap.ini`: `Move <centre x> <centre z>` then `Size <width> <depth>`. Without it the game assumes 300x300 at
the origin.

## marks.cp (source, little-endian)

```
float -1.0
int   pointCount
per point:
    float pos[3], normalA[3], normalB[3]
    int   building            0 outdoors, else the Building number
    int   name                -1 = none; otherwise a length followed by that many bytes
    byte  flags[4]
int   groupCount              a wrong value crashes the compiler
per group:
    int point, int neighbourCount
    per neighbour:
        int point, byte named,
        int blockerCount, pairs of ints        (the doors a link passes through)
        int visibilityCount, 3 floats each
        byte flag
```

Flags: `01 00 01 00` plain walking point in the open; `01 01 01 01` cover / turn point against a wall.

For a turn point, `normalA` points away from the wall and `normalB` along the wall towards the edge one leans out
from. The point sits 0.14 off the face and 0.02 short of the edge. Every corner over about 80 degrees needs one,
doorways two, and each must be linked. Corners need a little room: a jamb 5 cm from a wall, or a crate 25 cm from
one, leaves no usable point.

Characters walk only along links; long moves use this graph (short ones are checked directly). A door opens only
for a link that lists it. Walking points must lie at the ground's height.

## The compiled output

`MeshBase.dat`, `PhysicsGeom\MeshBase.dat`, `Index.s3p`, `CollideTri`, `MARKS.CP`, `VertexPool`, `VertexLight`,
`TransparencyInfo`, `PhysMaterialsIDs`, `grass`, `LMPInfo`, `CompressLog`.

A level in the game is `<Name>.azp` + `<Name>_geom.mesh` (= `MeshBase.dat`) + `<Name>_phys.mesh`
(= `PhysicsGeom\MeshBase.dat`). The archive also needs files the compiler does not write:
`PHYSICSGEOM\INDEX.S3P` (read first by the level loader; the source text works), `TORCH.INI`, `SPOTS\*`, `DIM`,
`SOUNDMUSIC`, `MINIMAP.TGA`, `MINIMAP.INI`, `*.GROUND` and the light maps `*.BLEND`
([LIGHTING.md](LIGHTING.md)). `scripts\pack_level.py` adds them. Whether `DIM` and `SOUNDMUSIC` are required is
not tested.

A `SELF_ILLUMINATION` mesh is never marked transparent by the compiler (white edges on leaves);
`pack_level.py` sets the flag in `TransparencyInfo`.

### Compiled MARKS.CP

Per point: `pos, n1, n2`, bool safe, bool physSafe, short building, a linked list ending `EndCPList`, and a parent.
Links are grouped by point. In shipped levels a link is: u16 neighbour, u8 door count, 2 x u16 per door, u16
visibility count, 5 bytes each, u8 flag. Output of the retail compiler from the source above has one extra byte
("named") after the neighbour. `scripts\cpfile.py` reads that form.

In shipped levels a link is not only to a near neighbour: a typical point has 24 to 33 links, typically 10 to 22 m
long, the longest over 200 m. That these are clear straight walks is inferred from the lengths.

## Reading a shipped level

- The k-th mesh file named in `INDEX.S3P` is the k-th `AMF 3` mesh of `_geom.mesh`; the same holds for
  `PHYSICSGEOM\INDEX.S3P` and `_phys.mesh`.
- Vertex declaration: position first; texture coordinate is usage 5 index 0. No normals stored.
- The compiler merges every `TREE` mesh of a map cell into a `TREE LeavesMesh<n>` record. A batch is plain
  triangles, one material per face subset (the material count is the header's first number).

`scripts\gamemodels.py` reads these. What it copies is game content: local use only, never in a repository.

## The .places file

Loose `Data\WorldINI\Sectors\<sector>.ini.places` text, ending in `END` and two spaces (without it the game loops
forever loading the world map). Blocks: `ExitPlace` (at least one), `DefendPlace`, `GuardPlace`, `SniperPlace`,
`CommanderPlace`, `MachinegunnerPlace`, `CarPlace`, `SkirmishPlace`, `Place "name"`, each `x y z` with optional
`Radius` and `LookAt x y z`; `//` comments may follow a number directly. And:

```
PatrolPath
Name  "way-1"
NodeCount  3
x y z          (one line per point)
```

A fighter whose place is a route's name is added to that route and walks it. `kit/places.py` reads and writes this
file and keeps untouched blocks byte for byte. The sector `.ini` is described in
[AGENTS.md](../AGENTS.md#8-the-sector-files).

## The .azp archive

`'AZP' u8 version(1) | u32 data_start | u32 6 | u32 count | encrypted directory | data`.
Entry: `u32 name_len | name | u32 offset | u32 stored | u32 size`. See `scripts\azp.py`.

The game inflates every entry, so write every entry compressed, even when that makes it longer. An entry stored
raw reads as empty. In shipped archives the compressed length can equal the original length, so
`stored == size` does not prove an entry is raw.

## How big can a level be?

- **At most 65535 walking points**: the compiled level numbers them in 16 bits, and past that links wrap round.
  `kit/build.py` refuses. Use `"sparse": true` for a town.
- From reading a debug build's code, not tested at the extremes: the world's half-size is the farthest vertex
  from zero, with no cap; the collision grid and the walking-point grid are a fixed 64 x 64 over it, so cells grow
  with the map (312 m half-size: 9.75 m cells). A half-size of 312 m has been seen running. The renderer, the
  compiler and line of sight were not read for limits.

## Looking at a level alone

`HLA.exe -levelview <name>` needs the three level files in **both** `<game>\Media.pack\` (archive lookup) and
`<game>\Data\Media.pack\` (the sector loader); `kit\make_map.py --view` copies them. No squad appears, so walking
and corners need a normal game.

`-test` is not a usable test mode (it looks for `Test_level.azp.azp` and then exits), and `-editor` is the
inventory editor (from the code; not run), not a map editor.
