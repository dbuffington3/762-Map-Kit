# Lighting a new level

How the game's light maps work and what the kit writes. The file formats were worked out from the game's code and
the shipped Forest Camp files.

## How the game lights a level

Ground and buildings carry a second texture coordinate into 512 x 512 light-map pages. For each page and each of
16 times of day the level holds a sun map and a moon map; the game multiplies in its own sun, moon and ambient
colours for that time (`ini/environment/lmsettings.ini`). Lamps have a map per lamp per page.

## What the compiler needs

A text file `LMInfo` in the source folder, one block per mesh:

    Object "mat_<record name, with . as _>" Frame 0 map <page>
    tri x y z u v   x y z u v   x y z u v

Meshes listed there come out with position, texture coordinate and light-map coordinate, as shipped meshes do.
`kit/lightmap.py` writes it, with up to 12 pages (24 for a very busy map). Foliage (`SELF_ILLUMINATION`) gets no
light map: it is drawn at full brightness.

## The files put in the level archive

`kit/bake.py` (Blender, headless) writes them: `"sun%2d-%2d.blend"` and `"moon%2d-%2d.blend"` (time, page), one
entry for each of the 512 x 512 pixels, row by row. A sun file starts with the bytes `FF 7C FF 7C`. **A moon file
has no header**: the game reads it from the first byte, and a header there crashes the game on arriving at night.

- sun: `n`, then `n` x `[strength u8, shade flag u8, casters u8, casters x 8 bytes]`
- moon: the same without the shade flag

`n` = 0 means ambient light only. The casters let the game lighten a shadow when what casts it is destroyed; the
kit writes none, so a destroyed object leaves its shadow behind.

`"l%3d-%2d.blend"` (lamp number + 2, page): a list of lit pixels, `u16 x, u16 y, u8 strength, u8 casters`.
The format has not been compared with a shipped lamp map. `LMPInfo` (lamp light on characters) is left empty.

## Sun and moon

The direction towards the sun per time sample is in `SUN` in `kit/bake.py`, fitted to the shipped Forest Camp
ground maps. Samples outside 5 to 12 have no sun. There is one moon direction: moon shadows are the same all night.

Leaves, grass, window glass, overlays and the camera box cast no shadow.

## Ground blending

Each ground mesh has a `ground\<MESH NAME>.GROUND` file in the archive naming three layer textures and a blend map
(`Data\Media\<map>\ground_blend.tga` for the playing area, `hill_blend.tga` for the boundary hills). The game's
pixel shader does `colour = lerp(Layer0, Layer1, blend.red)`, then `lerp(colour, Layer2, blend.alpha)`, times the
light map. The mesh's first texture coordinate indexes the blend map; `Tiling` repeats each layer across it.

## Lamps and the time of day

The game switches lamps by the clock (`LightManager::Tick`): every lamp not marked `AlwaysOn` is off from 07:00 to
20:59 and on from 21:00 to 06:59, whatever a light switch was set to.  A switch (the `SWITCH x y z` words of a
building record, one for each lamp, at the lamp's exact place in `Torch.ini`) turns its lamps off or on until then.
So a house that should be dark at night has no lamps.

A lamp's light map is numbered from the end: with `Count` lights the first `Torch.ini` line is number `Count+1` and
the last is 2.

Room lamps in the shipped towns have no fitting: a bare light about 2.4 m above the floor, range 8, intensity 2,
colour about 255 230 230, about 5.5 m apart.  Lamp glass is never swapped; the kit gives it a light map and paints it
fully lit in its own lamp's map, so it looks like glass until the lamp is on.

## Street posts

A lamp head on `street_lamp`, `utility_pole` or `ornate_lamp` 3 m or more above the ground is written as the shipped
towns write theirs: `Spot`, direction straight down, `Phi 1.047198`, `Theta 0.130900`, range 30, intensity 2.  Yard
floods (`Omni`, range 26, intensity 1.8), lanterns over doors and room lamps stay `Omni`.

How the shipped spot maps fall off (ground under Sagrada's and Artrigo's posts, 6.8 m up; `bake.py` does the same):

    strength = 255 x intensity x (1 - distance/range) x cos(incidence) x clamp((Phi - a) / (Phi - Theta), 0, 1)

`a` is the angle from the lamp's axis, so `Phi` and `Theta` act as half angles.  A post therefore lights a pool of
radius about 1.7 x its height, saturated in the middle third.

## Wild places and ruins

Styles `rural` and `derelict` get no lit utility poles (`"pole_lamps": true` keeps them), and `derelict` gets no room
lamps unless the layout says `"room_lamps": true`.  Their night is the moon.  Every moon map already gives open ground
the full 255 and shadows 0, so a brighter or softer-looking night can only come from the game's colours (below), which
are one setting for all maps.

To see a night without the game: `python kit/light_preview.py <work dir> <picture.png> --night` (add `--moon 2
--ambient 1.2` to see what `moonlight.py` with those numbers would do).

## Lamp heads

The glass of every lamp the kit stands up is its own texture, `mku_lamp_lit`, written as a `SELF_ILLUMINATION` record
(drawn at full brightness, as the shipped levels draw their lanterns).  `kit/lamps.py` finds those patches and puts
one light in the middle of each (the top lantern of a three-armed post): a layout's `lamps` entry within 3 m moves
into the head, and any other head gets a light of its own, up to 160 a map.  `"options": {"lit": false}` on
`street_lamp`, `ornate_lamp`, `wall_lamp`, `utility_pole` or a game lamp stands a dead one (dull glass, no light).
`kit/bake.py` leaves a lamp's own head and post out of its own light's shadows; they still throw sun and moon shadows.

## How bright the night is

A night pixel is `texture x (ambient + moon colour x moon map)`, colours from `ini/environment/lmsettings.ini`
(ambient 25 30 50, moon 30 40 60 of 255).  The kit's moon maps already give open ground the full 255, so anything
brighter has to come from that file: `python kit/moonlight.py` writes a loose copy with a fuller moon under `Data\`
(`--remove` takes it out).  It changes every map in the game, the shipped ones too.

## Halls and festoons

`lamps.py` hangs strings of bulbs (asset `festoon`) under `market_roof` and `market_hall` (`"festoons": false` turns
that off), lit by a few soft lights along the strings, about 13 m apart.

## Seen in the game

Day, night and lamp light on kit maps work. A full day/night cycle has not been watched.

## Posts and walking

A post stands at least 1.2 m clear of anything solid and 3 m from the start, the entries and exits, quest and
battle places and patrol points. build.py also starts the walking grid in its largest connected part: a turn point
pressed against a post has no links, and when it was the nearest to the start, the whole map counted as cut off
(mk_harbor). After a change to lamp placing, check "reachable from the start" in every build log.
