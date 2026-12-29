# Your own world map

`kit/worldmap.py` turns one JSON table into the game's strategic map: the picture, the roads the squad travels and
the squares your maps sit on. Needs Python with numpy and Pillow.

```
python kit/worldmap.py preview kit/worldmap_example.json --out C:/mapkit-work/world
python kit/worldmap.py install my_country.json --game "<game folder>"      [--size 4096] [--keep-squares]
python kit/worldmap.py status  --game "<game folder>"
python kit/worldmap.py remove  --game "<game folder>"
```

`preview` writes `map.png` (what the game will show), `squares.png` (with every square, its id and the travel
points) and `loading.png`. Nothing touches the game.

**Seen in the game:** a new map with its own picture and squares; the original squares hidden and parked at sea;
`open_borders` removing the army checkpoint; travel to a square; an ambush on the way that picked a kit town map.
The rest of the list [below](#still-to-test-in-the-game) has not been tried.

## Changing the world map, start to finish

Close the game first; `install` refuses while `HLA.exe` runs.

1. Copy `kit/worldmap_example.json` and describe your country: coast, roads, towns, and one `places` entry per level.
   Set `"square_scale": 0.42` and keep each map's title short.
2. `python kit/worldmap_spread.py my_country.json` moves crowded squares apart.
3. `python kit/worldmap.py preview my_country.json --out C:/mapkit-work/world --size 4096`, then look at
   `squares.png`: every square on land, none covering another, each near a road.
4. `python kit/worldmap.py install my_country.json --game "<game folder>" --size 4096`
5. Start a **new game** and travel to a few squares.

To change it, edit the table and repeat from step 2. To get the original map back, run `remove`.

## How the game stores its world map

All of it is in `Data\HardLife.zip` (with a translated picture in `HardLife_En.zip`); a loose file at the same
path under `Data\` takes its place.

| File | What it is |
|---|---|
| `BMP\HUD\E6_STRATMAP\MAP_DIFF.TGA` | The picture: really a DDS, DXT1, 2048 x 2048, four mip levels |
| `...\MAP_NORMALS.TGA` | Relief for the sun (red east, green north), same format |
| `...\FOW_INITIAL.TGA` | 256 x 256 DXT5: what is uncovered at the start (alpha 0 = clear) |
| `...\MAP_RANDS.TGA` | 256 x 256: the colour under the squad chooses the list in `RandPatterns.ini` |
| `BMP\LOADSECTOR\STRATMAP\GLOBALMAP.JPG` | Loading picture, a paper map (also a DDS, 790 x 687) |
| `WorldINI\TerrainPaths.grf` | The travel graph |
| `WorldINI\Sectors\<name>.ini` | One per map square: `Name`, `Pack` (the level), `Pos x y`, `Visible`, `ForceHidden` |

**Co-ordinates.** The map is 500 x 500 units, x east, **y south** (top left is 0 0). On the stock picture one unit
is 4.096 pixels. There is one strategic map only: a new country replaces the original one while installed.

**Travel graph.** A count, then for each point its position and two rows with one number for every other point:
`PassWeights` is the cost of going there in a straight line (-1000 where water or mountains forbid it), and
`VisWeights` measures how exposed the trip is. The game's own file has 386 points; a paved road costs about 15 per
unit and open country about 200, which is why squads follow roads. `worldmap_graph.parse` and `pack` reproduce the
game's file byte for byte.

**Unknown limits.** The most travel points or squares the game accepts is not known. The original has 386 points
and 70 sector files in `HardLife.zip`; the tool writes about 400 points.

## The table

World units throughout. Lines are lists of `[x, y]`; the tool makes them wander naturally, from `seed`.

| Key | Contents |
|---|---|
| `name`, `title`, `seed` | title is painted on the loading map |
| `sea`, `islands` | polygons; islands are cut out of the sea |
| `lakes`, `rivers` | `{"name", "points"}`; rivers also `"width"`. Water cannot be crossed except by a road, track or ferry |
| `roads`, `tracks`, `ferries`, `rail` | lines. Cost per unit: roads 15, tracks 60, ferries 30; rail is only drawn. Join lines at a shared point |
| `borders` | `{"name", "points"}`, drawn as a cord |
| `mountains` | `[x, y, radius, height 0..1]`; high ground is slower and the highest is impassable |
| `fields` | `[x, y, radius]` of farmland |
| `towns` | `{"name", "at", "radius"}`: roofs are painted there; names appear on the loading map only |
| `sites` | `{"at"}`: points the roads should reach |
| `labels` | `{"text", "at", "size", "spacing", "angle", "water"}` |
| `places` | `{"id", "map", "name", "at"}`: one square for the level `map`. At least 9 units apart |
| `park` | `[x, y]` for the original squares (below) |
| `square_scale` | size of the square signs; leave out for the game's own. 0.42 keeps neighbouring squares and names apart **[game]** |
| `fog` | `"open"` uncovers everything; otherwise the land round roads, towns and places |

## What install does

- Writes only loose files: the pictures, the graph and sector files. It never writes executables, archives or
  interface pictures (`.E6B` and the like), except the eight square signs
  (`BMP\HUD\E6_STRATMAP\NSECTOR0..7.E6B`, copies with a new `Scale` line) when the table sets `square_scale`.
- Paints `MAP_RANDS.TGA` white all over, so every ambush draws from the same list of battle maps.
- Copies every file it replaces to `<game>\mapkit_world\backup`; `remove` puts them back and deletes what it added.
  A file changed by someone else in between is left alone and reported. It refuses while `HLA.exe` runs.
- A place gets a square only if its level is installed: a `Visit_<map>.ini`, a `<map>.ini` with a position, or a
  battle map's `Random_<map>.ini` with its `.places`, from which it makes `Visit_<map>.ini`. Run `install` again
  after adding maps.
- Every other square with a position, the original campaign's included, is hidden (`--keep-squares` to keep them).
- **Run `remove` before rebuilding or reinstalling a level**, then `install` again; the map installer will otherwise
  find squares it did not write.
- `--size auto` (default) keeps the size of an already installed `MAP_DIFF.TGA`, else 2048, the stock size. The
  relief map stays 2048.

## Picture size, for 4K screens

**Use `--size 4096` at 3840 x 2160.** The stock picture is 2048 square, which at 4K is narrower than the world map
view: the map opens off-centre and the terrain repeats. 4096 fixes both. **[game]**

- The table's co-ordinates stay 0 to 500 at either size; only the painted picture gets finer.
- Without `--size`, the tool keeps the size already installed, or uses 2048 on a stock game.
- Only the picture grows. The relief stays 2048, and the fog and ambush pictures stay 256.

## Original locations and checkpoints

Squares that are not in the table are hidden **and moved** to `"park"` (default `[495, 5]`): a hidden square still
opens when a squad crosses it, so `park` must be water or otherwise unreachable on your map. The original
"restricted zone" checkpoint is a script event, not a square; a new-world campaign turns it off with
`"open_borders": true` in the layout's `new_game` block.

## Making the squares small enough to use

With the game's own signs, a kit campaign's squares were unusable: each covered its neighbours, and the name under
one lay across the square below, so you could not tell which level you were entering. Three things fixed it.

**1. Smaller signs.** A square's picture is one of eight small text files, `BMP\HUD\E6_STRATMAP\NSECTOR0..7.E6B`,
inside `HardLife.zip`:

```
MasterName "StratMap0.tga"      the sheet the icon is cut from
StartX 0.402344                 the piece of the sheet
StartY 0.125
EndX 0.439453
EndY 0.162109
Scale 0.78125                   the size it is drawn at
```

Only `Scale` needs to change. `"square_scale": 0.42` in the table makes `install` write loose copies of all eight with
that value, taking a square from about 18 map units wide to about 10 (at `--size 4096`). The name is drawn a whole
square height below its middle, so smaller squares also lift the names off the squares underneath. **[game]**

**2. Spread them out.** `python kit/worldmap_spread.py <table.json> [--gap 20]` moves squares at least `gap` units
apart, onto dry land, keeping each as near its true spot as it can. The true spot is kept in `true_at`, so running it
again starts from the truth. 20 leaves room for the names even with small signs. It rewrites the table.

**3. Short titles.** The label on a square is the map's `title`. A long one reaches over its neighbours.

A town's position is written into its sector file when the map is built and again by `install`; rebuilding the quest
script alone does not move it. Run `install` after building, and start a new game.

## Still to test in the game

1. Clicking empty ground moves the squad there.
2. The squad follows roads, cannot cross water away from them, travel times look sensible, and ferry lines work.
3. The squares are where `squares.png` shows them.
4. Save on the world map and inside a sector, reload both, move again.

Use a **new game**. A save keeps the squad's old position; on another country it may stand somewhere it cannot move
from.
