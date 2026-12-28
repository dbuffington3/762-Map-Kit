# Characters: more faces and clothes

`kit/characters.py` makes new townspeople from the game's own: heads and bodies swapped, shirts and trousers
recoloured, hair greyed or darkened, skin a shade deeper or paler.  It works on your copy of the game, on your
machine.  **What it writes is derived from the game's art: do not commit it or pass it on.**  Needs numpy, Pillow
and, for the pictures, Blender.

```
python kit/characters.py catalogue                     what the game already ships (try this first)
python kit/characters.py make --count 24 --seed 1      invent people; same seed, same people
python kit/characters.py preview --blender <blender>   sheet_body.jpg, sheet_face.jpg: made from | made
python kit/characters.py install                       game closed; new files only
python kit/characters.py remove
```

`--out <folder>` changes where they go (default `<work>/characters`).  Look at both sheets before installing.

**Status: checked with offline renders only.  Nothing here has been loaded by the game yet.**

## How the game builds a character

* `Data\ActorsINI\*.ini` (mostly inside `HardLife.zip`) names the model: `Actor "259_civilian_01"`, then any
  number of `OR "..."` lines, one of which is picked.  `CIVILIAN.INI` uses two women; the town list
  `ARTRIGOCIVILIAN.INI` adds six men.  Police, carabineers, soldiers and bandits have their lists under
  `STD\...` and `BANDITS\...`.
* `Data\Actors\Monsters\<actor>.azp` holds a short `ACTOR.ACT.DESCR` (`COPYFROM Body x`, `COPYFROM Head y`,
  helmet packs) and `ANIMINFO` (`177` men, `173_w` women).
* The body and head archives hold binary DirectX `.x` meshes, which name their textures.  Textures are DXT1
  `.tga` files (164 x 164, 4 mips) under `Media\Actors\`.
* Portraits are `BMP\HUD\FACES`, `LARGEFACES` (`.tga` + `.e6b`) and `MONSTERS` (`.e6b`), named after the actor.

So a variant is: a copy of a part whose mesh names a new texture file, plus a small actor archive that joins a
body and a head.  Every file is new and starts with `mkc_`; the originals are untouched, so no existing
character changes.

## What there already is

Well over 200 complete characters.  For townspeople the tool draws on 19 men's bodies, 36 men's heads, 4 women's
bodies and 15 women's heads (`BODIES`, `HEADS` in the script).  The women's heads include recruits and a few
characters, each with a hairstyle of its own.  Many are used by one job only (barmen, traders, mayors, students):
naming them in an `Actor` / `OR` list is variety for free.  Women's bodies are the thin spot.

## Choosing people yourself

`make --spec people.json`:

```json
[{"name": "mkc_fisher", "body": "282_civil_03", "head": "260_mayor_05",
  "shirt": "faded teal", "trousers": "khaki", "hair": "grey", "tone": "tanned"}]
