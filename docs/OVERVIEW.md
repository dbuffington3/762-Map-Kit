# Overview (older)

A shorter description for people, kept as a record of the first map. **Its status table and commands are out of
date**: quests, characters and the town's own script now work. See [PIPELINE.md](PIPELINE.md) and [AGENTS.md](../AGENTS.md).

# Adding a new map to 7.62 Hard Life, start to finish

Written 2026-12-25 from the Shanty Town map (`mapkit_shanty`), retail `HLA.exe`.
`<game>` is the game folder, `<mapkit>` the folder holding these scripts.

## Status: what is proven and what is not

| Step | State |
|---|---|
| Compile our own geometry with the retail game's level compiler | Works |
| Own textures, walking, corner fast turns, enterable buildings | Works, confirmed in game |
| Town on the world map, travel to it, enter screen with four entry points and minimap | Works |
| Squad loads into the town and can move around it | Works, confirmed in game |
| Squad arrives at the entry point you picked | **Not verified.** First test found them scattered and walking |
| Leaving the town through an exit point | **Not tested** |
| Proper registration with the town's own script object (new game) | **Not built or tested** |
| NPCs, enemies, loot, quests, loading picture | Not done |

The quest-script step used for testing borrows the Secret Sector's script object. It proves the method;
it is not fit to release.

## The pieces of a map

A map needs five things. Missing any one of them gives a different failure.

