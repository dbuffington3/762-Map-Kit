# Lighting a new level

Worked out from the game's code and checked against the shipped Forest Camp files.

## How the game lights a level

Ground and buildings carry a second texture coordinate into 512 x 512 light-map pages. For each page and each of
16 times of day the level holds a sun map and a moon map; the game multiplies in its own sun, moon and ambient
colours for that time (`ini/environment/lmsettings.ini`). Lamps have a map per lamp per page.

## What the compiler needs

A text file `LMInfo` in the source folder, one block per mesh:

    Object "mat_<record name, with . and space as _>" Frame 0 map <page>
    tri x y z u v   x y z u v   x y z u v

Meshes listed there come out with position, texture coordinate and light-map coordinate, as shipped meshes do.
`kit/lightmap.py` writes it.

## The files to put in the level archive

`"sun%2d-%2d.blend"` and `"moon%2d-%2d.blend"` (time, page): one entry for each of the 512 x 512 pixels, row by row.
A sun file starts with the bytes `FF 7C FF 7C`. **A moon file has no header**: the game reads it from the first
byte, and a header there crashes the game on arriving at night.

- sun: `n`, then `n` x `[strength u8, shade flag u8, casters u8, casters x 8 bytes]`
- moon: the same without the shade flag

`n` = 0 means ambient light only. The casters let the game lighten a shadow when what casts it is destroyed; the
kit writes none, so a destroyed object leaves its shadow behind.

`"l%3d-%2d.blend"` (lamp number + 2, page): a list of lit pixels, `u16 x, u16 y, u8 strength, u8 casters`.
NOT verified against a shipped lamp map; `LMPInfo` (lamp light on characters) is left empty.

## Sun direction

Towards the sun, per time sample, fitted to the shipped Forest Camp ground maps (sample 5 is raised slightly so
it is not exactly level). Samples outside 5 to 12 have no sun. See `SUN` in `kit/bake.py`.

## Limits

- Moon shadows are the same all night, and lamps do not change with the hour.
- Foliage is drawn at full brightness and casts no shadow.
- Seen in the game by day and by night (lamps light the ground at night). A full day/night cycle has not been
  watched.

## Ground blending

Each ground mesh has a `ground\<MESH NAME>.GROUND` file in the archive naming three layer textures and a blend
map (`Data\Media\<map>\ground_blend.tga` here). The game's pixel shader does
`colour = lerp(Layer0, Layer1, blend.red)`, then `lerp(colour, Layer2, blend.alpha)`, times the light map.
The mesh's first texture coordinate indexes the blend map; `Tiling` repeats each layer across it.

## Lamps and the time of day

The game computes a "torches needed" flag from the sun but nothing reads it: lamp maps are added at every hour.
