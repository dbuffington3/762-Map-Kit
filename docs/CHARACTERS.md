# Characters: more faces and clothes

`kit/characters.py` makes new townspeople from the game's own: heads and bodies swapped, shirts and trousers
recoloured, hair greyed or darkened, skin a shade deeper or paler. It works on your copy of the game, on your
machine. **What it writes is derived from the game's art: do not commit it or pass it on.** It needs numpy,
Pillow and, for the pictures, Blender.

```
python kit/characters.py catalogue                     what the game already ships (try this first)
python kit/characters.py make --count 24 --seed 1      invent people; same seed, same people
python kit/characters.py preview --blender <blender>   sheet_body.jpg, sheet_face.jpg: made from | made
python kit/characters.py install                       game closed; new files only
python kit/characters.py remove
```

`make` defaults to 32 people, two in five of them women (`--female` sets the number). `--game` and `--out` say
where to read and write (`--out` defaults to `<work>/characters`). Look at both sheets before installing.

**Status: checked with offline renders only. No made character has been seen in the game.**

## How the game builds a character

- `Data\ActorsINI\*.ini` (mostly inside `HardLife.zip`) names the model: `Actor "259_civilian_01"`, then any
  number of `OR "..."` lines, one of which is picked. Police, soldiers and bandits have their lists under
  `STD\...` and `BANDITS\...`.
- `Data\Actors\Monsters\<actor>.azp` holds a short `ACTOR.ACT.DESCR` (`COPYFROM Body x`, `COPYFROM Head y`,
  helmet packs) and `ANIMINFO`.
- The body and head archives hold binary DirectX `.x` meshes, which name their textures. Textures are DXT1 `.tga`
  files under `Media\Actors\`.
- Portraits are under `BMP\HUD\FACES`, `LARGEFACES` and `MONSTERS`, named after the actor.

So a variant is a copy of a part whose mesh names a new texture file, plus a small actor archive that joins a body
and a head. Every new file starts with `mkc_`; no existing character changes.

## What there already is

The game ships many complete characters. For townspeople the tool draws on 19 men's bodies, 36 men's heads,
4 women's bodies and 15 women's heads (`BODIES`, `HEADS` in the script). Many are used by one job only: naming
them in an `Actor` / `OR` list is variety for free.

## Choosing people yourself

`make --spec people.json`:

```json
[{"name": "mkc_fisher", "body": "282_civil_03", "head": "260_mayor_05",
  "shirt": "faded teal", "trousers": "khaki", "hair": "grey", "tone": "tanned"}]
```

`name` must be `mkc_` plus up to 20 letters, digits or underscores. `body` and `head` are complete characters of
the same sex (the head is taken from one, the body from the other). The rest is optional:

| Field | Values |
|---|---|
| `shirt` | washed blue, off white, mustard, brick, olive, faded teal, sand, plum, charcoal, sage, rose, brown, ash grey |
| `trousers` | denim, faded denim, khaki, black, dark brown, grey, olive drab, stone |
| `tone` | deep, brown, tanned, fair, ruddy (head and hands together) |
| `hair` | black, dark brown, chestnut, auburn, grey |
| `beard` | stubble, moustache, full |
| `age` | `true`: forehead creases, crow's feet, fold by the nose |
| `lips` | red, rose |

Painted features are placed from the tip of the nose. Both halves of a face share one set of pixels, so nothing
one-sided (a scar) can be painted, and there is no mesh for glasses.

## Using them in a map

`make` also writes `ActorsINI\mkc_townsmen.ini` and `mkc_townswomen.ini`: the game's civilian with the new people
as `Actor` / `OR` lines. A script that registers one of these gets one of them at random. For one named person in
a layout, give the character in `game.npcs` an `"actor": "mkc_..."`; `kit/quest.py` then uses that model instead
of the template's random pick.

Each different model costs memory in a 32-bit game. A dozen or so per map is a suggested ceiling; it has not been
measured.

## Limits

- Cloth is found from the mesh and skin from the colour of the hands. New bodies added to the lists need checking:
  unpainted flecks, a band of shirt colour at the waist, painted skin or boots.
- Recolouring keeps folds and seams but not a second colour: stripes and checks become two shades of one.
- The bandit woman's head keeps its hair colour (`NO_DYE`).
- A dark dye on grey hair is skipped.
- A portrait shows the head's original owner, clothes included.
- A mixed person's hands are tinted towards the face.

## Uniforms for factions

`kit/characters_uniforms.py` dresses the game's soldier and civilian models for the factions in a JSON file.
`kit/uniforms_example.json` is a small generic one; copy it and write your own.

    python kit/characters_uniforms.py make  --factions my.json --out C:\work\uniforms
    python kit/characters_uniforms.py sheet --factions my.json --out C:\work\uniforms --blender "C:\...\blender.exe"
    python kit/characters.py install --out C:\work\uniforms     (characters.py remove takes it out again)

`make` writes one character per role (`mkc_u_<faction><number>`), one `ActorsINI\mkc_u_<faction>.ini` that picks
among a faction's people at random, the camouflage swatches (`camo\*.png`) and `uniforms.json`. `sheet` draws
them all (`--to` names the picture). **Uniforms have not been seen in the game.**

**Camouflage** is worked out from the point on the model that each texture pixel is drawn on, so it has no seams
and keeps one size on every body. Patterns repeat after 0.64 m. Styles: `blotch`, `digital` (`dot` = square
size), `tiger`, `brush`, `splinter`, `spots`, `sweep`, `stripe` (`width`), `solid`. `colours` lists the ground
first; `size` is the size of a patch in metres; `seed` gives a different cut.

The file has `camos` and `factions`. **A faction** has `title`, `camo` (shown on the sheet), `common` and
`roles`; a role is `common` with its own entries laid over it. A paint is `"#rrggbb"`, a camouflage name, or
`"keep"`.

| Entry | Meaning |
|---|---|
| `id`, `title` | names; `"listed": false` keeps a leader out of the random list |
| `base`, `head` | actors of the game: whose body and whose face (same sex) |
| `top`, `legs`, `boots` | paints; `boot_height` in metres above the ankle; `sleeves: "long"`, `closed: true`, `waist` |
| `vest` | `{"kind": "carrier", "hivis" or "waistcoat", "paint": ..., "pouch": ...}` |
| `belt`, `cross_belt`, `braces`, `collar`, `neckcloth`, `chain`, `knees` | paints (`belt_width`, `buckle`) |
| `armband`, `coin` | a band on the left arm, and a half disc on it |
| `hat` | `{"kind": "field", "boonie", "beret", "peaked" or "hard", "paint": ..., "band": ...}` or null |
| `patch` | `[symbol, ground, mark, rim]`: star, cat, cross, hill, anchor, hook, halfcoin |
| `rank` | `[ground, mark, n]`: n 1-3 bars, 4-6 one to three stars |
| `armour`, `pack`, `belt_item` | paints for the gear meshes shown when such an item is carried |
| `heavy` | the sheet draws this one with armour and pack |

A top-level `reference` list of actors adds a row of the game's own people to the sheet.

Limits: portraits are those of the head's own character, so they show its old clothes. Elbow patches and knee
pads of the long-sleeved body share pixels, so they are one colour. Military helmets are the game's items and are
not repainted.

## Named people

`kit/characters_cast.py` gives each person in a list their own clothes and face (age, hair, beard, skin tone, lips):
`python kit/characters_cast.py make --cast my_cast.json`, then `python kit/characters.py install --out <folder>`.
The model is `mkc_p_<id>`; name it as an npc's `"actor"`. The file format is in the script's docstring. What it
makes holds game art: keep it out of any repository.
