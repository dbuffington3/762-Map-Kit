# Agent instructions: town maps, from street plan to installed battle map

> **Read first, for every map, new or revised:** [MAP-FEEDBACK.md](MAP-FEEDBACK.md) (what players said was wrong) and
> [MAP-BUILD-INSTRUCTIONS.md](MAP-BUILD-INSTRUCTIONS.md) (the procedure, what each kind of place must have, and the
> checks). When someone comments on a map, add it to MAP-FEEDBACK.md the same day, with the rule it becomes.

The route that produces the town layouts in [`layouts/`](../layouts/). Story work is separate
([AGENT-STORY.md](AGENT-STORY.md)); everything here works without one.

## The steps

1. **Plan the streets.** Write a plan file with `kit/plan.py` (roads, blocks, courtyards, walls, water, cover,
   entries), one function per map, listed in `MAPS`, and draw it (`kit/plan_example.py` is a working one):

   ```powershell
   python kit\plan_draw.py kit\plan_example.py --out C:\plans
   ```

   It writes `<id>.svg` to look at and `<id>.json` to convert, and lists what is wrong: overlapping buildings,
   buildings on roads or in water, blocked or unreachable entries, sealed-off ground, doors and ways with
   no cover for too long. It places nothing: you choose the cover. Set `m.place_type`, and give it `m.choke` or
   `m.objective` points to walk to.
2. **Convert** the plan to a layout: `python kit\urban_mockup.py C:\plans\U01.json my_town.json --name my_town`.
   For anything the converter cannot guess (a pharmacy here, mansions behind railings there), write a small script
   that calls `convert(mock, name, overrides, keepouts, extra)` rather than editing the layout by hand, so the
   layout can be made again.
3. **Check offline:** `python kit\urban_check.py --layout my_town.json C:\check` lists ground nobody can reach and
   wall corners without a fast turn point. No game run needed; several can run at once.
4. **Build and install:** `python kit\urban_make_map.py my_town.json --game <game> --work <folder> --install`, or
   many at once with `kit\build_all.py` (below).
5. **Look at it** in the level viewer, then fight on it ([AGENT-CHECKING.md](AGENT-CHECKING.md)).

## Rules the maps are built to

- Every corner over 80 degrees has a fast turn point.
- Enterable buildings have two or more ways in; stairs, not ladders.
- Roads two cars wide; full and half height cover along every way people move. Long views are fine (`kit/cover_check.py`).
- Nothing spotless: wear, dirt, grime. Set `"dirt"` in the layout: 0 well kept, 1 worn (default), 2 slum or war.
- At most 65535 walking points a level. Use `"sparse": true` for a town.
- `"sheer": true` draws the ground every metre and leaves no walking points on cliff faces; on flat ground it only
  speeds up the build.
- A map's name must not contain another map's name (`mk_harbor` and `mk_harbortower` collide).

## Known weak spots

- **Most of the town maps have never been loaded in the game.**
- These keep some unreachable points or corners without a turn point (cliffs or water): Steps, Sugar Mill, Mines,
  Broken Bridge, Antenna Hill, University, Fish Docks, Building Site, Ravine (`mk_ravine`), Dam, Mangroves,
  Lighthouse.
- `mk_garages` does not build: too many surfaces for the 24 light map pages.
- A `roof_link` without `"rails": true` crashes the build.
- `urban_check.py` can pick a bad start point on a map with decks on raised ground.
- Terraces of buildings with no rooms inside are reported as buildings that cannot be entered.

## Building many maps

```powershell
python kit\build_all.py --game <game> --work C:\mapkit-work --jobs 6 layouts\mk_boulevard.json layouts\mk_market.json
```

Each map gets its own work folder and log. The level compiler runs inside the game's program, so it and the
install step take turns; everything else runs side by side. With six jobs on a 32-thread PC a map takes 11 to 34
minutes and one finishes every two to three minutes; a large town alone takes about 14 minutes. A map whose log
ends in `done` is skipped, so a stopped run can be started again. **Keep the game closed.**

After changing art or renaming maps, `kit\rebuild_all.py` does the whole round in order: back up, world map squares
out, maps under old names out (`--retire`), build, quest script (`--install --drop`), descriptions (`--dossier`),
squares back (`--world`). `--dry-run` shows the steps. **Only the dry run has been tried.**

## Sharing a town that has a story in it

```powershell
python kit\blank_layout.py mine.json layouts\mk_name.json --work C:\check --title "Old Square"
```

It keeps the town, removes characters, quests, journal, shops, New Game and your own sign names, makes it a battle
map, and picks ambush positions and patrols (`--visit X Y` adds a walk-in square on the world map). Tried on one
town. Read the result before publishing it.