| # | Piece | Where it goes | If it is missing |
|---|---|---|---|
| 1 | Level: `<Name>.azp`, `<Name>_geom.mesh`, `<Name>_phys.mesh` | `<game>\Data\Media.pack\` | "Sector package ... not found" |
| 2 | Textures (`.dds`) | `<game>\Data\Media\` | |
| 3 | Sector definition: `<Name>.ini` | `<game>\Data\WorldINI\Sectors\` | No square on the world map |
| 4 | Named places: `<Name>.ini.places` | same folder | Crash on arrival ("Can't find exit places") |
| 5 | A quest-script object that registers the sector and loads characters | quest module | Map loads with no squad and no HUD |

Everything except item 5 is added as loose files. No shipped archive is changed.

## What you need

- 7.62 Hard Life (the retail `HLA.exe` still contains the compiler)
- Python 3
- `mapkit` scripts, plus `azp_read.py` / `azp_write.py` and `itemkit\app\azp.py` (archive read/write)
- For step 5: [questkit](https://github.com/dbuffington3/762-Quest-Editor) and
  [Petra's E1PQuestTool](https://m-petra-fn.github.io/Petra-762-Modding-Docs/quest-decompiler/)

## Before you start

1. Back up `<game>\Saves`, `<game>\Autoexec`, `<game>\Data\HARDLIFE\Quests` and `<game>\Config.e6c`.
2. Entering a sector writes an autosave over an existing `Auto` slot. Restore your saves after testing.
3. Close the game before compiling or installing anything.

## Step 1. Design and generate the level source

The compiler reads a folder of text and binary files. `shanty.py` generates the whole folder:

```powershell
python shanty.py shanty\src shanty\textures shanty\plan.png
```

Start from an empty `src` folder. Leftover files hide generator mistakes.

| File | Content |
|---|---|
| `index.s3p` | list of render meshes and their flags |
| `*.mesh` | text DirectX `.x`, one `Mesh` each, **no `Frame`** |
| `PhysicsGeom\index.s3p` + meshes | collision and walking geometry |
| `marks.cp` | walking grid and corner points (binary) |
| `LevelBuild.cfg` | `ProcessSamples` + 16 flags |
| `Torch.ini` | lights (`ALIF 2`, `Count n`) |
| `grass`, `Spots\Spots.dir`, `VirtualTris`, `StairEdges`, `LMInfo`, `LMPInfo` | may be empty forms, but must exist |
| `Minimap.tga`, `Minimap.ini` | overhead picture and the area it covers (used by the packer) |

Text is cp1251. The world is left-handed with Y up. Full grammar: `FORMATS.md`.

### Rules that matter

- **Camera box.** `PhysicsGeom` needs one `CAMPHYS LEVELCAMPHYS NOCP` closed box, faces turned inward, around the
  level. Without it the screen goes black the first time the camera moves. It also needs a speck of geometry just
  beyond its farthest wall, or the camera cannot jump to a character or a noise ([FORMATS.md](FORMATS.md)).
- **Ground height.** Keep the ground near the height shipped maps use (about y = -8.2).
- **Walking.** Characters only walk on the `marks.cp` graph: points on open ground, linked where nothing is
  in the way. Narrow doors need their own points. Do not link across a ledge.
- **Fast turns.** Every corner of more than about 80 degrees needs a turn point: 0.14 off the face,
  0.02 short of the edge, with its two normals (away from the wall, and toward the edge).
  Doorways need two: one beside the door and one inside it. `autocorners.py` finds them from the triangles.
- **Buildings.** Parts are grouped by `comp <building> level <floor>`. Do not tag walls and floors
  `Building n INNER`, or they are drawn only while the camera or a character is inside.
- **Textures.** Uncompressed 32-bit DDS with mipmaps. Meshes name them `<name>.tga`; the text before `@`
  in a name sets the material.
- **Minimap.** 512x512 uncompressed 24-bit TGA, BGR, bottom row first, north up.
  `Minimap.ini`: `Move <centre x> <centre z>` and `Size <width> <depth>`.

## Step 2. Compile

```powershell
New-Item -ItemType Directory -Force shanty\out, shanty\pack
```

```powershell
pwsh -File compile.ps1 -Level shanty
```

This runs `HLA.exe -levelbuild <src>\ <out>\`.

- Both paths need the trailing backslash.
- `out` must already exist, or the compiler crashes.
- Errors are in `<game>\Log`. A missing file can make the parser loop and fill the log;
  the script stops the run if that happens.

## Step 3. Pack and install the level

```powershell
python -I pack_level.py shanty\out shanty\pack\mapkit_shanty "<game>\Data\Media.pack\Test_level.azp"
```

The third argument is a shipped level that lends two settings files the compiler does not write
(`DIM`, `SOUNDMUSIC`). The packer also marks see-through textures, adds the physics index, lights and
minimap, and writes the two `.mesh` files. Every archive entry must be compressed: the game reads a
stored entry as empty.

Copy the three files to `<game>\Data\Media.pack\` (used by the game) and `<game>\Media.pack\`
(used by the level viewer). Copy the textures to `<game>\Data\Media\`.

Quick look without a save (renders and moves the camera, no squad):

```powershell
pwsh -File run.ps1 -Level mapkit_shanty -Keep
```

## Step 4. Define the sector

`<game>\Data\WorldINI\Sectors\Shanty.ini` (cp1251, CRLF):

```
Sector
Name "Shanty Town"
Pack "mapkit_shanty"
Desc "A crowded shanty town on three levels. Close quarters."
Pos 429 315
Visible 1
```

`Pos` is the spot on the world map.

`Shanty.ini.places` lists one of each of these per side of the map (four sides here):

```
Place  "entry"-82 -8.2 -158
Radius  2
LookAt  -82 -8.2 -98
ExitPlace  -82 -8.2 -158
Radius  3
CarPlace  -74 -8.2 -158
Radius  3
LookAt  -66 -8.2 -158
END
```

- **The file must finish with `END` followed by two spaces.** Without it the game hangs loading the world map.
- `ExitPlace` is where the squad enters and leaves. At least one is required.
- Shipped maps with exits also have `CarPlace` entries.
- Other types the game reads: `DefendPlace`, `GuardPlace`, `SniperPlace`, `CommanderPlace`,
  `MachinegunnerPlace`, `SkirmishPlace`.

`addsector.py` writes both files.

## Step 5. Register the sector in the quest script

The engine does not place characters itself. Each sector has a script object. Its `RegisterMe` step creates
the sector and listens for "Loaded Sector <name>"; its `LoadMe` step then brings in the squad, guards,
civilians and patrols.

### What was tested (existing save)

`questfix\mapkit-shanty.e1plus` adds this to HardLife phrase 4156 (`StdSector::LoadMe`):

```
phrase_append 4156 {
    if (Object[596:SecretSector].Registered == 0) {
        Object[596:SecretSector].RegisterMe("Shanty.ini");
        Object[596:SecretSector].Show();
    };
}
```

Build and install it, together with any fixes already installed, from the questkit folder:

```powershell
python -c "import qkfix,qkinstall; r=qkfix.build_fixes(files=['fixes/blasts-only-at-base.e1plus','../mapkit/questfix/mapkit-shanty.e1plus']); print(r); qkinstall.install('HardLife', r['output'])"
```

Leave out the blast fix if you do not use it. `python qk.py install` builds **every** file in `fixes\`,
so check that folder before using it.

Then in game: enter any sector once (this registers the town), leave, travel to the new square and enter.

Limits of this method:

- It takes over the Secret Sector's script object, so the quest that opens that location will not work.
- A save made after it has run keeps the change. Do not use it on a campaign you care about.

To undo, close the game and rebuild with only your own fixes, or run `python qk.py uninstall` to remove
all of questkit's quest files.

### The proper method (planned, not built)

Give the town its own script object and register it from the module's start-up code
(`initial_append` in the `.e1plus`). That code runs only when a **new game** starts, so the map would need
a new game. Open question: whether the quest compiler can add a new object at all. That is the next thing
to prove.

Adding the sector by editing a save (`addsector.py` also does this) is **not** enough: the town appears on
the map and loads, but with no script object nobody is placed in it. If you do edit a save, note that every
sector needs a `SECTORS\<id>.SAV` entry and the archive header's entry count must be updated, or the game
silently drops the sector.

## Testing checklist

1. World map loads and shows the square.
2. Squad travels to it; the enter screen shows the minimap and the entry points.
3. The map loads with portraits and inventory visible.
4. Squad arrives where you chose.
5. Walk, climb ramps, go through doors, fast turn at corners (hold left Alt and click).
6. Leave the sector.
7. Close the game and restore your saves.

## Troubleshooting

| Symptom | Cause |
|---|---|
| Hangs loading the world map | `.places` file has no `END` |
| Square missing from the world map | no sector files, or (save editing) missing `SECTORS\<id>.SAV` |
| Crash on arrival | no `ExitPlace` |
| "failed to load minimap" | no `MINIMAP.TGA` in the level pack |
| "Sector package ... not found" | level files missing from `Data\Media.pack` |
| Black screen after moving the camera | no `LEVELCAMPHYS` box |
| Camera will not jump to a character or a noise | nothing beyond the camera box ([FORMATS.md](FORMATS.md)) |
| Nobody can walk | no `marks.cp` points at the ground's height |
| Map loads, no squad, no HUD | no script object for the sector (step 5) |
| White edges on leaves | transparency flag not set; `pack_level.py` fixes it |

## Sharing

Models and textures you generate are yours. `gamemodels.py` can copy shipped buildings and trees into a
level, but that output is game content: keep it on your own machine.

## Related

[svenvvv/io_scene_762level](https://github.com/svenvvv/io_scene_762level) is a Blender add-on that exports
level sources. It was read for reference only; it is not used or tested here.