```

`body` and `head` are any complete character of the same sex (the head is taken from one, the body from the
other).  The rest is optional, each a key of the table of that name in the script:

| Field | Values |
|---|---|
| `shirt`, `trousers` | `SHIRTS`, `TROUSERS` |
| `tone` | `deep`, `brown`, `tanned`, `fair`, `ruddy` (head and hands together) |
| `hair` | `black`, `dark brown`, `chestnut`, `auburn`, `grey` (salt and pepper) |
| `beard` | `stubble`, `moustache`, `full` |
| `age` | `true`: soft forehead creases, crow's feet, fold by the nose |
| `lips` | `red`, `rose` |

Painted features are placed from the tip of the nose.  Both halves of a face share one set of pixels, so nothing
one-sided (a scar) can be painted; the heads have no mesh for glasses, and painted ones look like make-up.

## Using them in a map

`make` also writes `ActorsINI\mkc_townsmen.ini` and `mkc_townswomen.ini`: the game's civilian with all the new
people as `Actor` / `OR` lines.  A script that registers one of these gets one of them at random.  For one named
person, put `Actor "mkc_..."` in that character's own ini.  `kit/quest.py` does not yet take an actor per
character: it copies the template's `Actor` line.

Each different model costs memory in a 32-bit game, so a dozen or so per map is a sensible ceiling until more has
been measured.

## Limits

* Cloth is found from the mesh (which pixels sit on which bone, how high on the body) and skin from the colour of
  the hands.  New bodies added to the lists may need checking: look for unpainted flecks, a band of shirt colour
  at the waist, painted skin or boots.
* Recolouring keeps folds and seams but not a second colour: stripes and checks become two shades of one.
* The bandit woman's head keeps its hair (`NO_DYE`): cropped hair on dark skin dyes in patches.  Very dark
  heads are given no other skin tone by `make`.
* A dark dye on grey hair is skipped (it comes out blotched).
* A portrait shows the head's original owner, clothes included.
* A mixed person's hands are tinted towards the face.

## Uniforms for factions

`kit\characters_uniforms.py` dresses the game's soldier and civilian models for the factions in a JSON file.
`kit\uniforms_example.json` is a small generic one (army, police, militia, bandits); copy it and write your own.

    python characters_uniforms.py make  --factions my.json --out C:\work\uniforms
    python characters_uniforms.py sheet --factions my.json --out C:\work\uniforms --blender "C:\...\blender.exe"
    python characters.py install --out C:\work\uniforms     (characters.py remove takes it all out again)

`make` writes one character per role (`mkc_u_<faction><number>`), one `ActorsINI\mkc_u_<faction>.ini` that picks
among a faction's people at random, the camouflage swatches (`camo\*.png`) and `uniforms.json`.

**Camouflage** is worked out from the point on the model that each texture pixel is drawn on, so it has no seams
and keeps one size on every body.  Every pattern repeats after 0.64 m, so the swatches tile.  Styles: `blotch`,
`digital` (`dot` = square size), `tiger`, `brush`, `splinter`, `spots`, `sweep`, `stripe` (`width`), `solid`.
`colours` lists the ground first; `size` is the size of a patch in metres; `seed` gives a different cut.

**A faction** has `title`, `camo` (shown on the sheet), `common` and `roles`; a role is `common` with its own
entries laid over it.  A paint is `"#rrggbb"`, a camouflage name, or `"keep"`.

| Entry | Meaning |
|---|---|
| `id`, `title` | names; `"listed": false` keeps a leader out of the random list |
| `base`, `head` | actors of the game: whose body and whose face (same sex) |
| `top`, `legs`, `boots` | paints; `boot_height` in metres above the ankle; `sleeves: "long"`, `closed: true`, `waist` |
| `vest` | `{"kind": "carrier" | "hivis" | "waistcoat", "paint": ..., "pouch": ...}` |
| `belt`, `cross_belt`, `braces`, `collar`, `neckcloth`, `chain`, `knees` | paints |
| `armband`, `coin` | a band on the left arm, and a half disc on it |
| `hat` | `{"kind": "field" | "boonie" | "beret" | "peaked" | "hard", "paint": ..., "band": ...}` or null |
| `patch` | `[symbol, ground, mark, rim]`: star, cat, cross, hill, anchor, hook, halfcoin |
| `rank` | `[ground, mark, n]`: n 1-3 bars, 4-6 one to three stars |
| `armour`, `pack`, `belt_item` | paints for the gear meshes the game shows when such an item is carried |
| `heavy` | the sheet draws this one with armour and pack |

A top-level `reference` list of actors adds a row of the game's own people to the sheet for comparison.

Limits: portraits are those of the head's own character, so they show its old clothes.  Elbow patches and knee
pads of the long-sleeved body share pixels, so they are one colour.  Military helmets are the game's items and
are not repainted.  Checked with offline renders only.
