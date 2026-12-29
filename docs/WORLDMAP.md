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

## High resolutions

At 3840 x 2160 a 2048 picture is narrower than the world map view: it opens off-centre and the terrain repeats.
Install with `--size 4096`, which fixes it.

## Original locations and checkpoints

Squares that are not in the table are hidden **and moved** to `"park"` (default `[495, 5]`): a hidden square still
opens when a squad crosses it, so `park` must be water or otherwise unreachable on your map. The original
"restricted zone" checkpoint is a script event, not a square; a new-world campaign turns it off with
`"open_borders": true` in the layout's `new_game` block.

## Squares that overlap

At the game's own sign size a square is about 18 map units wide at `--size 4096`, so places closer than about 20 units cover each other.
`python kit/worldmap_spread.py <table.json> [--gap 20]` moves them apart, onto dry land, keeping each as near its
true spot as it can (the true spot stays in `true_at`). It rewrites the table. Preview, then install. The label on
a square is the map's `title`, so keep titles short.

A town's position is written into its sector file when the map is built and again by `install`; rebuilding the quest
script alone does not move it.

## Still to test in the game

1. Clicking empty ground moves the squad there.
2. The squad follows roads, cannot cross water away from them, travel times look sensible, and ferry lines work.
3. The squares are where `squares.png` shows them.
4. Save on the world map and inside a sector, reload both, move again.

Use a **new game**. A save keeps the squad's old position; on another country it may stand somewhere it cannot move
from.
