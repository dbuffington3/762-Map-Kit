# Agent instructions: town maps, from street plan to installed battle map

The route that produced the town layouts in [`layouts/`](../layouts/). Story work is separate
([AGENT-STORY.md](AGENT-STORY.md)); everything here works without one.

## The steps

1. **Plan the streets.** Write a plan file with `kit/plan.py` (roads, blocks, courtyards, walls, water, cover,
   entries), one function per map, and draw it:

   ```powershell
   python kit\plan_draw.py kit\plan_example.py --out C:\plans
   ```

   It writes `<id>.svg` to look at and `<id>.json` to convert, and lists what is wrong: overlapping buildings,
   buildings on roads, unreachable entries, buildings without a reachable door, sealed-off ground, over-long
   sight lines (it stalls vehicles across those itself).
2. **Convert** the plan to a layout: `python kit\urban_mockup.py C:\plans\U01.json my_town.json --name my_town`.
   For anything the converter cannot guess (a pharmacy here, mansions behind railings there), write a small script
   that calls `convert(mock, name, overrides, keepouts, extra)` rather than editing the layout by hand, so the
   layout can be made again.
3. **Check offline:** `python kit\urban_check.py --layout my_town.json C:\check` lists ground nobody can reach and
   wall corners without a fast turn point. No game needed; several can run at once.
4. **Build and install:** `python kit\urban_make_map.py my_town.json --game <game> --work <folder> --install`, or
   many at once with `kit\build_all.py` (below).
5. **Look at it** in the level viewer, then fight on it ([AGENT-CHECKING.md](AGENT-CHECKING.md)).

## Rules that the maps were built to

- Every corner over 80 degrees has a fast turn point.
- Enterable buildings have two or more ways in; use stairs, not ladders (32 ladders at most, and the AI sticks).
- Roads two cars wide; full and half height cover; long open sight lines are rare.
- Nothing spotless: wear, dirt, grime. Set `"dirt"` in the layout: 0 well kept, 1 worn (default), 2 slum or war.
- At most 65535 walking points a level. Use `"sparse": true` for a town.
- Flat maps may set `"sheer": true`, which only speeds up the walk grid.
- A map's name must not contain another map's name (`mk_harbor` and `mk_harbortower` collide).

## Known weak spots

- Maps with cliffs, water edges or raised ground tend to keep a few unreachable points and bare corners.
- A `roof_link` without rails crashes the build, and `urban_check.py` picks a bad start point on raised ground.
- Terraces of buildings with no rooms inside are reported as buildings that cannot be entered.

## Building many maps

```powershell
python kit\build_all.py --game <game> --work C:\mapkit-work --jobs 6 layouts\mk_boulevard.json layouts\mk_market.json
```

Each map gets its own work folder and log. The level compiler runs inside the game's program, so it and the
install step take turns; everything else runs side by side. A large town took about 14 minutes alone. With six
jobs on a 32-thread PC each took 11 to 17 minutes, which is one finished map every two to three minutes.
A map whose log ends in `done` is skipped, so a stopped run can be started again. **Keep the game closed.**

After changing art or renaming maps, `kit\rebuild_all.py` does the whole round in the right order: world map
squares out, maps under old names out (`--retire`), build, quest script, squares back. `--dry-run` shows the steps.

## Sharing a town that has a story in it

`python kit\blank_layout.py mine.json layouts\mk_name.json --work C:\check --title "Old Square"` keeps the town
and removes characters, quests, journal, shops and your own sign names, and picks ambush positions and patrols.
Read the result before publishing it.
