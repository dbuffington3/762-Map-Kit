# Art direction: making a town that belongs in 7.62 Hard Life

For people and agents who add textures or give a new world its own flavour. The kit's town textures are all drawn
by code (`kit/urban_textures*.py`, `urban_signs.py`, `urban_graffiti.py`): no game art and no downloads. The only
bundled files are the open-licensed typefaces in `kit/fonts`, each with its licence.

## The look to hit

The shipped towns are one world. Their walls are photographs: muted, mid-dark, dirty at the foot, streaked under
ledges, patched. Signs are painted boards. Roofs are dark. Nothing is pure white, pure black or a clean bright
colour. Aim for:

| surface | mean lightness (0-255) | saturation (0-1) | notes |
|---|---|---|---|
| render / plaster | 105-148 | 0.14-0.35 | dirt climbs from the floor |
| painted storey (facade) | 110-147 | 0.2-0.45 | deep shadows under cornices and sills |
| brick | 65-105 | 0.25-0.45 | |
| roofs | 60-105 | 0.15-0.5 | darker than the walls |
| ground | 75-120 | 0.1-0.25 | the dullest thing in the picture |
| wood, metal | 55-120 | 0.1-0.5 | weathered, never fresh paint |
| signs, posters | 85-110 | 0.35-0.55 | the strongest colour allowed, only in small areas |

Aim for 40 to 130 texels per metre on walls and ground. More detail than the neighbouring game textures looks as
wrong as less.

## One world, several towns

Give a town its flavour by choosing, not by inventing new colours.

| choose | port / harbour town | market / inland town | rich or government quarter |
|---|---|---|---|
| wall colours | blue, turquoise, white, rust-stained | ochre, terracotta, cream | white, cream, grey |
| wear | worn and wrecked, damp | worn | clean and worn |
| roofs | corrugated sheet | tile and sheet | tile, tar |
| ground | cracked asphalt, grit, oil | cobbles, pavers, sand | grey paving |
| on the walls | stencils, cranes-and-cola adverts | hand-painted adverts, political slogans | few posters, no graffiti |
| clutter | crates, drums, dumpsters | stalls, sacks, baskets | planters, railings |

Use three or four wall colours per town and two neighbouring ones per street. A street of every colour looks like a
toy.

## Words

Every sign, poster and slogan comes from word lists. The kit ships neutral invented ones. Put your own in
`kit/urban_names.py` (git-ignored, so a story's names never reach the public repo). Define any of `SIGNS`,
`POSTERS`, `GRAFFITI`, `ADS`, `BILLS`, in the shape of the lists of the same name in `kit/urban_textures_art.py`,
and optionally `RESERVED`, signs the mock-up converter gives no building at random. Keep words short, in the
town's language, without accents the font may lack. No real brands, parties or people.

`kit/urban_sign_names.py` holds many invented business names per trade, meant to give each battle map its own set.
It is currently not applied (see below).

## Breaking up repetition

In order of effect:

1. `facade_wide_*` (6 x 6 m, four different bays) on any front two or more bays wide.
2. Change colour, wear or the `_b` variant from one building to the next.
3. `plaster_*_upper` above 3 m, so the dirty foot appears only at the foot (prefabs do this themselves).
4. Decals where the eye rests: patches at corners, run-off under eaves, one graffiti piece per alley wall, an
   advert high on a blank side wall, stains on the ground by dumpsters.
5. Never more than one of the same decal in one view. Never lettering in a tiling texture.

## Using the textures

`T(key)` from `urban_textures` gives the name to put on a face; the keys are listed in [URBAN.md](URBAN.md).
Atlases: `cell_uv(key, n)` from `urban_textures_art`; `CELLS[key]` gives columns, rows and the real size of one
cell. Crates and dumpsters map one picture per face (uv 0..1). Keep the proportions.

On a `decal` mesh the cut-out atlases (`graffiti`, `wall_ads`, `bills`, `patches`) are written as `Transparent`
with `ONEBIT`; soft ones (`grime`, `ground_stains`) go on a `blend` mesh, `Transparent` without it. A decal sits a
couple of centimetres off the surface and has no collision.

## Signs, graffiti and dirt

Signs are drawn by `urban_signs.py` and graffiti by `urban_graffiti.py`. A layout's `"dirt"` ages them:
`0` well kept, `1` ordinary worn (the default), `2` slum or war damage. Battle maps also get their own set of
shop names, one of six, picked from the map's name. Both are applied by `urban_build.py` (checked offline; not yet
looked at in the game).

## Checking your work

    python kit/urban_textures_score.py "<game dir>" <out dir> [--save dir] [--before dir]

It measures every texture against the shipped towns (lightness, saturation, contrast, detail, wear, repetition,
density) and writes side-by-side sheets. The sheets contain game art: keep them out of the repository. `--save`
before a change and `--before` after it show both.

A high score only means "not obviously foreign". Then look: at the sheet, at a render of a whole street from
standing height, and in the game. Ask:

- Would this wall stand next to a shipped one without being noticed?
- Can I see the tile? Count identical windows.
- Is any lettering mirrored, stretched or repeated? (`python kit/urban_check.py --text` lists reversed lettering.)
- Is anything cleaner or brighter than everything around it?
