# What the shipped maps look like, measured

Measured over 46 of the game's levels with `study/measure.py` (48 measured; two test levels left out of the
medians). The data is `study/levels.json`; `python study/summarise.py study/levels.json` prints the figures.

| | median |
|---|---|
| triangles | 662,000 |
| meshes | 1,700 |
| walking points | 1,400 |
| objects | 900 |
| drawn area | 514 x 589 m |
| walkable area | 197 x 194 m |
| height range | 68 m |
| lamps | about 25 per level, range 8, intensity 2, mostly warm yellow to white |

## Make-up of a map

- By surface area: tree and bush leaves about half, ground about a quarter, background trees 5 %, stone walls 3 %.
  The jungle is most of what one sees.
- All 46 levels blend three ground textures with a per-object `.GROUND` file.
- Levels are ringed by high ground well beyond the walking area, dressed with flat tree pictures
  (`plant_back@backtree_001`).
- Walls repeat their texture every 2 to 5 m.

## Textures the levels share most

Ground: `gound_dirt`, `ground_sand_j03`, `ground_stones`, `ground_dirt_j03`, `ground_grass_j02`, `grass_n3`,
`ground_grass_a02`. Plants: `plant_leaves@tree_hr_01a`, `plant_wood@tree_005a`, `plant_back@backtree_001`, the
palm set. Buildings: `wall_wood@fence_001a`, `wall_wood@wood_003n`, `wall_stone@concrete_002j`,
`floor_wood@wood_001a`, `wall_metal@flat_001n/002j/003n`, `roof_metal@metal_005j`.

The kit refers to these by name, so a map built with it draws with the player's own files. No game texture or
model is copied into this repository.
